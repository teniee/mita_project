"""Which plan line an expense counts on: one rule for the ledger and every read.

MITA has two category vocabularies (backend finding F-2): the plan lines the
budget engine writes to ``daily_plan`` (``transport gas``, ``dining out`` …)
and the categories an expense is recorded under (``gas``, ``dining`` …,
``FinancialConstants.VALID_TRANSACTION_CATEGORIES``). Until this rule the
ledger accrued an expense on its own category, so €70 of fuel recorded as
``gas`` in a month whose plan has MITA's Fuel line (``transport gas``) — or
the user's own "Fuel" line that takes its place — was spending with no plan
behind it: the rebalancer covered it from other lines (Entertainment, Hobbies
and Dining out lost €70 between them) while the Fuel line still showed its
whole €200 left, and the calendar suggested €200 more fuel.

The rule, first wins, for an expense not linked to a saved payment:

1. an expense recorded on one of the user's own lines (``my:<label>``) or on a
   saved payment's own line stays there;
2. an expense whose category is itself a line of the month's plan stays on it
   (``groceries`` on ``groceries``; a legacy month's bill held under its
   category);
3. otherwise its MITA line — the paired plan line (``gas`` → ``transport
   gas``; every pair is declared in ``app/config/category_aliases.py``,
   tested) or a category that is itself one of MITA's lines — counts it:
   that MITA line when the month's plan has it (a line present in a month
   was not replaced in that month: the reviewed budget removes the lines a
   user line replaces), else the user's OWN line in the month that replaces
   it (``mcp_budget_lines.replaces``, kept per user, not per month; exactly
   one such line);
4. otherwise its own category: spending with no plan behind it, as before.

A link to a saved payment is decided first (``obligation_lines.plan_line_of``).
Reading never rewrites a stored row: ``rebuild_month_plan`` applies the rule
on every write in the month, so a month accrued under the old rule changes at
its next write (its generated ``gas`` row goes, the other lines get their
money back).

Dependency-free (SQLAlchemy only): the MCP image and the API both import it.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import Dict, FrozenSet, Iterable, List, Mapping, Optional, Set, Tuple
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.models import McpBudgetLine, MonthRule
from app.services.core.engine.user_budget_lines import ENGINE_BUCKETS, is_user_line

BILL_LINE_PREFIX = "bill:"

# Expense category -> the one MITA plan line it spends from. Each pair is in
# category_aliases.CATEGORY_ALIASES (tests_mcp/test_categories.py). Same-name
# categories (groceries, clothing) need no pair. Categories that could belong
# to several lines (transportation, food, shopping, insurance, travel …) have
# none: MITA never guesses which line such an expense was for.
PAIRED_PLAN_LINE: Dict[str, str] = {
    "dining": "dining out",
    "entertainment": "entertainment events",
    "gas": "transport gas",
    "healthcare": "out of pocket medical",
    "public_transport": "transport public",
}


def mita_line_of(category: Optional[str]) -> Optional[str]:
    """The MITA plan line an expense category spends from, or None."""
    code = category or ""
    if code in PAIRED_PLAN_LINE:
        return PAIRED_PLAN_LINE[code]
    return code if code in ENGINE_BUCKETS else None


@dataclass(frozen=True)
class LineMap:
    """A month's budget lines and, for each MITA line one of the user's own
    lines replaces, that user line."""

    lines: FrozenSet[str] = frozenset()
    replaced_by: Mapping[str, str] = field(default_factory=dict)
    # {the user's own line: every MITA line it says it takes the place of},
    # also one that two of their lines share (``replaced_by`` leaves it out)
    claims: Mapping[str, Tuple[str, ...]] = field(default_factory=dict)

    def line_of(self, category: str) -> str:
        """The line an expense recorded under ``category`` counts on (rules
        1-4 of the module)."""
        if not category or is_user_line(category):
            return category
        if category.startswith(BILL_LINE_PREFIX) or category in self.lines:
            return category
        mita = mita_line_of(category)
        if mita is None:
            return category
        if mita in self.lines:
            # the month keeps MITA's line: nothing replaced it in this month
            # (a replacement saved for another month never re-keys this one)
            return mita
        own = self.replaced_by.get(mita)
        return own if own is not None else category

    @property
    def replaces(self) -> Dict[str, Tuple[str, ...]]:
        """``{the user's own line: the MITA lines it takes the place of in
        this month}`` — a MITA line the month's plan keeps was not replaced
        in it (rule 3). One that two of the user's lines share is under both:
        an expense counts on neither by itself, and neither is that MITA
        line's own row on any surface."""
        found = {
            own: tuple(code for code in codes if code not in self.lines)
            for own, codes in self.claims.items()
        }
        return {own: codes for own, codes in found.items() if codes}

    @property
    def counted_here(self) -> Dict[str, Tuple[str, ...]]:
        """``{the user's own line: the MITA lines whose expenses count on it in
        this month}`` — rule 3, read from the line's side."""
        found: Dict[str, List[str]] = defaultdict(list)
        for code, own in sorted(self.replaced_by.items()):
            if code not in self.lines:
                found[own].append(code)
        return {own: tuple(codes) for own, codes in found.items()}


NO_LINES = LineMap()


def line_map(
    lines: Iterable[str], replaces: Mapping[str, Iterable[str]], counts=None
) -> LineMap:
    """The map for a month whose budget lines are ``lines``. ``replaces``:
    ``{user line: MITA lines it replaces}`` as stored; a user line counts only
    when it is in the month, and a MITA line two of the month's user lines
    claim belongs to neither (MITA never guesses)."""
    present = frozenset(line for line in lines if line)
    claims: Dict[str, Tuple[str, ...]] = {}
    owners: Dict[str, Set[str]] = defaultdict(set)
    for key, codes in replaces.items():
        if key in present and is_user_line(key):
            claims[key] = tuple(sorted({c for c in codes or () if c in ENGINE_BUCKETS}))
            choices = (counts or {}).get(key)
            for code in claims[key] if choices is None else choices:
                owners[code].add(key)
    return LineMap(
        present,
        {code: next(iter(keys)) for code, keys in owners.items() if len(keys) == 1},
        claims,
    )


def stored_replacements(db: Session, user_id: UUID) -> Dict[str, Tuple[str, ...]]:
    """``{user line: MITA lines it replaces}`` for every line the user saved
    (``mcp_budget_lines``, F-11)."""
    rows = db.execute(
        select(McpBudgetLine.line_key, McpBudgetLine.replaces)
        .where(McpBudgetLine.user_id == user_id)
        .order_by(McpBudgetLine.line_key)
    ).all()
    return {
        key: tuple(code for code in (replaces or []) if code in ENGINE_BUCKETS)
        for key, replaces in rows
    }


def month_line_map(
    db: Session, user_id: UUID, lines: Iterable[str], month=None
) -> LineMap:
    """The map for a month with these budget lines; the user's replacements
    are read only when the month has a line of their own."""
    present = frozenset(line for line in lines if line)
    if not any(is_user_line(line) for line in present):
        return LineMap(present)
    replaces = stored_replacements(db, user_id)
    counts = {}
    if month:
        for key, (hides, takes) in month_rules(db, user_id, month).items():
            replaces[key] = hides
            counts[key] = takes
    return line_map(present, replaces, counts)


def month_rules(db, user_id, month, *, inherit=False):
    """NULL counts is a historical rule. An empty array means explicit-only."""
    first = date(month.year, month.month, 1)
    query = select(MonthRule).where(MonthRule.user_id == user_id)
    if inherit:
        query = query.where(MonthRule.month <= first).order_by(MonthRule.month)
    else:
        query = query.where(MonthRule.month == first)
    return {
        r.line_key: (tuple(r.replaces), None if r.counts is None else tuple(r.counts))
        for r in db.scalars(query)
    }


def freeze_rules(db, user_id, month, lines, replaces, counts):
    for line in lines:
        if not is_user_line(line):
            continue
        row = db.get(MonthRule, (user_id, month, line))
        if row is None:
            row = MonthRule(user_id=user_id, month=month, line_key=line)
            db.add(row)
        row.replaces = list(replaces.get(line, ()))
        takes = counts.get(line)
        row.counts = None if takes is None else list(takes)
    db.flush()


def snapshot_legacy_rules(db, user_id):
    """Freeze only this user's existing months, under the ledger lock before edits."""
    db.execute(
        text(
            """
        INSERT INTO mcp_month_rules(user_id,month,line_key,replaces)
        SELECT DISTINCT p.user_id, date_trunc('month',p.date AT TIME ZONE 'UTC')::date,
               p.category, COALESCE(b.replaces, '[]'::jsonb)
        FROM daily_plan p LEFT JOIN mcp_budget_lines b
          ON p.user_id=b.user_id AND p.category=b.line_key
        WHERE p.user_id=:owner AND p.category LIKE 'my:%'
        ON CONFLICT (user_id,month,line_key) DO NOTHING
    """
        ),
        {"owner": user_id},
    )

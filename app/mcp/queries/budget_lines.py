"""The budget lines ChatGPT can refer to by name: the user's own (F-11) and,
for recording an expense, MITA's (``recorded_under``, 2.13.2).

A line is ``"my:<label>"`` in the plan and the ledger
(``app/services/core/engine/user_budget_lines.py``); ``mcp_budget_lines``
keeps, per user, which of MITA's own lines each one replaces. Names are
matched case-insensitively against the user's existing lines, so "fuel" and
"Fuel" are one line and the first spelling the user chose is kept.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Dict, Iterable, Optional, Set, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.models import McpBudgetLine, Transaction
from app.mcp.categories import EXPENSE_LABELS, PLAN_LABELS
from app.mcp.errors import ValidationError
from app.mcp.queries.periods import UserContext
from app.services.core.engine.user_budget_lines import (
    ENGINE_BUCKETS,
    MAX_LABEL_CHARS,
    is_user_line,
    label_of,
    line_key,
)
from app.services.expense_lines import PAIRED_PLAN_LINE, mita_line_of, month_line_map
from app.services.monthly_plan_service import month_base_plan

# The category that stands for one of MITA's lines, where there is one.
CATEGORY_OF_LINE = {line: category for category, line in PAIRED_PLAN_LINE.items()}


def stored_lines(db: Session, ctx: UserContext) -> Dict[str, Tuple[str, ...]]:
    """``{line key: MITA lines it replaces}`` for every line the user saved."""
    rows = db.execute(
        select(McpBudgetLine.line_key, McpBudgetLine.replaces).where(
            McpBudgetLine.user_id == ctx.user_id
        )
    ).all()
    return {
        key: tuple(code for code in (replaces or []) if code in ENGINE_BUCKETS)
        for key, replaces in rows
    }


def changed_at(db: Session, ctx: UserContext) -> Dict[str, datetime]:
    """``{line key: when}`` for every line the user ever set an amount for:
    when it was saved, or — once they took it out of a plan — taken out."""
    rows = db.execute(
        select(McpBudgetLine.line_key, McpBudgetLine.updated_at).where(
            McpBudgetLine.user_id == ctx.user_id
        )
    ).all()
    return {key: at for key, at in rows}


def key_for(name: str, known: Iterable[str]) -> str:
    """The line key for a name the user (or ChatGPT) gave: an existing line
    when one matches case-insensitively, otherwise a new ``"my:<name>"``."""
    try:
        key = line_key(name)
    except ValueError:
        raise ValidationError(
            f"A budget line needs a name of 1 to {MAX_LABEL_CHARS} characters, as "
            "the user said it (for example 'Fuel' or 'Cigarettes')."
        ) from None
    folded = key.casefold()
    for existing in known:
        if existing.casefold() == folded:
            return existing
    return key


def existing_key(db: Session, ctx: UserContext, name: str) -> Optional[str]:
    """The key of a line the user already has, or None."""
    lines = stored_lines(db, ctx)
    key = key_for(name, lines)
    return key if key in lines else None


def recorded_under(
    db: Session, ctx: UserContext, name: str, day: date
) -> Optional[str]:
    """The category an expense on the budget line called ``name`` is stored
    under, or None when there is no such line:

    * a line of the user's own: its key, in any month (F-11);
    * one of MITA's lines, by name or code, that the budget of ``day``'s month
      has: the category that stands for it (``gas`` for Fuel), or its own code
      where none does. Coffee and Flights are such lines: once the user's
      words put them in the budget, what they buy must be able to count on
      them (2.13.2). One the user's own line takes the place of is that line.
    """
    own = existing_key(db, ctx, name)
    if own is not None:
        return own
    folded = " ".join(str(name or "").split()).casefold()
    code = next(
        (
            code
            for code in sorted(ENGINE_BUCKETS)
            if folded in (code.casefold(), PLAN_LABELS[code].casefold())
        ),
        None,
    )
    if code is None:
        return None
    lines = {
        line for _day, line in month_base_plan(db, ctx.user_id, day.year, day.month)
    }
    line = month_line_map(db, ctx.user_id, lines, day).line_of(code)
    if line not in lines:
        return None
    return line if is_user_line(line) else CATEGORY_OF_LINE.get(line, line)


def counts_on(
    db: Session, ctx: UserContext, recorded: Iterable[Tuple[str, date]]
) -> Dict[Tuple[str, date], str]:
    """``{(category, day): the user's own line it counts on}`` for expenses
    recorded in one of MITA's categories: gas on their Fuel, an evening out on
    whatever line was said to take Entertainment's place (``expense_lines``,
    rule 3). An expense that pays a saved bill is not asked about here."""
    asked = {(c, day) for c, day in recorded if c and not is_user_line(c)}
    stored = stored_lines(db, ctx) if asked else {}
    if not stored:
        return {}
    found: Dict[Tuple[str, date], str] = {}
    for year, month in {(day.year, day.month) for _category, day in asked}:
        plan = month_base_plan(db, ctx.user_id, year, month)
        rule = month_line_map(
            db, ctx.user_id, {line for _day, line in plan}, date(year, month, 1)
        )
        for category, day in asked:
            if (day.year, day.month) == (year, month):
                line = rule.line_of(category)
                if is_user_line(line):
                    found[category, day] = line
    return found


@dataclass(frozen=True)
class AskedCategory:
    """What an expense asked for by category can be recorded under."""

    codes: Tuple[str, ...]  # MITA's categories, lower case
    own: Tuple[str, ...] = ()  # the user's own lines for the same spending
    # own lines that take the place of this category AND of others:
    # {line: every MITA line it takes the place of}
    wider: Tuple[Tuple[str, Tuple[str, ...]], ...] = ()

    def condition(self):
        """The filter on ``transactions.category``. A line of the user's is
        matched as stored: ``lower()`` of their words depends on the
        database's locale."""
        found = func.lower(Transaction.category).in_(self.codes)
        return or_(found, Transaction.category.in_(self.own)) if self.own else found


def historical_groups(db, ctx):
    """Only combine raw category history when the assignment is unambiguous over time."""
    from app.db.models import MonthRule

    groups = stored_lines(db, ctx)
    choices = {}
    for key, hides, takes in db.execute(
        select(MonthRule.line_key, MonthRule.replaces, MonthRule.counts).where(
            MonthRule.user_id == ctx.user_id
        )
    ):
        choices.setdefault(key, set()).add(tuple(hides if takes is None else takes))
    for key, sets in choices.items():
        groups[key] = next(iter(sets)) if len(sets) == 1 else ()
    return groups


def asked_category(db: Session, ctx: UserContext, category: str) -> AskedCategory:
    """Every stored category that is the spending the user asks about.

    An expense recorded on the user's own line keeps that line as its
    category (``my:Fuel``): "how has my fuel spending changed?" answered from
    ``gas`` alone said they had stopped buying fuel in the month they got a
    line of their own. ``category`` is a code, MITA's display name ("Fuel" is
    ``gas``) or the name of one of the user's lines; a line is the same
    spending when it takes the place of exactly the MITA line a category
    spends from — what the budget counts too (``expense_lines``). A line that
    takes the place of more ("Food": groceries and dining out) is never split
    by guessing: the answer names it and leaves it out.
    """
    asked = category.lower()
    stored = sorted(historical_groups(db, ctx).items())
    codes = {asked} | {c for c, name in EXPENSE_LABELS.items() if name.lower() == asked}
    named = {key for key, _ in stored if label_of(key).lower() == asked}
    lines = {mita_line_of(code) for code in codes} - {None}
    lines |= {r[0] for key, r in stored if key in named and len(set(r)) == 1}
    codes |= lines | {code for code, line in PAIRED_PLAN_LINE.items() if line in lines}
    own = [key for key, r in stored if key in named or (r and lines.issuperset(r))]
    return AskedCategory(
        codes=tuple(sorted(codes)),
        own=tuple(own),
        wider=tuple((k, r) for k, r in stored if k not in own and lines & set(r)),
    )


def shown_on_own_line(
    db: Session, ctx: UserContext, recorded: Iterable[str]
) -> Dict[str, str]:
    """``{MITA's category: the user's own line}`` where one answer holds both.

    Groceries recorded under MITA's category and on the user's own Groceries
    line are one spending with one name: listed apart they read "Groceries"
    twice, and the trend of the first said "down 100 %" from the month the
    line began. Only where a single line takes the place of that one category
    and nothing else; everything else stays as it was recorded.
    """
    recorded = set(recorded)
    if not any(is_user_line(name) for name in recorded):
        return {}
    line_for: Dict[str, Set[str]] = {}
    for key, replaces in historical_groups(db, ctx).items():
        if key in recorded and len(set(replaces)) == 1:
            line_for.setdefault(replaces[0], set()).add(key)
    shown = {code: line_for.get(mita_line_of(code) or "", set()) for code in recorded}
    return {code: next(iter(keys)) for code, keys in shown.items() if len(keys) == 1}

"""What MITA knows about how the user spends, line by line.

For conversational onboarding (``get_setup_status.spending``) and for saving
what the user says (``save_spending_patterns``). Only stated facts: a line
has a pattern when the user described it; otherwise MITA plans it as a
flexible budget and says the pattern is not known — it never guesses one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Collection, Dict, List, Mapping, Optional, Set, Tuple

from sqlalchemy.orm import Session

from app.core.category_priority import is_set_aside
from app.mcp.categories import PLAN_LABELS, label
from app.mcp.errors import ValidationError
from app.mcp.queries import budget_lines, described
from app.mcp.queries import plan as plan_queries
from app.mcp.queries.periods import UserContext
from app.services.core.engine.spending_schedule import (
    KIND_NOT_APPLICABLE,
    WEEKDAY_NAMES,
    SpendingPattern,
    count_conflict,
    describe,
    describe_once,
    matching_days,
    next_dates,
    one_of_several_days,
)
from app.services.core.engine.user_budget_lines import (
    ENGINE_BUCKETS,
    is_user_line,
    line_key,
)
from app.services.expense_lines import line_map, stored_replacements
from app.services.monthly_plan_service import latest_plan_month_before, month_base_plan
from app.services.obligation_lines import is_bill_key
from app.services.spending_patterns import (
    Statement,
    line_patterns,
    period_answers,
    stored_patterns,
    stored_statements,
)

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class SpendingLine:
    key: str
    planned: Optional[Decimal]  # in the current month's saved plan, if any
    pattern: Optional[SpendingPattern]
    # how it is bought, in plain words
    words: str = ""
    # the user said it is for this month only
    only_this_month: bool = False


@dataclass(frozen=True)
class SpendingProfile:
    month: Tuple[int, int]
    plan_exists: bool
    lines: List[SpendingLine]
    not_applicable: Tuple[str, ...]
    patterns: Dict[str, SpendingPattern]
    # described, but the month's saved plan has no budget for it (2.13.2)
    not_in_plan: Tuple[str, ...] = ()

    @property
    def missing(self) -> List[str]:
        """Spending lines of the plan with no stated pattern (flexible) — a
        line for this month only is not a habit to ask about."""
        return [
            line.key
            for line in self.lines
            if line.pattern is None and not line.only_this_month
        ]


def spending_profile(db: Session, ctx: UserContext) -> SpendingProfile:
    """The current month's spending lines (user lines and MITA's suggestions
    — not bills, not savings) with what the user said about each, by the one
    rule of ``spending_patterns.line_patterns``: a MITA line one of the
    user's own lines takes the place of is no line of its own here, and the
    user's line shows how they said they buy it."""
    year, month = ctx.today.year, ctx.today.month
    view = plan_queries.month_plan(db, ctx, year, month)
    totals = view.base_by_line()
    spending = {
        line: amount
        for line, amount in totals.items()
        if amount > ZERO and not is_bill_key(line) and not is_set_aside(line)
    }
    statements = stored_statements(db, ctx.user_id)
    found = line_patterns(
        statements,
        own_lines_replace(db, ctx, set(totals)),
        period_answers(db, ctx.user_id),
    )
    patterns = {**found.patterns, **{k: p for k, p in view.once.items() if p}}
    keys = sorted(
        set(spending)
        | {
            k
            for k, p in patterns.items()
            if p.kind != KIND_NOT_APPLICABLE and k not in spending
        },
        key=lambda k: (not is_user_line(k), -(spending.get(k) or ZERO), k),
    )
    return SpendingProfile(
        month=(year, month),
        plan_exists=bool(totals),
        lines=[
            SpendingLine(
                k,
                spending.get(k),
                patterns.get(k),
                (
                    describe_once(patterns.get(k), view.purchase_days(k))
                    if k in view.once
                    else describe(patterns.get(k))
                ),
                k in view.once,
            )
            for k in keys
        ],
        not_applicable=tuple(
            sorted(k for k, p in patterns.items() if p.kind == KIND_NOT_APPLICABLE)
        ),
        patterns=patterns,
        not_in_plan=(
            not_in_plan(db, ctx, statements, found.patterns, totals, year, month)
            if totals
            else ()
        ),
    )


def not_in_plan(
    db: Session,
    ctx: UserContext,
    statements: Mapping[str, Statement],
    patterns: Mapping[str, SpendingPattern],
    held: Collection[str],
    year: int,
    month: int,
) -> Tuple[str, ...]:
    """The lines the user described that a saved month (``held``: the lines
    its budget holds) has nothing for — a new preview budgets them or asks
    (``queries/described``). A line with no purchase in the month is not
    missing from it. ``patterns``: MITA's lines, by the one rule
    (``line_patterns``)."""
    own = described.own_lines(db, ctx, statements, held, year, month).waiting
    mita = {line: p for line, p in patterns.items() if line in ENGINE_BUCKETS}
    return tuple(
        item.line
        for item in described.not_budgeted({**mita, **own}, held, year, month)
        if item.reason != described.NO_PURCHASE_THIS_MONTH
    )


def own_lines_replace(
    db: Session, ctx: UserContext, lines: Optional[Set[str]] = None
) -> Dict[str, Tuple[str, ...]]:
    """``{the user's own line: the MITA lines it takes the place of}`` in the
    plan they use: this month's (``lines``, when the caller has read it), else
    next month's, else their latest earlier one (``expense_lines``: a MITA
    line the plan keeps was not replaced in it)."""
    year, month = ctx.today.year, ctx.today.month
    replacements = stored_replacements(db, ctx.user_id)
    if not replacements:
        return {}
    if lines is None:
        lines = {line for _day, line in month_base_plan(db, ctx.user_id, year, month)}
    if not lines:
        following = (year + 1, 1) if month == 12 else (year, month + 1)
        lines = {line for _day, line in month_base_plan(db, ctx.user_id, *following)}
    if not lines:
        earlier = latest_plan_month_before(db, ctx.user_id, year, month)
        if earlier is not None:
            lines = {line for _day, line in month_base_plan(db, ctx.user_id, *earlier)}
    return line_map(lines or (), replacements).replaces


def resolve_pattern_line(db: Session, ctx: UserContext, name: str) -> str:
    """The line a name refers to when the user describes how they buy:

    * one of the user's own lines (saved, or in this or next month's plan),
      by name or ``my:`` id;
    * otherwise one of MITA's lines, by code or display name ("Groceries");
    * otherwise a line of the user's own not created yet ("Cat food" — its
      amount comes with ``preview_monthly_budget(budget_lines=…)``).
    """
    text = " ".join(str(name or "").split())
    folded = text.casefold()
    own = set(budget_lines.stored_lines(db, ctx))
    year, month = ctx.today.year, ctx.today.month
    following = (year + 1, 1) if month == 12 else (year, month + 1)
    for y, m in ((year, month), following):
        own |= {
            c for (_d, c) in month_base_plan(db, ctx.user_id, y, m) if is_user_line(c)
        }
    own |= {k for k in stored_patterns(db, ctx.user_id) if is_user_line(k)}
    for key in own:
        if folded in (key.casefold(), label(key).casefold()):
            return key
    for code in ENGINE_BUCKETS:
        if folded in (code.casefold(), PLAN_LABELS.get(code, "").casefold()):
            return code
    try:
        return line_key(text)
    except ValueError:
        raise ValidationError(
            "Name the budget line as the user said it (1 to 40 characters), or "
            "one of MITA's lines."
        ) from None


def count_question(
    line_label: str, pattern: SpendingPattern, year: int, month: int
) -> Optional[str]:
    """The question to ask when a number of purchases a month cannot be held
    every month ("five times a month on Saturdays"), or None. MITA never
    fits fewer purchases by itself (independent review 2026-12-21)."""
    problem = count_conflict(pattern)
    if problem is None:
        return None
    month_name = date(year, month, 1).strftime("%B %Y")
    have = matching_days(pattern, year, month)
    if pattern.weekdays:
        days = " and ".join(WEEKDAY_NAMES[d].capitalize() for d in pattern.weekdays)
        frequency = "weekly" if len(pattern.weekdays) == 1 else "weekdays"
        ask = (
            f"Ask the user: every {days} (frequency {frequency}), or "
            f"{pattern.times_per_month} purchases with another day too?"
        )
    else:
        ask = "Ask the user: every day (frequency daily), or fewer purchases a month?"
    return (
        f"{line_label}: {problem} ({month_name} has {have}). {ask} Nothing is "
        "saved until they answer: MITA never fits fewer purchases by itself."
    )


def day_question(line_label: str, pattern: SpendingPattern) -> Optional[str]:
    """The question to ask once about "once a week, on Saturday or Sunday":
    one purchase a week, on a day MITA only proposes (owner brief
    2026-12-22, §3A — never both days, never a day chosen in silence)."""
    if not one_of_several_days(pattern):
        return None
    return (
        f"{line_label}: {describe(pattern)} is ONE purchase a week. Ask once: "
        "which of these days suits them, or do they buy on each of them "
        "(frequency weekdays)? Until they say, the day is MITA's proposal."
    )


def next_purchases(pattern: SpendingPattern, today: date, count: int = 4) -> List[date]:
    return next_dates(pattern, today)[:count]

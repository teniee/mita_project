"""Budget allocation (``daily_plan``) joined with ledger spend.

Allocation comes from persisted plan rows only. A month the app has not
materialized yet has no allocation here — this layer never calls
``ensure_month_plan`` (it writes) and never computes a preview.

Lines are grouped for display by ``app.mcp.categories`` (an expense category
is shown with its paired plan bucket, e.g. ``gas`` with ``transport gas``);
every figure is still a sum of stored rows.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Dict, Iterable, List, Mapping, Optional, Set, Tuple

from sqlalchemy.orm import Session

from app.core.category_priority import is_set_aside
from app.mcp.categories import group_lines, line_key, line_source, regroup_by_day
from app.mcp.queries import ledger
from app.mcp.queries.obligations import obligation_names
from app.mcp.queries.periods import UserContext, month_days, month_position
from app.services.core.engine.budget_forecast_engine import (
    DailyPlanData,
    ForecastResult,
    compute_forecast,
)
from app.services.core.engine.counted_purchases import AmountMark, amount_marks_of
from app.services.core.engine.income_fit import IncomeShortfall, Lowered, lowered_of
from app.services.core.engine.realtime_rebalancer import REALTIME_ADJUSTMENT_KEY
from app.services.core.engine.spending_schedule import (
    SpendingPattern,
    line_kinds_of,
    only_this_month_of,
    plan_saved_on,
    purchase_dates,
    schedule_since_of,
)
from app.services.expense_lines import NO_LINES, LineMap, month_line_map
from app.services.monthly_plan_service import (
    base_planned_amount,
    budget_rows,
    goal_reservations,
    month_plan_rows,
)
from app.services.obligation_lines import MonthCommitments, is_bill_key
from app.services.obligation_lines import month_commitments as shared_commitments
from app.services.obligation_lines import month_is_keyed, plan_shortfall

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class MonthPlan:
    """One read of the month's ``daily_plan`` rows and everything the
    status, the forecast and the calendar derive from it."""

    # every row, as stored: (local day, line) -> planned_amount
    planned: Dict[Tuple[date, str], Decimal]
    # real budget rows with every in-month adjustment backed out (the
    # reviewed plan, ``monthly_plan_service.month_base_plan``)
    base: Dict[Tuple[date, str], Decimal]
    # line kinds stamped on the rows (``spending_schedule``); empty = legacy
    kinds: Dict[str, str]
    generated: bool  # ``month_has_plan``
    # money MITA's in-month redistribution moved INTO lines (the positive
    # ``_mita_realtime_adjustment_v1`` amounts)
    redistributed: Decimal
    # which line an expense counts on (``expense_lines``): the ledger's rule
    lines: LineMap = NO_LINES
    # the user's local date this month's plan was first saved in ChatGPT
    # (``spending_schedule.PLAN_SAVED_ON_KEY``); None = not known
    saved_on: Optional[date] = None
    # the day a line was first given purchase dates in this month's plan,
    # when after the plan itself (``spending_schedule.SCHEDULE_SINCE_KEY``)
    schedule_since: Mapping[str, date] = field(default_factory=dict)
    # the lines the user said are for this month only, each with how it is
    # bought this month (``spending_schedule.ONLY_THIS_MONTH_KEY``)
    once: Mapping[str, Optional[SpendingPattern]] = field(default_factory=dict)
    # what each line's amount is — the user's limit, what its purchases cost,
    # or not said (``counted_purchases.AMOUNT_KEY``)
    amounts: Mapping[str, AmountMark] = field(default_factory=dict)
    # what the user's goals reserve in the month, beside the plan
    goals: Decimal = ZERO
    # what MITA lowered of its own suggestions when it opened the month, for
    # want of income (``income_fit.LOWERED_KEY``)
    lowered: Mapping[str, Lowered] = field(default_factory=dict)

    def purchase_days(self, line: str) -> Tuple[date, ...]:
        """The dates the reviewed plan holds money on for ``line``."""
        return tuple(
            sorted(day for (day, code), a in self.base.items() if code == line and a)
        )

    def described(
        self, patterns: Mapping[str, SpendingPattern], year: int, month: int
    ) -> Dict[str, SpendingPattern]:
        """The patterns that describe this plan's planned lines: a stated
        pattern does only when it gives the plan's own dates (one changed
        after the month was saved applies once it is saved again); a line
        for this month only has its own."""
        found: Dict[str, SpendingPattern] = {}
        for line, kind in self.kinds.items():
            if kind != "planned":
                continue
            pattern = self.once.get(line) or patterns.get(line)
            if pattern is not None and tuple(
                purchase_dates(pattern, year, month)
            ) == self.purchase_days(line):
                found[line] = pattern
        return found

    @property
    def keyed(self) -> bool:
        return month_is_keyed(c for _, c in self.planned)

    def base_by_line(self) -> Dict[str, Decimal]:
        totals: Dict[str, Decimal] = defaultdict(lambda: ZERO)
        for (_, line), amount in self.base.items():
            totals[line] += amount
        return dict(totals)


def month_plan(db: Session, ctx: UserContext, year: int, month: int) -> MonthPlan:
    """The month's plan rows, read once (an indexed range scan). ``planned``
    is keyed by the line each row belongs to under the ledger's rule
    (``expense_lines``): a real budget row is its own line; a row the ledger
    generated for spending under an expense category before that rule (a
    ``gas`` row covered from other lines) is shown on the line the spending
    now counts on — never as a line of its own — until the month's next
    write re-derives it."""
    rows = month_plan_rows(db, ctx.user_id, year, month)
    real = budget_rows(rows)
    base: Dict[Tuple[date, str], Decimal] = {}
    for row in real:
        day = row.date.date() if hasattr(row.date, "date") else row.date
        key = (day, row.category or "")
        base[key] = base.get(key, ZERO) + base_planned_amount(row)
    lines = month_line_map(db, ctx.user_id, {line for _, line in base})
    planned: Dict[Tuple[date, str], Decimal] = defaultdict(lambda: ZERO)
    moved = ZERO
    for row in rows:
        # daily_plan.date is midnight UTC of the user's LOCAL day; its UTC
        # date is that local day (monthly_plan_service invariant).
        day = row.date.date() if hasattr(row.date, "date") else row.date
        line = lines.line_of(row.category or "uncategorized")
        planned[(day, line)] += Decimal(str(row.planned_amount or 0))
        meta = row.plan_json if isinstance(row.plan_json, dict) else {}
        adjustment = Decimal(str(meta.get(REALTIME_ADJUSTMENT_KEY) or 0))
        if adjustment > ZERO:
            moved += adjustment
    return MonthPlan(
        planned=dict(planned),
        base=base,
        kinds=line_kinds_of(r for r in rows if r.goal_id is None),
        generated=bool(real),
        redistributed=moved,
        lines=lines,
        saved_on=plan_saved_on(r for r in real if r.goal_id is None),
        schedule_since=schedule_since_of(r for r in real if r.goal_id is None),
        once=only_this_month_of(r for r in real if r.goal_id is None),
        amounts=amount_marks_of(r for r in real if r.goal_id is None),
        goals=goal_reservations(rows),
        lowered=lowered_of(r for r in rows if r.goal_id is None),
    )


def budgeted_lines(
    base: Mapping[Tuple[date, str], Decimal], buckets: Set[str]
) -> Set[str]:
    """The lines the month's budget has money for, as they are shown: those of
    the reviewed plan (``MonthPlan.base``), and what is set aside for goals,
    whose reservation is a plan of its own outside the base. Any other line
    holds only what MITA moved there from other budgets to cover spending the
    budget has no line for — never a plan, whatever its rows add up to. One
    rule for the status, the forecast's warnings and the calendar."""
    return {line_key(code, buckets) for (_, code), a in base.items() if a > ZERO} | {
        code for code in buckets if is_set_aside(code)
    }


@dataclass(frozen=True)
class CategoryStatus:
    category: str
    planned: Decimal
    spent: Decimal
    label: str = ""
    codes: Tuple[str, ...] = ()
    # Who decides the line's amount (categories.line_source); None for
    # spending the budget has no line for.
    source: Optional[str] = None
    # False for spending with no budget line: ``planned`` is then what MITA
    # moved there from other budgets to cover it (``budgeted_lines``)
    budgeted: bool = True

    @property
    def remaining(self) -> Decimal:
        return self.planned - self.spent


@dataclass(frozen=True)
class DayStatus:
    day: date
    planned: Decimal
    spent: Decimal
    # the same day without bill lines (R3): what today's plan leaves for
    # everything that is not a bill or money set aside
    everyday_planned: Decimal = ZERO
    everyday_spent: Decimal = ZERO


def bill_line_keys(
    codes: Iterable[str], buckets: Set[str], commitment_lines: Iterable[str]
) -> Set[str]:
    """The budget lines that are bills (R3): the month's commitments
    (``obligation_lines.month_commitments``: each saved payment counting in
    the month, on its own line or — in a legacy plan — its category's, and
    rent / mortgage / utilities lines without a saved payment) and every
    saved payment's own line in the plan. The calendar's "Bills &
    commitments" group and ``today``'s everyday figures use this one rule."""
    return {line_key(c, buckets) for c in commitment_lines} | {
        c for c in codes if is_bill_key(c)
    }


@dataclass(frozen=True)
class BudgetStatus:
    year: int
    month: int
    position: str  # past | current | future
    plan_generated: bool
    categories: List[CategoryStatus]
    total_planned: Decimal
    total_spent: Decimal
    today: Optional[DayStatus]
    other_currencies: Tuple[str, ...]
    redistributed: Decimal = ZERO
    # the month's forecast (``plan_forecast``): what is left to spend, and
    # what the plan asks for beyond the income; None without a plan
    forecast: Optional[ForecastResult] = None
    lowered: Mapping[str, Lowered] = field(default_factory=dict)
    everyday_held: Decimal = ZERO  # ``held_together``


def held_together(remaining: Iterable[Decimal]) -> Decimal:
    """What the everyday budgets still hold of their own amounts, added up.
    Each is that budget's own; together they are money to spend only as far as
    the month has it (``ForecastResult.left_to_spend``)."""
    return sum((max(ZERO, left) for left in remaining), ZERO)


def month_spent(
    db: Session, ctx: UserContext, year: int, month: int, view: MonthPlan
) -> Dict[Tuple[date, str], Decimal]:
    """The month's spend keyed by plan line exactly as the ledger rebuild
    keys it (a linked payment on its obligation's line in a keyed month; fuel
    recorded as ``gas`` on the Fuel line, ``expense_lines``)."""
    first, last = month_days(year, month)
    return ledger.spend_by_day_and_category(
        db, ctx, first, last, keyed=view.keyed, lines=view.lines
    )


def budget_status(
    db: Session,
    ctx: UserContext,
    year: int,
    month: int,
    *,
    with_redistribution: bool = True,
) -> BudgetStatus:
    view = month_plan(db, ctx, year, month)
    plan_generated = view.generated
    planned = view.planned
    spent = month_spent(db, ctx, year, month, view)

    planned_by_cat: Dict[str, Decimal] = defaultdict(lambda: ZERO)
    spent_by_cat: Dict[str, Decimal] = defaultdict(lambda: ZERO)
    for (_, category), amount in planned.items():
        planned_by_cat[category] += amount
    for (_, category), amount in spent.items():
        spent_by_cat[category] += amount

    names = obligation_names(db, ctx)
    in_budget = budgeted_lines(view.base, set(planned_by_cat))
    categories = sorted(
        (
            CategoryStatus(
                category=key,
                planned=line_planned,
                spent=line_spent,
                label=name,
                codes=tuple(codes),
                source=line_source(codes, line_planned) if key in in_budget else None,
                budgeted=key in in_budget,
            )
            for key, name, codes, line_planned, line_spent in group_lines(
                planned_by_cat,
                spent_by_cat,
                names,
                getattr(spent, "sources", None),
            )
        ),
        key=lambda item: (-item.planned, -item.spent, item.category),
    )

    position = month_position(ctx, year, month)
    commitments = commitments_from(db, ctx, year, month, view)
    today = None
    buckets = {c for _, c in planned}
    bills = bill_line_keys(buckets | {c for _, c in spent}, buckets, commitments.lines)
    if position == "current":
        # Today's spending allocations: a line that sets money aside (savings,
        # goal reservations) is not something to spend today; a bill line is
        # not free to spend either (R3), so the everyday figures leave it out.

        def day_sum(amounts, everyday_only: bool) -> Decimal:
            return sum(
                (
                    v
                    for (d, c), v in amounts.items()
                    if d == ctx.today
                    and not is_set_aside(c)
                    and not (everyday_only and line_key(c, buckets) in bills)
                ),
                ZERO,
            )

        today = DayStatus(
            day=ctx.today,
            planned=day_sum(planned, False),
            spent=day_sum(spent, False),
            everyday_planned=day_sum(planned, True),
            everyday_spent=day_sum(spent, True),
        )

    first, last = month_days(year, month)
    return BudgetStatus(
        year=year,
        month=month,
        position=position,
        plan_generated=plan_generated,
        categories=categories,
        total_planned=sum(planned.values(), ZERO),
        total_spent=sum(spent.values(), ZERO),
        everyday_held=held_together(
            c.remaining
            for c in categories
            if c.budgeted
            and c.category not in bills
            and not any(is_set_aside(code) for code in c.codes)
        ),
        today=today,
        other_currencies=ledger.other_currencies_in_range(db, ctx, first, last),
        redistributed=(
            view.redistributed if plan_generated and with_redistribution else ZERO
        ),
        forecast=(
            plan_forecast(ctx, year, month, view, spent, commitments)
            if plan_generated
            else None
        ),
        lowered=view.lowered,
    )


@dataclass(frozen=True)
class MonthForecast:
    year: int
    month: int
    position: str
    plan_generated: bool
    result: Optional[ForecastResult]
    # without a plan: what was recorded in the month (a fact, never a balance)
    spent_total: Optional[Decimal] = None
    # the lines the budget has money for (``budgeted_lines``)
    budgeted: frozenset = frozenset()
    lowered: Mapping[str, Lowered] = field(default_factory=dict)


def month_forecast(
    db: Session, ctx: UserContext, year: int, month: int
) -> MonthForecast:
    """``compute_forecast`` over persisted allocation + ledger spend.

    The engine is called with the user's LOCAL today. Goals are reported by
    the goals tool, so none are passed here.
    """
    position = month_position(ctx, year, month)
    view = month_plan(db, ctx, year, month)
    if not view.generated:
        spent = month_spent(db, ctx, year, month, view)
        return MonthForecast(
            year, month, position, False, None, sum(spent.values(), ZERO)
        )

    spent = month_spent(db, ctx, year, month, view)
    commitments = commitments_from(db, ctx, year, month, view)
    result = plan_forecast(ctx, year, month, view, spent, commitments)
    return MonthForecast(
        year,
        month,
        position,
        True,
        result,
        budgeted=frozenset(
            budgeted_lines(view.base, {category for _, category in view.planned})
        ),
        lowered=view.lowered,
    )


def plan_forecast(
    ctx: UserContext,
    year: int,
    month: int,
    view: MonthPlan,
    spent: Dict[Tuple[date, str], Decimal],
    commitments: MonthCommitments,
) -> ForecastResult:
    """The month's one forecast, for the status, the forecast and the calendar:
    its bills (``commitments``) held, and never more left to spend than the
    income on file leaves (owner decision 2026-12-23, ``income_fit``)."""
    needs, paid = by_display_line(commitments, view.planned)
    income = ctx.stated_monthly_income
    return forecast_from_rows(
        view.planned,
        spent,
        year,
        month,
        ctx.today,
        needs,
        paid,
        income,
        plan_shortfall(commitments, view.base_by_line(), view.goals, income),
    )


def commitments_from(
    db: Session, ctx: UserContext, year: int, month: int, view: MonthPlan
) -> MonthCommitments:
    """The month's commitments on the stored lines, exactly as the ledger
    rebuild and the mobile API compute them (``obligation_lines``): the
    reviewed (base) plan, the saved payments due and what linked expenses
    paid."""
    return shared_commitments(
        db, ctx.user_id, year, month, view.base_by_line(), view.keyed
    )


def by_display_line(
    commitments: MonthCommitments, planned: Mapping[Tuple[date, str], Decimal]
) -> Tuple[Dict[str, Decimal], Dict[str, Decimal]]:
    """What each bill needs this month and what the expenses linked to it
    paid, keyed by the budget line it is shown on. A bill shown on a paired
    line ("public_transport" on "transport public") never takes that line's
    everyday allowance with it."""
    buckets = {category for _, category in planned}
    needs: Dict[str, Decimal] = defaultdict(lambda: ZERO)
    paid: Dict[str, Decimal] = defaultdict(lambda: ZERO)
    for line, need in commitments.needs.items():
        needs[line_key(line, buckets)] += need
    for line, amount in commitments.paid.items():
        paid[line_key(line, buckets)] += amount
    return dict(needs), dict(paid)


def forecast_from_rows(
    planned: Dict[Tuple[date, str], Decimal],
    spent: Dict[Tuple[date, str], Decimal],
    year: int,
    month: int,
    today: date,
    commitments: Optional[Mapping[str, Decimal]] = None,
    commitments_paid: Optional[Mapping[str, Decimal]] = None,
    monthly_income: Optional[Decimal] = None,
    income_shortfall: Optional[IncomeShortfall] = None,
) -> ForecastResult:
    """The forecast engine over per-(day, category) plan and spend, regrouped
    by budget line exactly as ``get_budget_forecast`` does. ``commitments`` and
    ``commitments_paid``: ``month_commitments`` (unpaid bills are kept out of
    the safe daily figure; only a linked expense pays a saved payment). The
    sign-in page's fictional month has no income to hold its plan against."""
    buckets = {category for _, category in planned}
    planned = regroup_by_day(planned, buckets)
    spent = regroup_by_day(spent, buckets)
    keys = set(planned) | set(spent)
    plan_data = [
        DailyPlanData(
            date=day,
            category=category,
            planned_amount=planned.get((day, category), ZERO),
            spent_amount=spent.get((day, category), ZERO),
        )
        for day, category in sorted(keys)
    ]
    return compute_forecast(
        daily_plans=plan_data,
        goals=[],
        year=year,
        month=month,
        today=today,
        commitments=commitments,
        commitments_paid=commitments_paid,
        monthly_income=monthly_income,
        income_shortfall=income_shortfall,
    )

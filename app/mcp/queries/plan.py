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
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from sqlalchemy.orm import Session

from app.core.category_priority import is_set_aside
from app.mcp.categories import group_lines, line_key, line_source, regroup_by_day
from app.mcp.queries import ledger
from app.mcp.queries.obligations import obligation_names
from app.mcp.queries.periods import UserContext, month_days, month_position
from app.services.core.engine.available_money import Budget, MonthMoney, month_money
from app.services.core.engine.budget_forecast_engine import (
    RISK_PACE_RATIO,
    CategoryForecast,
    DailyPlanData,
    ForecastResult,
    category_forecast,
    compute_forecast,
)
from app.services.core.engine.counted_purchases import AmountMark, amount_marks_of
from app.services.core.engine.forward_spend import Evidence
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
from app.services.financial_features import enabled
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
    # each date's own plan: what the reviewed plan put on it, less what MITA's
    # redistribution took from it since. ``planned`` moves with the payments
    # (``bill_timing``: an easel planned for the 23rd and paid on the 25th has
    # its money on the 25th there); this does not
    own_day: Mapping[Tuple[date, str], Decimal] = field(default_factory=dict)
    # what MITA lowered of its own suggestions when it opened the month, for
    # want of income (``income_fit.LOWERED_KEY``)
    lowered: Mapping[str, Lowered] = field(default_factory=dict)

    evidence: Optional[Evidence] = None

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

    def limits(self) -> Dict[str, Decimal]:
        """Each budget's own amount as it was reviewed, on the line it is
        shown on: before MITA moved anything between its lines."""
        buckets = {code for _, code in self.planned}
        totals: Dict[str, Decimal] = defaultdict(lambda: ZERO)
        for line, amount in self.base_by_line().items():
            totals[line_key(line, buckets)] += amount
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
    own_day: Dict[Tuple[date, str], Decimal] = {}
    for row in real:
        day = row.date.date() if hasattr(row.date, "date") else row.date
        key = (day, row.category or "")
        reviewed = base_planned_amount(row)
        base[key] = base.get(key, ZERO) + reviewed
        taken = min(ZERO, _redistributed(row))
        own_day[key] = own_day.get(key, ZERO) + max(ZERO, reviewed + taken)
    lines = month_line_map(
        db, ctx.user_id, {line for _, line in base}, date(year, month, 1)
    )
    planned: Dict[Tuple[date, str], Decimal] = defaultdict(lambda: ZERO)
    moved = ZERO
    for row in rows:
        # daily_plan.date is midnight UTC of the user's LOCAL day; its UTC
        # date is that local day (monthly_plan_service invariant).
        day = row.date.date() if hasattr(row.date, "date") else row.date
        line = lines.line_of(row.category or "uncategorized")
        planned[(day, line)] += Decimal(str(row.planned_amount or 0))
        moved += max(ZERO, _redistributed(row))
    facts = None
    if (
        real
        and (year, month) == (ctx.today.year, ctx.today.month)
        and enabled("FORECAST_V2", ctx)
    ):
        from app.services.forecast_evidence import evidence

        facts = evidence(
            db,
            ctx.user_id,
            year,
            month,
            ctx.today,
            rows,
            zone=ctx.timezone,
            currency=ctx.currency,
        )
    return MonthPlan(
        evidence=facts,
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
        own_day=own_day,
        lowered=lowered_of(r for r in rows if r.goal_id is None),
    )


def _redistributed(row) -> Decimal:
    """What MITA's in-month redistribution moved to a row (above 0) or from it."""
    meta = row.plan_json if isinstance(row.plan_json, dict) else {}
    return Decimal(str(meta.get(REALTIME_ADJUSTMENT_KEY) or 0))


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
    limit: Decimal = ZERO  # the reviewed plan's own amount (``MonthPlan.base``)

    @property
    def remaining(self) -> Decimal:
        return self.planned - self.spent


# What a line's money is for, in ``month_money_of``.
EVERYDAY, NO_LINE, BILL, SET_ASIDE = "everyday", "no_line", "bill", "set_aside"


@dataclass(frozen=True)
class LineFigures:
    line: str
    use: str  # EVERYDAY | NO_LINE | BILL | SET_ASIDE
    limit: Decimal  # the reviewed plan's amount
    planned: Decimal  # what its rows hold now, with what MITA moved
    spent: Decimal


def plan_start(year: int, month: int, saved_on: Optional[date]) -> Optional[date]:
    """The day this month's plan began, inside the month: the day it was first
    saved in ChatGPT when that is after the 1st, else None (the 1st)."""
    if saved_on is None:
        return None
    first, last = month_days(year, month)
    if saved_on <= first or saved_on > last:
        return None
    return saved_on


# How many days of a plan have to be gone before a budget has a pace at all: one
# purchase on the first day is half of a small budget and says nothing.
MIN_PACE_DAYS = 3


@dataclass(frozen=True)
class LinePace:
    """How fast a budget is spent, and over how many days of its plan."""

    forecast: CategoryForecast
    days: int  # the plan's days so far, today included

    @property
    def known(self) -> bool:
        return self.days >= MIN_PACE_DAYS

    @property
    def lasts(self) -> Optional[int]:
        """Days the rest lasts at this pace: 0 when it is used up, None while
        nothing is spent or it is too early to tell."""
        days = self.forecast.days_until_exhausted
        return days if self.known or days == 0 else None


def line_paces(
    lines: Iterable[LineFigures],
    spent_on: Mapping[Tuple[date, str], Decimal],
    year: int,
    month: int,
    today: date,
    begun: Optional[date],
    money: Optional[MonthMoney],
    evidence: Optional[Evidence] = None,
) -> Dict[str, LinePace]:
    """How fast each budget is spent, over the days its plan covers.

    A plan begun on December 22 covers ten days, so three of ten are gone on
    the 24th, not twenty-four of thirty-one: counted from the 1st, a budget
    63% used was "on pace" and its rest "lasted 14 more days". A budget with spending recorded before the plan
    began covers the whole month. The rest that has to last is what can still
    be spent (``MonthMoney``). The formula is the forecast engine's own."""
    first, last = month_days(year, month)
    found = {}
    for x in lines:
        since = first
        if begun is not None and not any(
            amount
            for (day, line), amount in spent_on.items()
            if line == x.line and first <= day < begun
        ):
            since = begun
        lived = max(0, (min(today, last) - since).days + 1)
        routine = x.spent
        if evidence is not None:
            since = evidence.start
            lived = max(0, (today - since).days + 1)
            routine = sum(
                (
                    e.amount
                    for e in evidence.expenses
                    if e.line == x.line
                    and not e.payment
                    and e.one_off is False
                    and e.line not in evidence.scheduled
                    and since <= e.day <= today
                ),
                ZERO,
            )
        known = money.lines.get(x.line) if money is not None else None
        found[x.line] = LinePace(
            category_forecast(
                x.line,
                x.planned,
                routine,
                lived,
                (last - since).days + 1,
                rest=known.available if known is not None else None,
            ),
            lived,
        )
    return found


def month_money_of(
    lines: Iterable[LineFigures],
    forecast: ForecastResult,
    names: Optional[Mapping[str, str]] = None,
) -> MonthMoney:
    """What can still be spent on each budget of a month that has not ended,
    and why it is less than the budget's own rest: one function for the budget
    status, the forecast, the calendar and everything read from them
    (``available_money``). Lines in the order the budget shows them;
    ``names``: the user's names for their saved payments."""
    lines = list(lines)
    known = {x.line for x in lines}
    held: Dict[str, Decimal] = defaultdict(lambda: ZERO)
    for code, amount in forecast.held_by_bill.items():
        held[line_key(code, known)] += amount
    # what each payment asks of the month beyond its own money in the plan; one
    # the plan has no line for asks for all of it
    bills = {code: amount for code, amount in held.items() if code not in known}
    moved: Dict[str, Decimal] = {}
    for x in lines:
        if x.use != BILL:
            continue
        more = held[x.line] + x.spent - x.limit
        taken = x.planned - x.limit
        if taken > ZERO > more - taken:
            # MITA moved money here that the payment does not need: spending of
            # another kind counts on the same line (an older month)
            moved[x.line] = taken
            more -= taken
        bills[x.line] = more
    return month_money(
        [
            Budget(x.line, x.limit, x.planned, x.spent, budgeted=x.use == EVERYDAY)
            for x in lines
            if x.use in (EVERYDAY, NO_LINE)
        ],
        forecast.left_to_spend,
        bills={line: amount for line, amount in bills.items() if amount},
        moved=moved,
        # a goal's reservation is beside the reviewed plan: what its rows hold
        savings=forecast.savings_set_aside
        - sum((x.planned - x.spent for x in lines if x.use == SET_ASIDE), ZERO),
        income=forecast.not_covered,
        names=names,
    )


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
    # what each budget can still spend, and why it is less than its own rest;
    # None without a plan and for a month that has ended
    money: Optional[MonthMoney] = None


def line_figures(
    view: MonthPlan,
    spent: Mapping[Tuple[date, str], Decimal],
    commitments: MonthCommitments,
) -> List[LineFigures]:
    """Every line of the month and what its money is for, in the order the
    budget shows them."""
    planned_by, spent_by = _by_line(view.planned), _by_line(spent)
    buckets = set(planned_by)
    in_budget = budgeted_lines(view.base, buckets)
    bills = bill_line_keys(buckets | set(spent_by), buckets, commitments.lines)
    limits = view.limits()
    found = []
    for key, _name, codes, planned, used in group_lines(planned_by, spent_by):
        if any(is_set_aside(code) for code in codes):
            use = SET_ASIDE
        elif key in bills:
            use = BILL
        else:
            use = EVERYDAY if key in in_budget else NO_LINE
        found.append(LineFigures(key, use, limits.get(key, ZERO), planned, used))
    return sorted(found, key=lambda x: (-x.planned, -x.spent, x.line))


def _by_line(amounts: Mapping[Tuple[date, str], Decimal]) -> Dict[str, Decimal]:
    totals: Dict[str, Decimal] = defaultdict(lambda: ZERO)
    for (_, line), amount in amounts.items():
        totals[line] += amount
    return totals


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

    planned_by_cat = _by_line(planned)
    spent_by_cat = _by_line(spent)
    names = obligation_names(db, ctx)
    in_budget = budgeted_lines(view.base, set(planned_by_cat))
    limits = view.limits()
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
                limit=limits.get(key, ZERO),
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
    forecast = (
        plan_forecast(ctx, year, month, view, spent, commitments)
        if plan_generated
        else None
    )

    return BudgetStatus(
        year=year,
        month=month,
        position=position,
        plan_generated=plan_generated,
        categories=categories,
        total_planned=sum(planned.values(), ZERO),
        total_spent=sum(spent.values(), ZERO),
        today=today,
        other_currencies=ledger.other_currencies_in_range(db, ctx, first, last),
        redistributed=(
            view.redistributed if plan_generated and with_redistribution else ZERO
        ),
        forecast=forecast,
        lowered=view.lowered,
        money=(
            month_money_of(line_figures(view, spent, commitments), forecast, names)
            if forecast is not None and position != "past"
            else None
        ),
    )


@dataclass(frozen=True)
class EverydayPace:
    """How fast the money for every day goes, the bills left out.

    The engine's pace is everything spent so far over the days elapsed: a rent
    paid on the 1st is then the spending of each day ahead, and a household
    with 1,345.25 left and 39.97 a day of everyday spending reads "danger". The
    engine's figures stay (the app has the same ones; changing them is the
    team's decision), and MITA says what they leave out."""

    bills: Decimal  # paid so far: bills, and money put aside
    a_day: Decimal  # everyday spending over the days the plan has lived
    # the last day what is left covers at that pace; None = the whole month
    lasts_through: Optional[date]


def everyday_pace(
    lines: Iterable[LineFigures], result: ForecastResult, today: date, since: date
) -> EverydayPace:
    """``since``: the plan's first day, or the month's."""
    lines = list(lines)
    everyday = sum((x.spent for x in lines if x.use in (EVERYDAY, NO_LINE)), ZERO)
    bills = sum((x.spent for x in lines if x.use in (BILL, SET_ASIDE)), ZERO)
    days = (today - since).days + 1
    left = max(ZERO, result.left_to_spend)
    lasts = None
    if everyday * result.days_remaining > left * days:
        lasts = today + timedelta(days=int(left * days / everyday))
    return EverydayPace(
        bills=bills,
        a_day=(everyday / days).quantize(Decimal("0.01"), ROUND_HALF_UP),
        lasts_through=lasts,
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
    # the budgets spent faster than their plan, the fastest first
    at_risk: Tuple[CategoryForecast, ...] = ()
    lowered: Mapping[str, Lowered] = field(default_factory=dict)
    # the day the plan began, when after the 1st and nothing was recorded
    # before it, and what was spent per day since
    begun: Optional[date] = None
    pace_since_begun: Optional[Decimal] = None
    # this month's pace without its bills; None for another month
    everyday: Optional[EverydayPace] = None


def _at_risk(
    lines: Sequence[LineFigures],
    paces: Mapping[str, LinePace],
    view: MonthPlan,
    today: date,
) -> Tuple[CategoryForecast, ...]:
    """The budgets spent at least ``RISK_PACE_RATIO`` times as fast as their
    plan, the fastest first. Not in it: a bill or money put aside, which are
    paid at once; a purchase made on a date the budget has it on, however early
    in the month that is; and spending with no budget line that other budgets
    covered in full - what MITA moved there is no plan to be ahead of. In the
    plan's first two days only a budget that is over its limit is in it."""
    buckets = {code for _, code in view.planned}
    due: Dict[str, Decimal] = defaultdict(lambda: ZERO)
    for (day, code), amount in view.base.items():
        if view.kinds.get(code) == "planned" and day <= today:
            due[line_key(code, buckets)] += amount
    found = [
        paces[x.line].forecast
        for x in lines
        if paces[x.line].forecast.overspend_ratio >= RISK_PACE_RATIO
        and (paces[x.line].known or x.spent > (x.limit or x.planned))
        and (
            (x.use == EVERYDAY and not (x.line in due and x.spent <= due[x.line]))
            or (x.use == NO_LINE and x.spent > x.planned)
        )
    ]
    return tuple(sorted(found, key=lambda c: c.overspend_ratio, reverse=True))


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
    lines = line_figures(view, spent, commitments)
    money = month_money_of(lines, result) if position != "past" else None
    buckets = {category for _, category in view.planned}
    spent_on = regroup_by_day(spent, buckets)
    begun = plan_start(year, month, view.saved_on)
    if begun is not None and any(a and day < begun for (day, _), a in spent.items()):
        begun = None  # they recorded the days before it too
    if position != "current":
        begun = None
    paces = line_paces(
        lines,
        spent_on,
        year,
        month,
        ctx.today,
        plan_start(year, month, view.saved_on),
        money,
        view.evidence,
    )
    return MonthForecast(
        year,
        month,
        position,
        True,
        result,
        at_risk=tuple(
            c
            for c in _at_risk(lines, paces, view, ctx.today)
            if result.projection is None or c.category in result.projection.repeating
        ),
        lowered=view.lowered,
        begun=begun,
        pace_since_begun=(
            (result.total_spent / ((ctx.today - begun).days + 1)).quantize(
                Decimal("0.01"), ROUND_HALF_UP
            )
            if begun is not None
            else None
        ),
        everyday=(
            everyday_pace(lines, result, ctx.today, begun or date(year, month, 1))
            if position == "current"
            else None
        ),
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
        evidence=view.evidence,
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
    evidence: Optional[Evidence] = None,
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
        evidence=evidence,
    )

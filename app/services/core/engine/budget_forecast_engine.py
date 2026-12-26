"""
Budget Forecast Engine — MITA Problem 3.

"At current pace, you'll run out of dining_out budget in 6 days."
"Safe daily limit for the rest of the month: $64.20"
"Projected month-end balance: -$278.00 (danger)"

DESIGN PHILOSOPHY:
- Pure computation, zero DB access. Route fetches data; engine calculates.
- All arithmetic in Decimal — never float for financial data.
- Graceful degradation: no data → "no_data" status, no crashes.
- Category "at risk" threshold: burning > 120% of planned daily pace.
- Status thresholds: warning when projected overspend < 10% of plan,
  danger when projected overspend >= 10% of plan.
- Money the plan sets aside (savings, goal reservations, investments —
  category_priority.SET_ASIDE_CATEGORIES) is part of the plan but never
  spendable: the safe daily limit leaves out what those lines still hold.
  The month-end projection and status still compare spending with the whole
  plan (owner decision 2026-10-23 covers the safe daily limit; see
  docs/brand/AUTH-UI-DESIGN.md for why the projection waits for the pace fix).
- A plan never makes money: in a month that has not ended, what the income on
  file does not cover is not there to spend, and a plan that asks for more than
  the income is never "on_track" (owner decision 2026-12-23, ``income_fit``).
"""

from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Mapping, Optional

from app.core.category_priority import is_sacred, is_set_aside
from app.core.financial_constants import FinancialConstants
from app.services.core.engine.forward_spend import Evidence, Projection, project
from app.services.core.engine.income_fit import IncomeShortfall

# ---------------------------------------------------------------------------
# Tunable thresholds
# ---------------------------------------------------------------------------

# Category is "at risk" if its daily pace exceeds planned pace by this ratio.
RISK_PACE_RATIO: Decimal = Decimal("1.20")

# Projected balance thresholds: how far over budget before escalating status.
# warning  → projected overspend is in (0, DANGER_RATIO * total_planned)
# danger   → projected overspend >= DANGER_RATIO * total_planned
DANGER_RATIO: Decimal = Decimal("0.10")

# Average days per month (used only for fractional months_remaining on goals).
AVG_DAYS_MONTH: Decimal = Decimal("30.44")

_ZERO = Decimal("0")
_CENT = Decimal("0.01")


# ---------------------------------------------------------------------------
# Input data classes — DB-agnostic, set by the route layer
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DailyPlanData:
    """One row from the daily_plan table, pre-converted by the route."""

    date: date
    category: str
    planned_amount: Decimal
    spent_amount: Decimal


@dataclass(frozen=True)
class GoalData:
    """One active row from the goals table, pre-converted by the route."""

    goal_id: str
    title: str
    target_amount: Decimal
    saved_amount: Decimal
    monthly_contribution: Optional[Decimal]  # None if not set by user
    target_date: Optional[date]


# ---------------------------------------------------------------------------
# Output data classes
# ---------------------------------------------------------------------------


@dataclass
class CategoryForecast:
    """Spending projection for a single budget category."""

    category: str
    monthly_planned: Decimal  # total planned for the month
    monthly_spent: Decimal  # total spent so far this month
    daily_pace: Decimal  # avg actual spend per calendar day elapsed
    planned_per_day: Decimal  # monthly_planned / days_in_month
    overspend_ratio: Decimal  # daily_pace / planned_per_day; 1.0 = on track
    days_until_exhausted: Optional[int]  # None = no spending yet; 0 = already exhausted

    def to_dict(self) -> Dict:
        return {
            "category": self.category,
            "monthly_planned": float(self.monthly_planned),
            "monthly_spent": float(self.monthly_spent),
            "pace": float(self.daily_pace),
            "budget_per_day": float(self.planned_per_day),
            "overspend_ratio": float(self.overspend_ratio),
            "days_until_exhausted": self.days_until_exhausted,
        }


@dataclass
class GoalForecast:
    """Month-end projection for a single savings goal."""

    goal_id: str
    title: str
    target_amount: Decimal
    saved_amount: Decimal
    remaining: Decimal
    target_date: Optional[date]
    months_remaining: Optional[Decimal]
    required_monthly_contribution: Optional[Decimal]  # to hit goal on time
    projected_saved: Optional[Decimal]
    on_track: bool
    shortfall: Decimal  # 0 if on track

    def to_dict(self) -> Dict:
        return {
            "goal_id": self.goal_id,
            "title": self.title,
            "target": float(self.target_amount),
            "saved": float(self.saved_amount),
            "remaining": float(self.remaining),
            "target_date": self.target_date.isoformat() if self.target_date else None,
            "months_remaining": (
                float(self.months_remaining)
                if self.months_remaining is not None
                else None
            ),
            "required_monthly_contribution": (
                float(self.required_monthly_contribution)
                if self.required_monthly_contribution is not None
                else None
            ),
            "projected_saved": (
                float(self.projected_saved)
                if self.projected_saved is not None
                else None
            ),
            "on_track": self.on_track,
            "shortfall": float(self.shortfall),
        }


@dataclass
class ForecastResult:
    """Full budget forecast for a user for a given month."""

    year: int
    month: int
    days_in_month: int
    days_elapsed: int  # calendar days from month start to today (inclusive)
    days_remaining: int  # days_in_month - days_elapsed
    total_planned: Decimal  # sum of all planned_amount for the month
    total_spent: Decimal  # sum of all spent_amount so far
    remaining_budget: Decimal  # total_planned - total_spent
    # what the set-aside lines still hold: per line max(0, planned - deposited)
    savings_set_aside: Decimal
    current_daily_pace: Decimal  # total_spent / days_elapsed
    # left_to_spend / days_remaining; None when no day is left after today (a
    # month's last day, or a past month): a future-day average cannot be
    # calculated (ME-2), never 0.00
    safe_daily_limit: Optional[Decimal]
    projected_month_end_spend: Decimal  # total_spent + pace * days_remaining
    # total_planned - not_covered - projected_spend
    projected_month_end_balance: Decimal
    status: str  # "on_track" | "warning" | "danger" | "no_data"
    categories_at_risk: List[CategoryForecast]  # sorted desc by overspend_ratio
    all_categories: List[CategoryForecast]  # sorted desc by monthly_planned
    goals: List[GoalForecast]
    # what the month's bills still need: per bill max(0, expected - recorded)
    commitments_reserved: Decimal = _ZERO
    held_by_bill: Mapping[str, Decimal] = field(default_factory=dict)
    # remaining_budget - not_covered - savings_set_aside - commitments_reserved:
    # what is left to spend — on a month's last day, what is left today (ME-2)
    left_to_spend: Decimal = _ZERO
    # the part of the plan the income on file does not cover: planned, but not
    # money anybody has. 0 when it covers the plan, is unknown, or the month
    # has ended
    not_covered: Decimal = _ZERO
    # what the month asks for beyond the income, with the payments as they are
    # now; None when it fits (``income_fit.shortfall_of``)
    income_shortfall: Optional[IncomeShortfall] = None
    # the days still to live on, today included: days_remaining + 1 in the
    # current month (1 on its last day), all of a month ahead, 0 once it ended
    days_left: int = 0
    projection: Optional[Projection] = None

    @property
    def average_from_today(self) -> Optional[Decimal]:
        """``left_to_spend`` over ``days_left``: what is left, spread evenly
        over today and every day after it. None on the month's last day and
        later, as ``safe_daily_limit`` (ME-2), and when the month is short:
        nobody spends "-3.75 a day", there is nothing to spread.

        ``safe_daily_limit`` divides the same money by the days AFTER today:
        how much each of them may cost if nothing more is spent today. The two
        use distinct labels. For example, 165.20 gives 23.60 per day over
        seven days including today and 27.53 over the six days after it."""
        if not self.days_left or self.safe_daily_limit is None:
            return None
        if self.left_to_spend < _ZERO:
            return None
        return _q(self.left_to_spend / Decimal(self.days_left))

    def to_dict(self) -> Dict:
        return {
            "year": self.year,
            "month": self.month,
            "days_in_month": self.days_in_month,
            "days_elapsed": self.days_elapsed,
            "days_remaining": self.days_remaining,
            "total_planned": float(self.total_planned),
            "total_spent": float(self.total_spent),
            "remaining_budget": float(self.remaining_budget),
            "savings_set_aside": float(self.savings_set_aside),
            "commitments_reserved": float(self.commitments_reserved),
            "current_daily_pace": float(self.current_daily_pace),
            "safe_daily_limit": (
                float(self.safe_daily_limit)
                if self.safe_daily_limit is not None
                else None
            ),
            "left_to_spend": float(self.left_to_spend),
            "not_covered_by_income": float(self.not_covered),
            "income_shortfall": (
                self.income_shortfall.to_dict() if self.income_shortfall else None
            ),
            "projected_month_end_spend": float(self.projected_month_end_spend),
            "projected_month_end_balance": float(self.projected_month_end_balance),
            "status": self.status,
            "categories_at_risk": [c.to_dict() for c in self.categories_at_risk],
            "all_categories": [c.to_dict() for c in self.all_categories],
            "goals": [g.to_dict() for g in self.goals],
        }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _q(value: Decimal) -> Decimal:
    """Quantize Decimal to 2 decimal places (half-up rounding)."""
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def _months_remaining_from_today(target_date: date, today: date) -> Decimal:
    """
    Fractional months between today and target_date.

    Returns Decimal("0") if target_date is today or in the past.
    Uses 30.44 avg days/month for consistent projections.
    """
    if target_date <= today:
        return _ZERO
    days = (target_date - today).days
    return _q(Decimal(str(days)) / AVG_DAYS_MONTH)


def _compute_goal_forecast(goal: GoalData, today: date) -> GoalForecast:
    """Project a single savings goal forward in time."""
    remaining = max(_ZERO, _q(goal.target_amount - goal.saved_amount))

    # ── Goal already fully funded ────────────────────────────────────────────
    if remaining <= _ZERO:
        return GoalForecast(
            goal_id=goal.goal_id,
            title=goal.title,
            target_amount=goal.target_amount,
            saved_amount=goal.saved_amount,
            remaining=_ZERO,
            target_date=goal.target_date,
            months_remaining=None,
            required_monthly_contribution=_ZERO,
            projected_saved=goal.saved_amount,
            on_track=True,
            shortfall=_ZERO,
        )

    # ── No deadline: cannot project, show raw state ─────────────────────────
    if goal.target_date is None:
        return GoalForecast(
            goal_id=goal.goal_id,
            title=goal.title,
            target_amount=goal.target_amount,
            saved_amount=goal.saved_amount,
            remaining=remaining,
            target_date=None,
            months_remaining=None,
            required_monthly_contribution=None,
            projected_saved=None,
            on_track=False,
            shortfall=remaining,
        )

    months_remaining = _months_remaining_from_today(goal.target_date, today)

    # ── Deadline has passed ──────────────────────────────────────────────────
    if months_remaining <= _ZERO:
        return GoalForecast(
            goal_id=goal.goal_id,
            title=goal.title,
            target_amount=goal.target_amount,
            saved_amount=goal.saved_amount,
            remaining=remaining,
            target_date=goal.target_date,
            months_remaining=_ZERO,
            required_monthly_contribution=None,
            projected_saved=goal.saved_amount,
            on_track=False,
            shortfall=remaining,
        )

    # ── Normal case: project forward ─────────────────────────────────────────
    required_monthly = _q(remaining / months_remaining)

    monthly_contribution = goal.monthly_contribution or _ZERO
    projected_saved = _q(goal.saved_amount + monthly_contribution * months_remaining)

    on_track = projected_saved >= goal.target_amount
    shortfall = max(_ZERO, _q(goal.target_amount - projected_saved))

    return GoalForecast(
        goal_id=goal.goal_id,
        title=goal.title,
        target_amount=goal.target_amount,
        saved_amount=goal.saved_amount,
        remaining=remaining,
        target_date=goal.target_date,
        months_remaining=months_remaining,
        required_monthly_contribution=required_monthly,
        projected_saved=projected_saved,
        on_track=on_track,
        shortfall=shortfall,
    )


def category_forecast(
    category: str,
    planned: Decimal,
    spent: Decimal,
    days_elapsed: int,
    days: int,
    rest: Optional[Decimal] = None,
) -> CategoryForecast:
    """One category's pace over the ``days`` its plan covers, ``days_elapsed``
    of them begun (today counts): a whole month here; the plan's own days for
    a plan begun mid-month (``app.mcp.queries.plan.line_paces``). ``rest``:
    what can still be spent on it, when that is not ``planned - spent``."""
    days_d = Decimal(str(days))
    # Use max(1, days_elapsed) to avoid ZeroDivisionError; when days_elapsed==0
    # total_spent will also be 0, so pace stays 0 regardless.
    days_elapsed_d = Decimal(str(max(1, days_elapsed)))

    # Average spend per elapsed calendar day
    daily_pace = _q(spent / days_elapsed_d) if days_elapsed > 0 else _ZERO

    # How much was planned per day?
    planned_per_day = (
        _q(planned / days_d) if days_d > _ZERO and planned > _ZERO else _ZERO
    )

    # Overspend ratio: pace vs planned rate
    if planned_per_day > _ZERO:
        overspend_ratio = _q(daily_pace / planned_per_day)
    elif daily_pace > _ZERO:
        # spending in a category with $0 planned → effectively infinite ratio;
        # cap at 9.99 to keep JSON sane.
        overspend_ratio = Decimal("9.99")
    else:
        overspend_ratio = _ZERO

    # Days until budget is exhausted at current pace
    remaining = planned - spent if rest is None else rest
    days_until_exhausted: Optional[int]
    if remaining <= _ZERO:
        days_until_exhausted = 0  # already exhausted
    elif daily_pace > _ZERO:
        days_until_exhausted = int(
            (remaining / daily_pace).to_integral_value(rounding=ROUND_HALF_UP)
        )
    else:
        days_until_exhausted = None  # no spending → not exhaustible

    return CategoryForecast(
        category=category,
        monthly_planned=planned,
        monthly_spent=spent,
        daily_pace=daily_pace,
        planned_per_day=planned_per_day,
        overspend_ratio=overspend_ratio,
        days_until_exhausted=days_until_exhausted,
    )


def _compute_category_forecasts(
    daily_plans: List[DailyPlanData],
    days_in_month: int,
    days_elapsed: int,
) -> List[CategoryForecast]:
    """
    Aggregate DailyPlan rows by category and compute per-category metrics.

    days_elapsed: number of calendar days since month start (inclusive of today).
    When days_elapsed == 0 (future month), all paces will be 0.
    """
    # Aggregate totals by category
    planned_by_cat: Dict[str, Decimal] = {}
    spent_by_cat: Dict[str, Decimal] = {}

    for p in daily_plans:
        cat = p.category
        planned_by_cat[cat] = planned_by_cat.get(cat, _ZERO) + p.planned_amount
        spent_by_cat[cat] = spent_by_cat.get(cat, _ZERO) + p.spent_amount

    return [
        category_forecast(
            cat,
            monthly_planned,
            spent_by_cat.get(cat, _ZERO),
            days_elapsed,
            days_in_month,
        )
        for cat, monthly_planned in planned_by_cat.items()
    ]


def _still_set_aside(daily_plans: List[DailyPlanData]) -> Decimal:
    """What the set-aside lines still hold: per line, planned minus what was
    deposited into it, never below zero.

    A line its deposits already filled holds nothing back, and a deposit
    beyond the line's plan has left the remaining budget through total_spent
    already — subtracting it again would count it twice.
    """
    planned: Dict[str, Decimal] = {}
    deposited: Dict[str, Decimal] = {}
    for p in daily_plans:
        if is_set_aside(p.category):
            planned[p.category] = planned.get(p.category, _ZERO) + p.planned_amount
            deposited[p.category] = deposited.get(p.category, _ZERO) + p.spent_amount
    return sum((max(_ZERO, planned[c] - deposited[c]) for c in planned), _ZERO)


def is_recordable(category: str) -> bool:
    """True for a category an expense can be recorded under (MITA's expense
    vocabulary, ``FinancialConstants.VALID_TRANSACTION_CATEGORIES``, income
    aside). Recording a bill is how MITA knows it is paid, so only such a
    category can hold money back as a bill."""
    key = (category or "").strip().lower()
    return key != "income" and key in FinancialConstants.VALID_TRANSACTION_CATEGORIES


def is_bill_line(category: str) -> bool:
    """An essential plan line that is a bill MITA can see paid: SACRED, not set
    aside, and recordable — rent, mortgage, utilities. No expense is ever
    recorded under the other SACRED names (the budget engine's medical
    insurance allowance; school fees, debt repayment, online courses), so a
    payment could never release them: they stay protected from rebalancing
    but are everyday money, not bills (R3, docs/chatgpt-app/r3-bills-reserve.md)."""
    return (
        is_sacred(category) and not is_set_aside(category) and is_recordable(category)
    )


def commitment_expectations(
    base_planned: Mapping[str, Decimal],
    saved_due: Mapping[str, Decimal],
) -> Dict[str, Decimal]:
    """What each bill needs this month, before anything is recorded, keyed by
    stored category.

    Bills: essential lines MITA can see paid (``is_bill_line``: rent,
    mortgage, utilities) and the recordable categories of the user's saved
    payments due this month (``monthly_obligations.obligations_due``). Each
    needs its category's reviewed plan — the base plan, before in-month
    rebalancing, because a rebalancing credit to a bill's line is not a
    second bill — or the saved payments due on it when they are more, never
    both.
    """
    lines = {
        c for c, amount in base_planned.items() if amount > _ZERO and is_bill_line(c)
    } | {c for c, amount in saved_due.items() if amount > _ZERO and is_recordable(c)}
    return {c: max(base_planned.get(c, _ZERO), saved_due.get(c, _ZERO)) for c in lines}


def held_for_bills(
    daily_plans: List[DailyPlanData],
    commitments: Mapping[str, Decimal],
    paid: Optional[Mapping[str, Decimal]] = None,
) -> Dict[str, Decimal]:
    """Per bill, what is not paid yet: never below zero, so a bill paid in
    full (or above its plan) holds nothing back, and spending beyond it has
    already left the remaining budget through total_spent.

    ``paid``: for bills MITA can identify (saved payments), what the expenses
    the user linked to them paid — the only thing that settles them
    (``obligation_lines``). A bill absent from it (rent / utilities stated
    without a saved payment) counts what is recorded on its line."""
    paid = paid or {}
    recorded: Dict[str, Decimal] = {}
    for p in daily_plans:
        if p.category in commitments:
            recorded[p.category] = recorded.get(p.category, _ZERO) + p.spent_amount
    return {
        c: max(_ZERO, need - (paid[c] if c in paid else recorded.get(c, _ZERO)))
        for c, need in commitments.items()
    }


def _still_reserved(
    daily_plans: List[DailyPlanData],
    commitments: Mapping[str, Decimal],
    paid: Optional[Mapping[str, Decimal]] = None,
) -> Decimal:
    return sum(held_for_bills(daily_plans, commitments, paid).values(), _ZERO)


def _determine_status(
    projected_balance: Decimal,
    total_planned: Decimal,
    days_elapsed: int,
    shortfall: Optional[IncomeShortfall] = None,
) -> str:
    """
    Map (projected_balance, total_planned, days_elapsed) → status string.

    "no_data"  — no spending data available yet (future month or empty plan)
    "on_track" — projected month-end balance >= 0
    "warning"  — projected overspend < 10% of total plan
    "danger"   — projected overspend >= 10% of total plan

    A plan that asks for more than the income (``shortfall``) is a "warning"
    or a "danger" by the same 10%, before anything is spent and before the
    month begins: it cannot work as it is.
    """
    begun = days_elapsed > 0 and total_planned > _ZERO
    if not begun and shortfall is None:
        return "no_data"

    # How much over budget as a fraction of the plan?
    over_fraction = _ZERO
    if begun and projected_balance < _ZERO:
        over_fraction = (-projected_balance) / total_planned
    if shortfall is not None:
        over_fraction = max(over_fraction, shortfall.missing / shortfall.asked)

    if over_fraction <= _ZERO:
        return "on_track"
    return "danger" if over_fraction >= DANGER_RATIO else "warning"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def compute_forecast(
    daily_plans: List[DailyPlanData],
    goals: List[GoalData],
    year: int,
    month: int,
    today: Optional[date] = None,
    commitments: Optional[Mapping[str, Decimal]] = None,
    commitments_paid: Optional[Mapping[str, Decimal]] = None,
    monthly_income: Optional[Decimal] = None,
    income_shortfall: Optional[IncomeShortfall] = None,
    evidence: Optional[Evidence] = None,
) -> ForecastResult:
    """
    Compute full budget forecast for a user for the given month.

    Args:
        daily_plans:  All DailyPlan rows for the month, pre-fetched by the route.
        goals:        Active Goal rows for the user, pre-fetched by the route.
        year:         Target year.
        month:        Target month (1–12).
        today:        Override date.today() for testing. Defaults to date.today().
        commitments:  ``commitment_expectations(...)`` for the month: what each
                      bill needs. Unpaid bills are kept out of the
                      safe daily limit (owner decision 2026-10-25). None = no
                      reserve.
        commitments_paid: per bill MITA can identify, what the expenses linked
                      to it paid (``obligation_lines.month_commitments``).
                      Bills not in it count what is recorded on their line.
        monthly_income: the income on file (``income_fit.income_on_file``);
                      None = not known. A month that has not ended never says
                      more is left to spend than it leaves.
        income_shortfall: what the month asks for beyond that income
                      (``obligation_lines.plan_shortfall``). Past months take
                      neither: they were lived on another income.

    Returns:
        ForecastResult with all projection metrics.
    """
    if today is None:
        today = date.today()

    days_in_month = monthrange(year, month)[1]
    month_start = date(year, month, 1)
    month_end = date(year, month, days_in_month)

    # ── Temporal context ─────────────────────────────────────────────────────
    if today < month_start:
        # Querying a future month — no spending data exists yet
        days_elapsed = 0
        days_remaining = days_left = days_in_month
    elif today > month_end:
        # Past month — fully elapsed, no future days
        days_elapsed = days_in_month
        days_remaining = days_left = 0
    else:
        # Current month
        days_elapsed = today.day
        days_remaining = days_in_month - today.day
        days_left = days_remaining + 1

    # ── Goal forecasts (computed even when no plan data) ─────────────────────
    goal_forecasts = [_compute_goal_forecast(g, today) for g in goals]

    # ── No DailyPlan data ────────────────────────────────────────────────────
    if not daily_plans:
        return ForecastResult(
            year=year,
            month=month,
            days_in_month=days_in_month,
            days_elapsed=days_elapsed,
            days_remaining=days_remaining,
            days_left=days_left,
            total_planned=_ZERO,
            total_spent=_ZERO,
            remaining_budget=_ZERO,
            savings_set_aside=_ZERO,
            current_daily_pace=_ZERO,
            safe_daily_limit=_ZERO,
            projected_month_end_spend=_ZERO,
            projected_month_end_balance=_ZERO,
            status="no_data",
            categories_at_risk=[],
            all_categories=[],
            goals=goal_forecasts,
        )

    # ── Global aggregates ────────────────────────────────────────────────────
    total_planned = sum((p.planned_amount for p in daily_plans), _ZERO)
    total_spent = sum((p.spent_amount for p in daily_plans), _ZERO)
    remaining_budget = total_planned - total_spent

    # Savings, goal reservations and investments: in the plan, not for spending.
    savings_set_aside = _still_set_aside(daily_plans)
    # Bills planned and not recorded yet: in the plan, needed for the bills.
    held_by_bill = held_for_bills(daily_plans, commitments or {}, commitments_paid)
    commitments_reserved = sum(held_by_bill.values(), _ZERO)

    days_remaining_d = Decimal(str(days_remaining))

    # Pace: if no days elapsed yet, pace = 0 (nothing spent in a future month)
    if days_elapsed > 0:
        days_elapsed_d = Decimal(str(days_elapsed))
        current_daily_pace = _q(total_spent / days_elapsed_d)
    else:
        current_daily_pace = _ZERO

    # What the plan holds beyond the income is not money: it leaves what is
    # left to spend, never the savings or the bills.
    if today > month_end:
        monthly_income = income_shortfall = None
    not_covered = (
        max(_ZERO, total_planned - monthly_income)
        if monthly_income is not None
        else _ZERO
    )

    # Safe limit: how much can be spent per remaining day and still end the
    # month at 0 without touching the money the plan sets aside.
    left_to_spend = (
        remaining_budget - not_covered - savings_set_aside - commitments_reserved
    )
    # No day after today (the last day, a past month): not applicable, never
    # 0.00 — what is left today is left_to_spend (owner decision ME-2).
    safe_daily_limit = (
        _q(left_to_spend / days_remaining_d) if days_remaining > 0 else None
    )

    # Projection: if no pace yet, projected spend = total already spent
    projected_month_end_spend = _q(total_spent + current_daily_pace * days_remaining_d)
    projected_month_end_balance = _q(
        total_planned - not_covered - projected_month_end_spend
    )

    # ── Category-level forecasts ─────────────────────────────────────────────
    all_categories = _compute_category_forecasts(
        daily_plans, days_in_month, days_elapsed
    )

    categories_at_risk = sorted(
        [c for c in all_categories if c.overspend_ratio >= RISK_PACE_RATIO],
        key=lambda c: c.overspend_ratio,
        reverse=True,
    )

    # all_categories ordered by monthly_planned desc (biggest budget first)
    all_categories_sorted = sorted(
        all_categories,
        key=lambda c: c.monthly_planned,
        reverse=True,
    )

    # ── Overall status ───────────────────────────────────────────────────────
    status = _determine_status(
        projected_month_end_balance, total_planned, days_elapsed, income_shortfall
    )

    projection = None
    if evidence is not None and month_start <= today <= month_end:
        projection = project(evidence, left_to_spend, days_remaining)
        current_daily_pace = projection.daily
        projected_month_end_spend = _q(
            total_spent + commitments_reserved + projection.future
        )
        projected_month_end_balance = _q(left_to_spend - projection.future)
        known_gap = left_to_spend - projection.scheduled < _ZERO
        status = _determine_status(
            projected_month_end_balance, total_planned, days_elapsed, income_shortfall
        )
        if known_gap and total_planned <= 0:
            status = "danger"
        elif not known_gap and income_shortfall is None and projection.insufficient:
            status = "no_data"
        categories_at_risk = [
            c for c in categories_at_risk if c.category in projection.repeating
        ]

    return ForecastResult(
        year=year,
        month=month,
        days_in_month=days_in_month,
        days_elapsed=days_elapsed,
        days_remaining=days_remaining,
        days_left=days_left,
        total_planned=total_planned,
        total_spent=total_spent,
        remaining_budget=remaining_budget,
        savings_set_aside=savings_set_aside,
        current_daily_pace=current_daily_pace,
        safe_daily_limit=safe_daily_limit,
        left_to_spend=left_to_spend,
        projected_month_end_spend=projected_month_end_spend,
        projected_month_end_balance=projected_month_end_balance,
        status=status,
        categories_at_risk=categories_at_risk,
        all_categories=all_categories_sorted,
        goals=goal_forecasts,
        commitments_reserved=commitments_reserved,
        held_by_bill=held_by_bill,
        projection=projection,
        not_covered=not_covered,
        income_shortfall=income_shortfall,
    )

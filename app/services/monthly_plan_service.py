"""Lazy, idempotent materialization of a user's monthly budget plan.

WHY THIS EXISTS
---------------
Onboarding persisted exactly one month of ``daily_plan`` rows — the month the
user onboarded in — and nothing ever created the next one. An account onboarded
in August had zero rows for September, so on 1 September the whole product went
blank at once: ``/api/calendar/saved/{y}/{m}`` returned ``{"calendar": []}``, the
dashboard fell through to its ``monthly_income / 30`` placeholder and rendered
"$0 of $0" for a user whose income it knew, and spending prevention — the stated
core differentiator — answered "no budget set" for every category. No scheduler
existed to fill the gap, and ``POST /calendar/generate`` computed a projection it
never wrote down.

CORRECTNESS DOES NOT DEPEND ON A SCHEDULER. The month is materialized lazily, on
the first request that needs it, by :func:`ensure_month_plan`. A cron job may be
added later purely to warm months ahead of the first read; if it never runs, or
runs twice, or races a user request, the result is identical.

THIS IS NOT A SECOND BUDGET ALGORITHM. Every number it writes comes from the
existing canonical path:

* per-category monthly totals come from the user's own most recent persisted
  month (:func:`_base_month_allocations`) or, when they have none, from
  ``generate_budget_from_answers`` — the same function onboarding calls;
* those totals are laid out over the target month's days by
  ``distribute_budget_over_days`` — the same distributor onboarding calls, with
  the same weekday/weekend and fixed/spread/clustered behavior — except the
  user's saved bills, which are placed in full on their due dates
  (``monthly_obligations.dated_obligations``, the rule the reviewed budget
  uses too; owner decision 2026-11-02, F-8);
* the rows are written by ``save_calendar_for_user`` — the same upsert
  onboarding calls;
* spend for the new month is accrued by ``rebuild_month_plan`` — the same ledger
  rebuild a transaction write calls.
"""

from __future__ import annotations

import calendar as calendar_module
import logging
from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Dict, Iterable, Mapping, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.category_priority import is_set_aside
from app.db.models import McpUserProfile
from app.db.models.daily_plan import DailyPlan
from app.db.models.user import User
from app.services.calendar_service_real import save_calendar_for_user
from app.services.core.engine.bill_timing import bill_timing_of
from app.services.core.engine.calendar_engine import (
    CATEGORY_BEHAVIOR,
    CalendarDay,
    distribute_budget_over_days,
)
from app.services.core.engine.counted_purchases import (
    AMOUNT_KEY,
    IS_PURCHASES,
    AmountMark,
    amount_marks_of,
    count_again,
    counted_mark,
)
from app.services.core.engine.expense_tracker import (
    TRANSACTION_GENERATED_PLAN_KEY,
    local_day_of,
    lock_user_ledger,
    rebuild_month_plan,
    user_timezone_of,
)
from app.services.core.engine.income_fit import (
    LOWERED_KEY,
    Lowered,
    income_on_file,
    lower_suggestions,
    lowered_json,
    lowered_of,
    still_lowered,
)
from app.services.core.engine.realtime_rebalancer import REALTIME_ADJUSTMENT_KEY
from app.services.core.engine.spending_schedule import (
    LINE_KIND_KEY,
    LINE_OBLIGATION,
    LINE_SET_ASIDE,
    PLAN_SAVED_ON_KEY,
    SpendingPattern,
    lay_out_line,
    line_kinds_of,
    only_this_month_of,
    plan_saved_on,
)
from app.services.core.engine.user_budget_lines import PlanDoesNotFit
from app.services.monthly_obligations import dated_obligations
from app.services.obligation_lines import bill_key, is_bill_key

logger = logging.getLogger(__name__)

# (due date, category, amount): one date a saved bill is due on in a month.
DatedBill = Tuple[date, str, Decimal]


ZERO = Decimal("0.00")

# How far back to look for a month to roll forward from. A user who returns
# after two years gets a plan rebuilt from their profile rather than from a
# stale allocation that predates every income change they have made since.
MAX_TEMPLATE_LOOKBACK_MONTHS = 24

# How many candidate plan rows to inspect when locating a template month. The
# SQL filter (planned_amount != 0, goal_id IS NULL) already removes ordinary
# transaction-ghost rows, which carry a zero allocation; only a ghost the
# rebalancer has credited survives it, and those are a handful per month. A
# couple of hundred rows therefore reaches years back. If a pathological
# account ever exhausted it, the effect is a graceful fall back to the
# profile-derived plan, and _find_template_month logs that it happened.
TEMPLATE_SCAN_ROW_LIMIT = 400


@dataclass
class MonthPlanResult:
    """Outcome of :func:`ensure_month_plan`.

    ``created`` is the one bit callers act on: it is True only when this call is
    the one that materialized the month. Everything else is diagnostics.
    """

    year: int
    month: int
    exists: bool
    created: bool
    source: str  # "existing" | "rollover" | "profile" | "unavailable"
    template_month: Optional[Tuple[int, int]] = None
    row_count: int = 0
    planned_total: Decimal = ZERO
    categories: Dict[str, Decimal] = field(default_factory=dict)
    reason: str = ""


# ---------------------------------------------------------------------------
# Month arithmetic
# ---------------------------------------------------------------------------


def month_bounds(year: int, month: int) -> Tuple[datetime, datetime]:
    """Half-open ``[start, next_start)`` naive-UTC bounds of a calendar month.

    Naive datetimes mean UTC everywhere in this codebase, and the sync engine
    pins ``timezone=UTC`` on the session, so these compare correctly against the
    timestamptz ``daily_plan.date`` column. Half-open is deliberate: an
    inclusive end built from ``day_to_range`` misses a row stored at
    23:59:59.5 on the last day.
    """
    _validate_month(year, month)
    start = datetime.combine(date(year, month, 1), time.min)
    if month == 12:
        end = datetime.combine(date(year + 1, 1, 1), time.min)
    else:
        end = datetime.combine(date(year, month + 1, 1), time.min)
    return start, end


def _validate_month(year: int, month: int) -> None:
    if not 1 <= month <= 12:
        raise ValueError(f"month must be 1-12, got {month}")
    if not 1900 <= year <= 9999:
        raise ValueError(f"year out of range: {year}")


def _month_index(year: int, month: int) -> int:
    """Months since year 0 — makes ordering and 'N months earlier' trivial."""
    return year * 12 + (month - 1)


def _previous_month(year: int, month: int) -> Tuple[int, int]:
    return (year - 1, 12) if month == 1 else (year, month - 1)


# ---------------------------------------------------------------------------
# Reading what is already persisted
# ---------------------------------------------------------------------------


def stated_income(db: Session, user_id: UUID) -> Optional[Decimal]:
    """The monthly income on file, None when nobody gave one
    (``income_fit.income_on_file``)."""
    found = (
        db.query(
            User.monthly_income, User.has_onboarded, McpUserProfile.income_confirmed_at
        )
        .outerjoin(McpUserProfile, McpUserProfile.user_id == User.id)
        .filter(User.id == user_id)
        .first()
    )
    if found is None:
        return None
    amount, onboarded, confirmed_at = found
    return income_on_file(amount, bool(onboarded) or confirmed_at is not None)


def _is_transaction_generated(row: DailyPlan) -> bool:
    """True for a row ``rebuild_month_plan`` invented to hold orphan spend.

    Those rows exist so that a transaction in a month with no plan is not lost.
    They carry ``planned_amount = 0`` and are NOT evidence that a budget exists —
    treating them as such is precisely how "the month has rows, so it must be
    fine" would keep the September bug alive after the fix.
    """
    metadata = row.plan_json if isinstance(row.plan_json, dict) else {}
    return metadata.get(TRANSACTION_GENERATED_PLAN_KEY) is True


def _base_planned_amount(row: DailyPlan) -> Decimal:
    """This row's allocation with any in-month rebalance backed out.

    Real-time redistribution writes a signed delta into ``plan_json`` when it
    moves money between categories for the rest of a month. That delta is a
    correction to THIS month only. Rolling the post-rebalance number forward
    would make a one-off August overspend permanently shrink the September
    dining budget and permanently inflate whatever category absorbed it — the
    cut would compound every month, and a PROTECTED category shaved as a
    last-resort donor would never recover. Read through it — and through the
    bill-timing delta (``bill_timing``: a bill's money moved to the date it
    was paid), which is just as derived.
    """
    planned = Decimal(str(row.planned_amount or 0))
    metadata = row.plan_json if isinstance(row.plan_json, dict) else {}
    raw_adjustment = metadata.get(REALTIME_ADJUSTMENT_KEY)
    try:
        timing = bill_timing_of(metadata)
    except Exception:  # noqa: BLE001 - a corrupt marker must not lose the row
        logger.warning("monthly_plan: unreadable bill timing on plan row %s", row.id)
        timing = ZERO
    if raw_adjustment is None:
        return planned - timing
    try:
        return planned - Decimal(str(raw_adjustment)) - timing
    except Exception:  # noqa: BLE001 - a corrupt marker must not lose the row
        logger.warning(
            "monthly_plan: unreadable realtime adjustment %r on plan row %s",
            raw_adjustment,
            row.id,
        )
        return planned - timing


def _month_rows(db: Session, user_id: UUID, year: int, month: int):
    start, end = month_bounds(year, month)
    return (
        db.query(DailyPlan)
        .filter(
            DailyPlan.user_id == user_id,
            DailyPlan.date >= start,
            DailyPlan.date < end,
        )
        .order_by(DailyPlan.date, DailyPlan.category)
        .all()
    )


def _budget_rows(rows) -> list:
    """Rows that represent an actual budget allocation for the month.

    Excludes:
    * transaction-generated rows (zero allocation, see above);
    * goal reservations (``goal_id`` set) — ``GoalBudgetSyncService`` owns those
      and re-creates them per month from the goal's own target date. A month
      that has only goal rows has no budget, and copying a goal row forward
      would double-book the contribution once goal sync ran on the new month.

    Judged on the BASE allocation: a bill's due-date row whose money moved to
    the day the bill was paid early (``bill_timing``) shows 0 and is still
    the reviewed plan's row.
    """
    return [
        row
        for row in rows
        if row.goal_id is None
        and not _is_transaction_generated(row)
        and _base_planned_amount(row) != 0
    ]


# Public names for readers that load a month's rows once and derive the
# rest themselves (app/mcp/queries/plan.month_plan).
def month_plan_rows(db: Session, user_id: UUID, year: int, month: int):
    """Every ``daily_plan`` row of the month, in date and category order."""
    return _month_rows(db, user_id, year, month)


def budget_rows(rows) -> list:
    """The rows that are a real allocation (``_budget_rows``)."""
    return _budget_rows(rows)


def base_planned_amount(row: DailyPlan) -> Decimal:
    """A row's allocation with every in-month adjustment backed out."""
    return _base_planned_amount(row)


def goal_reservations(rows) -> Decimal:
    """What the user's goals reserve in a month, on rows of their own beside
    its budget (``GoalBudgetSyncService``)."""
    return sum(
        (Decimal(str(r.planned_amount or 0)) for r in rows if r.goal_id is not None),
        ZERO,
    )


def month_has_plan(db: Session, user_id: UUID, year: int, month: int) -> bool:
    """True when this month already holds a real, non-derived budget."""
    return bool(_budget_rows(_month_rows(db, user_id, year, month)))


def _weekday_count(year: int, month: int) -> int:
    days_in_month = calendar_module.monthrange(year, month)[1]
    return sum(
        1 for day in range(1, days_in_month + 1) if date(year, month, day).weekday() < 5
    )


def _base_month_allocations(
    db: Session, user_id: UUID, year: int, month: int
) -> Tuple[Dict[str, Decimal], Dict[str, int]]:
    """Per-category monthly totals and frequency hints from a persisted month.

    Returns ``({category: monthly_total}, {category: frequency_hint})``. The
    hints are fed back to ``distribute_budget_over_days`` so the rolled-forward
    month keeps the SHAPE of the plan the user has, not just its totals: a
    category clustered onto three days stays on three days instead of reverting
    to the engine's default of four.

    One exception, and it is the reason this is not simply a day count. A
    "spread" category with no frequency covers EVERY weekday; August had 21 and
    September has 22. Carrying "21" forward as a frequency would make the
    distributor take the first 21 weekdays and leave the last one with no
    grocery budget at all. So a spread category that used every weekday of its
    own month is recorded as unconstrained (no hint) and re-spreads over
    however many weekdays the target month has, while one that used fewer — a
    real ``coffee_per_week`` pattern — keeps its count.
    """
    totals: Dict[str, Decimal] = {}
    day_counts: Dict[str, int] = {}
    for row in _budget_rows(_month_rows(db, user_id, year, month)):
        category = (row.category or "").strip()
        if not category:
            continue
        totals[category] = totals.get(category, ZERO) + _base_planned_amount(row)
        day_counts[category] = day_counts.get(category, 0) + 1

    # A category whose rebalance history nets it to zero or below carries no
    # budget forward; it would only add a noise row.
    positive = {c: t for c, t in totals.items() if t > ZERO}

    template_weekdays = _weekday_count(year, month)
    frequencies: Dict[str, int] = {}
    for category in positive:
        count = day_counts[category]
        behavior = CATEGORY_BEHAVIOR.get(category, "spread")
        if behavior == "spread" and count >= template_weekdays:
            continue  # unconstrained — let the target month set its own width
        frequencies[category] = count
    return positive, frequencies


def _candidate_budget_days(db: Session, user_id: UUID, *, before=None, ascending=True):
    """Days that could carry a real budget, cheaply narrowed in SQL.

    ``planned_amount != 0`` and ``goal_id IS NULL`` are expressible in SQL and
    remove almost everything; the transaction-ghost test lives in ``plan_json``
    and is applied in Python by the caller so this stays dialect-neutral (some
    suites run on SQLite, which has no JSONB operators).
    """
    query = db.query(DailyPlan.date, DailyPlan.plan_json).filter(
        DailyPlan.user_id == user_id,
        DailyPlan.goal_id.is_(None),
        DailyPlan.planned_amount.isnot(None),
        DailyPlan.planned_amount != 0,
    )
    if before is not None:
        query = query.filter(DailyPlan.date < before)
    order = DailyPlan.date.asc() if ascending else DailyPlan.date.desc()
    return query.order_by(order)


def _first_real_budget_month(rows) -> Optional[Tuple[int, int]]:
    """First (date, plan_json) pair in the given order that is a real plan row."""
    for value, plan_json in rows:
        metadata = plan_json if isinstance(plan_json, dict) else {}
        if metadata.get(TRANSACTION_GENERATED_PLAN_KEY) is True:
            # A ghost row can carry a NON-ZERO amount: the rebalancer credits
            # the overspent bucket, and on a real account that produced a
            # transaction-generated "food" row holding $42.50. Filtering on
            # planned_amount alone would read it as a budget.
            continue
        day = value.date() if hasattr(value, "date") else value
        return day.year, day.month
    return None


def _earliest_plan_month(db: Session, user_id: UUID) -> Optional[Tuple[int, int]]:
    """First month this user has any budget in, or None if they have none."""
    return _first_real_budget_month(
        _candidate_budget_days(db, user_id, ascending=True).limit(
            TEMPLATE_SCAN_ROW_LIMIT
        )
    )


def _find_template_month(
    db: Session, user_id: UUID, year: int, month: int
) -> Optional[Tuple[int, int]]:
    """Most recent month before the target that carries a real budget.

    Taking the latest qualifying row rather than stepping back a month at a time
    is what makes a skipped-month return work in one round trip: a user last
    seen in June asking for September rolls June forward, and the two empty
    months in between are simply not there. It crosses the year boundary for
    free, so January's template is the previous December.

    Bounded by MAX_TEMPLATE_LOOKBACK_MONTHS: a user returning after two years
    is better served by a plan rebuilt from their current profile than by an
    allocation that predates every income change they have made since.
    """
    target_start, _ = month_bounds(year, month)
    lookback_index = _month_index(year, month) - MAX_TEMPLATE_LOOKBACK_MONTHS
    lookback_start, _ = month_bounds(lookback_index // 12, lookback_index % 12 + 1)

    rows = (
        _candidate_budget_days(db, user_id, before=target_start, ascending=False)
        .filter(DailyPlan.date >= lookback_start)
        .limit(TEMPLATE_SCAN_ROW_LIMIT)
        .all()
    )
    template = _first_real_budget_month(rows)
    if template is None and len(rows) == TEMPLATE_SCAN_ROW_LIMIT:
        logger.warning(
            "monthly_plan: template scan for user=%s %s-%02d hit the %d-row "
            "limit without finding a real budget month; falling back to the "
            "user profile",
            user_id,
            year,
            month,
            TEMPLATE_SCAN_ROW_LIMIT,
        )
    return template


def latest_plan_month_before(
    db: Session, user_id: UUID, year: int, month: int
) -> Optional[Tuple[int, int]]:
    """The most recent month before ``(year, month)`` with a real budget — the
    month the rollover would carry forward (``_find_template_month``)."""
    return _find_template_month(db, user_id, year, month)


# ---------------------------------------------------------------------------
# Reconstructing allocations for a user with no prior month
# ---------------------------------------------------------------------------


SAVINGS_GOAL_CATEGORY = "savings goal based"


@dataclass(frozen=True)
class ProfileAllocation:
    """One month's allocation from stated facts, through the canonical engine.

    ``allocations`` is what a month lays out: the fixed obligations, the
    engine's discretionary breakdown and the savings bucket. ``unallocated``
    is discretionary money the engine left free (it only ever scales DOWN), so
    the laid-out total can be below income — that is the engine's own rule,
    not a gap to fill.
    """

    allocations: Dict[str, Decimal]
    fixed: Dict[str, Decimal]
    discretionary: Dict[str, Decimal]
    savings: Decimal
    discretionary_total: Decimal
    unallocated: Decimal
    region: Optional[str]
    # Budget lines the user set themselves (F-11), exactly as set.
    manual: Dict[str, Decimal] = field(default_factory=dict)
    # 2.11 (economic personalization), only when the caller passed evidence:
    # the class the shares came from ("not_classified": generic shares) and
    # what each MITA line asked for before any scaling down to fit.
    tier: Optional[str] = None
    requested: Dict[str, Decimal] = field(default_factory=dict)


# ``allocations_from_profile(income_tier=...)`` left out: the class comes from
# the region's profile, as for the app's onboarding.
FROM_PROFILE = object()


def allocations_from_profile(
    *,
    monthly_income: Decimal,
    savings_goal: Decimal,
    region: Optional[str],
    fixed_expenses: Optional[Dict[str, Decimal]] = None,
    manual_allocations: Optional[Dict[str, Decimal]] = None,
    replaced_buckets: Iterable[str] = (),
    income_tier: object = FROM_PROFILE,
    line_amounts: Optional[Dict[str, Decimal]] = None,
    line_ranks: Optional[Dict[str, int]] = None,
    reserved_for_goals: Decimal = ZERO,
) -> ProfileAllocation:
    """The smallest answers dict ``generate_budget_from_answers`` accepts — the
    function onboarding calls — and its result as a month's allocation.

    Raises ValueError when fixed expenses exceed income (the engine's rule).
    Used by the rollover fallback (no fixed expenses, as before) and by the
    ChatGPT app's reviewed budget (fixed = the user's recurring obligations;
    ``manual_allocations`` = budget lines the user set, kept exactly, with
    ``replaced_buckets`` = MITA's own lines they take the place of — F-11).
    When fixed payments, the savings target and the user's lines exceed the
    income, raises ``PlanDoesNotFit``: the savings target is never lowered.
    ``reserved_for_goals`` (``goal_reservations``) is money of the month too,
    on rows of its own: nothing here is planned with it.
    """
    from app.services.core.engine.budget_logic import generate_budget_from_answers

    fixed = {
        str(category): Decimal(str(amount))
        for category, amount in (fixed_expenses or {}).items()
        if Decimal(str(amount)) > ZERO
    }
    answers = {
        "region": region,
        "income": {
            "monthly_income": float(monthly_income),
            "additional_income": 0,
        },
        "fixed_expenses": {
            category: float(amount) for category, amount in fixed.items()
        },
        "spending_habits": {},
        "goals": {
            "savings_goal_amount_per_month": float(savings_goal + reserved_for_goals)
        },
    }
    manual = {
        str(line): Decimal(str(amount))
        for line, amount in (manual_allocations or {}).items()
        if Decimal(str(amount)) > ZERO
    }
    if manual:
        answers["manual_allocations"] = {
            line: format(amount, "f") for line, amount in manual.items()
        }
    replaced = sorted(set(replaced_buckets))
    if replaced:
        answers["replaced_buckets"] = replaced
    evidence = None
    if income_tier is not FROM_PROFILE or line_amounts:
        # 2.11: the class decided from official statistics (a tier value, or
        # None for generic shares), MITA's lines' evidence and how strong it
        # is (1 strongest: when the money left is too little, the weakest
        # gives way first). A keyword of its own: never part of ``answers``,
        # which the app's routes take from a client.
        evidence = {
            "line_amounts": {
                line: format(Decimal(str(amount)), "f")
                for line, amount in sorted((line_amounts or {}).items())
            },
            "line_ranks": dict(sorted((line_ranks or {}).items())),
        }
        if income_tier is not FROM_PROFILE:
            evidence["income_tier"] = income_tier

    budget = generate_budget_from_answers(answers, evidence=evidence)
    breakdown = budget.get("discretionary_breakdown") or {}
    discretionary = {
        str(category): Decimal(str(amount))
        for category, amount in breakdown.items()
        if Decimal(str(amount)) > ZERO
    }
    goal_amount = Decimal(str(budget.get("savings_goal") or 0)) - reserved_for_goals
    discretionary_total = Decimal(str(budget.get("discretionary_total") or 0))

    allocations: Dict[str, Decimal] = dict(fixed)
    for line, amount in manual.items():
        allocations[line] = allocations.get(line, ZERO) + amount
    for category, amount in discretionary.items():
        allocations[category] = allocations.get(category, ZERO) + amount
    if goal_amount > ZERO:
        # Same bucket name the planner and the priority registry use, so it is
        # SACRED to the redistributor from the moment it is written.
        allocations[SAVINGS_GOAL_CATEGORY] = (
            allocations.get(SAVINGS_GOAL_CATEGORY, ZERO) + goal_amount
        )
    return ProfileAllocation(
        allocations=allocations,
        fixed=fixed,
        discretionary=discretionary,
        savings=goal_amount,
        discretionary_total=discretionary_total,
        unallocated=max(ZERO, discretionary_total - sum(discretionary.values(), ZERO)),
        region=region,
        manual=manual,
        tier=(budget.get("income_tier") if income_tier is not FROM_PROFILE else None),
        requested={
            str(line): Decimal(amount)
            for line, amount in (budget.get("discretionary_requested") or {}).items()
        },
    )


def _profile_allocations(user: User) -> Dict[str, Decimal]:
    """Monthly per-category totals from the user's persisted profile.

    Onboarding does not keep the answers payload — only ``monthly_income``,
    ``region``/``country``, ``savings_goal`` and ``timezone`` survive on the
    users row. This rebuilds the smallest answers dict that the CANONICAL
    ``generate_budget_from_answers`` accepts and takes its
    ``discretionary_breakdown``, so a user who somehow has income but no month
    at all still gets the same tier-and-region weighted split onboarding would
    have produced, rather than a second, divergent allocation invented here.
    """
    income = Decimal(str(user.monthly_income or 0))
    if income <= ZERO:
        return {}

    # The user's goal as stated, never lowered (independent review
    # 2026-12-21: a goal at or above the income was set to zero here and the
    # whole income planned as spending). A goal equal to the income fits —
    # the month is all savings, as the user said; one above it raises
    # ``PlanDoesNotFit`` and the month is not generated (``ensure_month_plan``).
    savings_goal = Decimal(str(user.savings_goal or 0))

    return allocations_from_profile(
        monthly_income=income,
        savings_goal=savings_goal,
        region=user.region or user.country or "US",
    ).allocations


# ---------------------------------------------------------------------------
# Laying allocations out over a month
# ---------------------------------------------------------------------------


def bills_on_due_dates(
    allocations: Dict[str, Decimal], bills: Sequence[DatedBill]
) -> Dict[date, Dict[str, Decimal]]:
    """Each saved bill's money, in full, on its due date: ``{day: {category:
    amount}}``. Bills of one category are placed in date order and never
    beyond that category's allocation (a plan holds no money a bill line was
    not given); a bill whose category has no allocation is not placed."""
    left = {category: amount for category, amount in allocations.items()}
    placed: Dict[date, Dict[str, Decimal]] = {}
    for day, category, amount in sorted(bills, key=lambda b: (b[0], b[1], -b[2])):
        room = left.get(category, ZERO)
        share = min(Decimal(str(amount)), room)
        if share <= ZERO:
            continue
        left[category] = room - share
        on_day = placed.setdefault(day, {})
        on_day[category] = on_day.get(category, ZERO) + share
    return placed


def _build_month_calendar(
    year: int,
    month: int,
    allocations: Dict[str, Decimal],
    frequencies: Optional[Dict[str, int]] = None,
    bills: Sequence[DatedBill] = (),
) -> Dict[str, Dict[str, Decimal]]:
    """``{"YYYY-MM-DD": {category: Decimal}}`` for one month.

    The user's saved bills are placed in full on their due dates
    (``bills_on_due_dates``; owner decision 2026-11-02, F-8). Every other
    placement decision — and the rest of a bill's category, if its line holds
    more than the bills — is ``distribute_budget_over_days``'s: which days a
    "fixed" category lands on, which weekdays a "spread" one covers, and which
    deterministic pseudo-random days a "clustered" one clusters into. Amounts
    stay Decimal end to end; the distributor splits each total into integer
    cents that re-sum to it exactly.
    """
    frequencies = frequencies or {}
    days_in_month = calendar_module.monthrange(year, month)[1]
    days = [
        CalendarDay(date(year, month, day_number))
        for day_number in range(1, days_in_month + 1)
    ]
    dated = bills_on_due_dates(
        allocations,
        [
            (day, category, amount)
            for day, category, amount in bills
            if (day.year, day.month) == (year, month)
        ],
    )
    on_dates: Dict[str, Decimal] = {}
    for by_category in dated.values():
        for category, amount in by_category.items():
            on_dates[category] = on_dates.get(category, ZERO) + amount

    for category, total in allocations.items():
        rest = total - on_dates.get(category, ZERO)
        if rest <= ZERO:
            continue
        distribute_budget_over_days(days, category, rest, frequencies.get(category))
    for day in days:
        for category, amount in dated.get(day.date, {}).items():
            day.planned_budget[category] = (
                Decimal(str(day.planned_budget.get(category, ZERO))) + amount
            )

    calendar_map: Dict[str, Dict[str, Decimal]] = {}
    for day in days:
        allocated = {
            category: amount
            for category, amount in day.planned_budget.items()
            if Decimal(str(amount)) != 0
        }
        if allocated:
            calendar_map[day.date.isoformat()] = allocated
    return calendar_map


def month_calendar(
    year: int,
    month: int,
    allocations: Dict[str, Decimal],
    bills: Sequence[DatedBill] = (),
) -> Dict[str, Dict[str, Decimal]]:
    """Public layout of a month's allocations by the canonical distributor,
    with ``bills`` — ``(due date, category, amount)`` of the user's saved
    payments in the month — placed in full on their due dates.

    Refuses (ValueError) a layout that does not re-sum to the allocations to
    the cent — the same conservation guarantee ``_materialize_month`` applies.
    """
    _validate_month(year, month)
    calendar_map = _build_month_calendar(year, month, allocations, {}, bills)
    intended = sum((a for a in allocations.values() if a > ZERO), ZERO)
    laid_out = sum(
        (
            Decimal(str(amount))
            for day in calendar_map.values()
            for amount in day.values()
        ),
        ZERO,
    )
    if laid_out != intended:
        raise ValueError(
            f"month plan does not conserve money: allocated {laid_out} from {intended}"
        )
    return calendar_map


def behavioral_month_calendar(
    year: int,
    month: int,
    allocations: Dict[str, Decimal],
    bills: Sequence[DatedBill] = (),
    patterns: Optional[Dict[str, SpendingPattern]] = None,
) -> Tuple[Dict[str, Dict[str, Decimal]], Dict[str, str]]:
    """A month laid out by how its money is spent (owner decision
    2026-11-03, docs/chatgpt-app/behavioral-budget.md). Returns
    ``({"YYYY-MM-DD": {line: amount}}, {line: line kind})``.

    * a saved payment's own line (``"bill:<id>"``): in full on its due dates
      (``bills_on_due_dates``);
    * money set aside (savings): as the canonical distributor lays it;
    * every other line by its stated pattern (``patterns``): its monthly
      amount split exactly over its real purchase dates, or — flexible, the
      default without a pattern — evenly over every day of the month as
      guidance, never as invented purchases (``spending_schedule``).

    Refuses (ValueError) a layout that does not re-sum to the allocations to
    the cent.
    """
    _validate_month(year, month)
    patterns = patterns or {}
    in_month = [
        (day, line, amount)
        for day, line, amount in bills
        if (day.year, day.month) == (year, month)
    ]
    placed = bills_on_due_dates(allocations, in_month)
    calendar_map: Dict[str, Dict[str, Decimal]] = {}
    kinds: Dict[str, str] = {}

    def add(day: date, line: str, amount: Decimal) -> None:
        if amount == ZERO:
            return
        on_day = calendar_map.setdefault(day.isoformat(), {})
        on_day[line] = Decimal(str(on_day.get(line, ZERO))) + amount

    days_in_month = calendar_module.monthrange(year, month)[1]
    legacy_days = [
        CalendarDay(date(year, month, number)) for number in range(1, days_in_month + 1)
    ]
    for line, total in sorted(allocations.items()):
        total = Decimal(str(total))
        if total <= ZERO:
            continue
        if is_bill_key(line):
            kinds[line] = LINE_OBLIGATION
            dates = sorted(day for day, by_line in placed.items() if line in by_line)
            for day in dates:
                add(day, line, placed[day][line])
            rest = total - sum((placed[day][line] for day in dates), ZERO)
            if rest > ZERO:
                add(dates[-1] if dates else date(year, month, 1), line, rest)
        elif is_set_aside(line):
            kinds[line] = LINE_SET_ASIDE
            distribute_budget_over_days(legacy_days, line, total, None)
        else:
            layout = lay_out_line(total, patterns.get(line), year, month)
            kinds[line] = layout.kind
            for day, amount in layout.by_date.items():
                add(day, line, amount)
    for day in legacy_days:
        for line, amount in day.planned_budget.items():
            add(day.date, line, Decimal(str(amount)))

    intended = sum((a for a in allocations.values() if a > ZERO), ZERO)
    laid_out = sum(
        (Decimal(str(a)) for day in calendar_map.values() for a in day.values()), ZERO
    )
    if laid_out != intended:
        raise ValueError(
            f"month plan does not conserve money: allocated {laid_out} from {intended}"
        )
    return dict(sorted(calendar_map.items())), kinds


def stamp_line_kinds(
    db: Session, user_id: UUID, year: int, month: int, kinds: Dict[str, str]
) -> None:
    """Write each line's kind into the month's plan rows. Does not commit."""
    if not kinds:
        return
    for row in _month_rows(db, user_id, year, month):
        kind = kinds.get(row.category or "")
        if kind is None or row.goal_id is not None:
            continue
        metadata = dict(row.plan_json) if isinstance(row.plan_json, dict) else {}
        if metadata.get(LINE_KIND_KEY) != kind:
            metadata[LINE_KIND_KEY] = kind
            row.plan_json = metadata
    db.flush()


def stamp_line_metadata(
    db: Session,
    user_id: UUID,
    year: int,
    month: int,
    stamps: Mapping[str, Mapping[str, object]],
) -> None:
    """Write ``{line: {key: value}}`` into the month's plan rows' metadata
    (``plan_json``). Does not commit."""
    if not any(stamps.values()):
        return
    for row in _month_rows(db, user_id, year, month):
        values = stamps.get(row.category or "")
        if not values or row.goal_id is not None:
            continue
        metadata = dict(row.plan_json) if isinstance(row.plan_json, dict) else {}
        metadata.update(values)
        row.plan_json = metadata
    db.flush()


def _stamp_lowered(
    db: Session, user_id: UUID, year: int, month: int, lowered: Mapping[str, Lowered]
) -> None:
    """Keep what MITA lowered in this month on the month's first plan row: a
    line lowered to 0 has no row of its own. Saving the month replaces its
    rows, and the stamp goes with them. Does not commit."""
    if not lowered:
        return
    first = _budget_rows(_month_rows(db, user_id, year, month))[0]
    metadata = dict(first.plan_json) if isinstance(first.plan_json, dict) else {}
    metadata[LOWERED_KEY] = lowered_json(lowered)
    first.plan_json = metadata
    db.flush()


def month_base_plan(
    db: Session, user_id: UUID, year: int, month: int
) -> Dict[Tuple[date, str], Decimal]:
    """The month's persisted BASE plan: real budget rows only, with any
    in-month rebalance backed out. ``{(local day, category): amount}``."""
    plan: Dict[Tuple[date, str], Decimal] = {}
    for row in _budget_rows(_month_rows(db, user_id, year, month)):
        day = row.date.date() if hasattr(row.date, "date") else row.date
        key = (day, row.category or "")
        plan[key] = plan.get(key, ZERO) + _base_planned_amount(row)
    return plan


def base_totals_by_category(rows) -> Dict[str, Decimal]:
    """Per category, a month's BASE plan from rows a caller already holds:
    real budget rows only, in-month rebalancing backed out (``month_base_plan``
    summed by category). What the forecast's reserve for bills is measured
    against — a rebalancing credit to a bill's line is not a second bill."""
    totals: Dict[str, Decimal] = {}
    for row in _budget_rows(rows):
        category = row.category or ""
        totals[category] = totals.get(category, ZERO) + _base_planned_amount(row)
    return totals


def replace_month_plan(
    db: Session,
    user_id: UUID,
    year: int,
    month: int,
    calendar_map: Dict[str, Dict[str, Decimal]],
    line_kinds: Optional[Dict[str, str]] = None,
    saved_on: Optional[date] = None,
    line_metadata: Optional[Mapping[str, Mapping[str, object]]] = None,
) -> None:
    """Make ``calendar_map`` the month's base plan. Does not commit.

    ``saved_on`` (the user's local date) is stamped on the rows as the day
    the month's plan was first saved, unless an earlier save of the same
    month already stamped an earlier day (``PLAN_SAVED_ON_KEY``).
    ``line_metadata``: what the plan knows of a line beyond its kind
    (``SCHEDULE_SINCE_KEY``, ``ONLY_THIS_MONTH_KEY``), stamped on its rows.

    For a plan the USER chose (the ChatGPT app's reviewed budget), never for a
    read path: reads only ever call ``ensure_month_plan`` and never overwrite
    an existing month. Under the per-user ledger lock it deletes the month's
    rows except goal reservations (``GoalBudgetSyncService`` owns those) —
    budget rows and transaction-generated ones alike, because an upsert onto a
    transaction-generated row would keep its marker and hide a real
    allocation — writes the new rows with ``save_calendar_for_user`` and
    re-derives spend and redistribution with ``rebuild_month_plan``. The caller
    commits, or rolls back to keep the old month intact.
    """
    _validate_month(year, month)
    lock_user_ledger(db, user_id)
    existing = [r for r in _month_rows(db, user_id, year, month) if r.goal_id is None]
    first_saved = plan_saved_on(existing)
    for row in existing:
        db.delete(row)
    db.flush()  # deletes must land before inserts on the same (day, category)
    save_calendar_for_user(db, user_id, calendar_map, commit=False)
    stamp_line_kinds(db, user_id, year, month, line_kinds or {})
    stamp_line_metadata(db, user_id, year, month, line_metadata or {})
    started = (
        min(d for d in (first_saved, saved_on) if d is not None)
        if (first_saved or saved_on)
        else None
    )
    if started is not None:
        for row in _month_rows(db, user_id, year, month):
            if row.goal_id is not None:
                continue
            metadata = dict(row.plan_json) if isinstance(row.plan_json, dict) else {}
            metadata[PLAN_SAVED_ON_KEY] = started.isoformat()
            row.plan_json = metadata
        db.flush()
    rebuild_month_plan(
        db,
        user_id,
        date(year, month, 1),
        tz=user_timezone_of(db, user_id),
        commit=False,
    )


def _summarize(rows) -> Tuple[int, Decimal, Dict[str, Decimal]]:
    budget_rows = _budget_rows(rows)
    categories: Dict[str, Decimal] = {}
    total = ZERO
    for row in budget_rows:
        amount = Decimal(str(row.planned_amount or 0))
        categories[row.category or ""] = (
            categories.get(row.category or "", ZERO) + amount
        )
        total += amount
    return len(budget_rows), total, categories


def _result_for_rows(
    rows, year: int, month: int, *, created: bool, source: str, reason: str, **extra
) -> MonthPlanResult:
    """Describe a month from the rows that are actually persisted for it."""
    row_count, planned_total, categories = _summarize(rows)
    return MonthPlanResult(
        year=year,
        month=month,
        exists=bool(_budget_rows(rows)),
        created=created,
        source=source,
        row_count=row_count,
        planned_total=planned_total,
        categories=categories,
        reason=reason,
        **extra,
    )


def _not_generated(year: int, month: int, reason: str) -> MonthPlanResult:
    """A month deliberately left alone. Callers fall back to their own empty
    response — the same one they returned before this service existed."""
    return MonthPlanResult(
        year=year,
        month=month,
        exists=False,
        created=False,
        source="unavailable",
        reason=reason,
    )


# ---------------------------------------------------------------------------
# The canonical entry point
# ---------------------------------------------------------------------------


def ensure_month_plan(
    db: Session,
    user_id: UUID,
    year: int,
    month: int,
    *,
    commit: bool = True,
) -> MonthPlanResult:
    """Guarantee a persisted, complete plan for ``(year, month)``; return it.

    Idempotent and safe under concurrent callers. Serialization uses
    ``lock_user_ledger`` — the SAME per-user ``pg_advisory_xact_lock`` every
    ledger mutation takes — so materializing a month cannot interleave with a
    transaction write racing it; two locks would deadlock, one cannot.

    The fast path takes no lock: a month that already has a budget is returned
    from a plain read, which is what almost every request hits. Only the first
    request of a new month pays for the lock, and the check is repeated once the
    lock is held so the loser of a race writes nothing.

    Never generates:

    * a month that already has a budget — an existing September is returned
      untouched, never regenerated, so a read can never rewrite history;
    * a month earlier than the user's first budgeted month — the app must not
      invent a budget for a period the user was not using it;
    * anything at all for a user with no income on file and no prior month —
      there is no honest number to write, and zero rows would be a lie that
      looks like a budget.
    """
    _validate_month(year, month)

    # Fast path — no lock, no write, no transaction escalation.
    rows = _month_rows(db, user_id, year, month)
    if _budget_rows(rows):
        return _result_for_rows(
            rows,
            year,
            month,
            created=False,
            source="existing",
            reason="month already materialized",
        )

    try:
        return _materialize_month(db, user_id, year, month, commit=commit)
    except IntegrityError:
        # uq_daily_plan_user_date_category fired: another writer materialized
        # the same month between our check and our insert. Their rows are as
        # good as ours would have been — adopt them rather than surfacing a
        # 500 for what is a completely ordinary race.
        db.rollback()
        logger.info(
            "monthly_plan: lost insert race for user=%s %s-%02d; "
            "adopting the committed month",
            user_id,
            year,
            month,
        )
        return _result_for_rows(
            _month_rows(db, user_id, year, month),
            year,
            month,
            created=False,
            source="existing",
            reason="materialized concurrently by another request",
        )


def _fitted(
    allocations: Mapping[str, Decimal], marks: Dict[str, AmountMark], room: Decimal
) -> Dict[str, Decimal]:
    """A month laid out by how its money is spent, fitted into ``room`` by
    lowering what MITA suggested (``income_fit.lower_suggestions``): last what
    MITA counted from the user's price and days, never a line somebody changed
    since MITA counted it. ``marks`` keep what MITA put on each line."""
    changed = {
        line: amount
        for line, amount in allocations.items()
        if line in marks
        and marks[line].meaning == IS_PURCHASES
        and marks[line].counted != amount
    }
    fitted = lower_suggestions(
        {line: a for line, a in allocations.items() if line not in changed},
        room - sum(changed.values(), ZERO),
        counted={line for line, x in marks.items() if x.meaning == IS_PURCHASES},
    )
    for line, amount in fitted.items():
        if amount != allocations[line] and line in marks:
            marks[line] = counted_mark(amount)
    return {**fitted, **changed}


def _materialize_month(
    db: Session,
    user_id: UUID,
    year: int,
    month: int,
    *,
    commit: bool,
) -> MonthPlanResult:
    lock_user_ledger(db, user_id)

    # Re-check under the lock. Everything before this point was advisory.
    rows = _month_rows(db, user_id, year, month)
    if _budget_rows(rows):
        return _result_for_rows(
            rows,
            year,
            month,
            created=False,
            source="existing",
            reason="materialized concurrently by another request",
        )

    # Re-queried in THIS session on purpose: get_current_user does not preload
    # region/country, so reading them off the dependency-injected instance can
    # raise DetachedInstanceError once its session is gone.
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        return _not_generated(year, month, "user not found")

    allocations: Dict[str, Decimal] = {}
    frequencies: Dict[str, int] = {}
    template_month: Optional[Tuple[int, int]] = None
    source = "unavailable"

    earliest = _earliest_plan_month(db, user_id)
    target_index = _month_index(year, month)

    if earliest is not None and target_index < _month_index(*earliest):
        # Before the user had any budget at all. Leaving history empty is the
        # honest answer; back-filling it would fabricate a plan the user never
        # had and silently rewrite what the calendar shows for that month.
        return _not_generated(
            year,
            month,
            f"{year}-{month:02d} precedes the user's first budgeted month "
            f"{earliest[0]}-{earliest[1]:02d}; history is not back-filled",
        )

    template_kinds: Dict[str, str] = {}
    template_marks: Dict[str, AmountMark] = {}
    if earliest is not None:
        template_month = _find_template_month(db, user_id, year, month)
        if template_month is not None:
            allocations, frequencies = _base_month_allocations(
                db, user_id, *template_month
            )
            template_rows = _month_rows(db, user_id, *template_month)
            template_kinds = line_kinds_of(template_rows)
            template_marks = amount_marks_of(
                r for r in template_rows if r.goal_id is None
            )
            # what MITA lowered there for want of income is asked for again
            for line, was in still_lowered(
                allocations, lowered_of(template_rows)
            ).items():
                allocations[line] = was.before
                if line in template_marks:
                    template_marks[line] = counted_mark(was.before)
                frequencies.pop(line, None)
                if was.days is not None:
                    frequencies[line] = was.days
            # what the user said is for that month only is not carried on
            # (owner brief 2026-12-22, §3B)
            for line in only_this_month_of(template_rows):
                allocations.pop(line, None)
                frequencies.pop(line, None)
            source = "rollover"

    if not allocations:
        # No prior month to roll forward (a fresh account, or one whose only
        # months were emptied). Fall back to the profile — but never backwards:
        # a user with no history at all gets the current month onward, not a
        # reconstructed past.
        if earliest is None:
            today_local = local_day_of(datetime.now(timezone.utc), user.timezone)
            if target_index < _month_index(today_local.year, today_local.month):
                return _not_generated(
                    year,
                    month,
                    "user has no persisted plan; past months are not "
                    "generated retroactively",
                )
        try:
            allocations = _profile_allocations(user)
        except PlanDoesNotFit as error:
            return _not_generated(
                year,
                month,
                "the savings goal on file is more than the monthly income (by "
                f"{format(error.conflict.excess, 'f')}): MITA never lowers it, so "
                "no plan is generated until the user changes one of them",
            )
        frequencies = {}
        # A template month whose categories all net to zero (fully unwound by
        # redistribution) is not a template. Drop it so the result does not
        # report "rolled forward from" a month it did not use.
        template_month = None
        source = "profile" if allocations else "unavailable"

    if not allocations:
        return _not_generated(
            year,
            month,
            "no prior month to roll forward and no monthly income on file; "
            "nothing to generate",
        )

    # The user's saved bills go on their due dates in the new month too, as
    # in a reviewed budget (owner decision 2026-11-02, F-8). A month whose
    # template keeps each saved payment on its own line ("bill:<id>",
    # obligation_lines) carries the payments due NOW — amounts and dates of
    # this month, a cancelled one gone, a new one added — never the
    # template's copy of them. So does one laid out by how its money is spent
    # in which no payment was due: its first one has a line of its own too. A
    # legacy template keeps them under their categories, as before.
    occurrences = dated_obligations(db, user_id, year, month)
    by_spending = bool(template_kinds) and source == "rollover"
    carried_bills = {c for c in allocations if is_bill_key(c)}
    if carried_bills or by_spending:
        allocations = {c: a for c, a in allocations.items() if not is_bill_key(c)}
        frequencies = {c: f for c, f in frequencies.items() if not is_bill_key(c)}
        for occurrence in occurrences:
            line = bill_key(occurrence.obligation_id)
            allocations[line] = allocations.get(line, ZERO) + occurrence.amount
        bills = [
            (occurrence.day, bill_key(occurrence.obligation_id), occurrence.amount)
            for occurrence in occurrences
        ]
    else:
        bills = [
            (occurrence.day, occurrence.category, occurrence.amount)
            for occurrence in occurrences
        ]
    line_kinds: Dict[str, str] = {}
    amount_marks: Dict[str, AmountMark] = {}
    # What the month's money may add up to: the income on file, less what the
    # user's goals already reserve in it. None: nobody gave an income.
    income = stated_income(db, user_id)
    room = income - goal_reservations(rows) if income is not None else None
    if by_spending:
        # A month laid out by how its money is spent rolls forward the same
        # way: the user's stated patterns (spending_patterns) on THIS month's
        # real dates — never the number of dates last month happened to have,
        # nor, for a price and days, last month's total (counted_purchases).
        # A line of the user's own keeps what they said for the MITA line it
        # takes the place of, by the reviewed budget's own rule.
        from app.services.expense_lines import month_line_map
        from app.services.spending_patterns import (
            line_patterns,
            not_applicable,
            period_answers,
            stored_statements,
        )

        patterns = line_patterns(
            stored_statements(db, user_id),
            month_line_map(
                db,
                user_id,
                allocations,
                date(*template_month, 1) if template_month else None,
            ).replaces,
            period_answers(db, user_id),
        ).patterns
        dropped = not_applicable(patterns)
        allocations = {c: a for c, a in allocations.items() if c not in dropped}
        counted, amount_marks = count_again(
            {
                line: amount
                for line, amount in allocations.items()
                if not is_bill_key(line) and not is_set_aside(line)
            },
            patterns,
            template_marks,
            template_month,
            (year, month),
            income_known=room is not None,
        )
        allocations.update(counted)
        asked = allocations
        if room is not None:
            allocations = _fitted(allocations, amount_marks, room)
        calendar_map, line_kinds = behavioral_month_calendar(
            year, month, allocations, bills, patterns
        )
    else:
        # a payment kept under its category: the category holds all of it
        due: Dict[str, Decimal] = {}
        for _day, category, amount in bills:
            due[category] = due.get(category, ZERO) + amount
        asked = dict(allocations)
        if room is not None:
            for category, amount in due.items():
                asked[category] = max(asked.get(category, ZERO), amount)
            allocations = lower_suggestions(asked, room, due=due)
        calendar_map = _build_month_calendar(
            year, month, allocations, frequencies, bills
        )
    days = {} if by_spending else frequencies
    lowered = {
        line: Lowered(amount, allocations[line], days.get(line))
        for line, amount in asked.items()
        if allocations[line] < amount
    }
    if not calendar_map:
        return _not_generated(
            year,
            month,
            (
                "the income on file leaves nothing for what MITA suggested, and "
                "the plan has nothing else"
                if lowered
                else "allocations produced no positive daily amounts"
            ),
        )

    intended_total = sum(allocations.values(), ZERO)
    laid_out_total = sum(
        (
            Decimal(str(amount))
            for day in calendar_map.values()
            for amount in day.values()
        ),
        ZERO,
    )
    if laid_out_total != intended_total:
        # The distributor allocates integer cents and must conserve exactly.
        # If it ever does not, writing the month would persist money that was
        # created or destroyed by rounding — refuse rather than commit it.
        raise ValueError(
            "month plan does not conserve money: "
            f"allocated {laid_out_total} from {intended_total} "
            f"for user {user_id} {year}-{month:02d}"
        )

    # One unit of work from here: the plan rows and the spend rebuild land
    # together or not at all. A reader must never see a month that has some of
    # its days — a half-written September renders as a short, weekday-misaligned
    # calendar with no error, which is worse than the empty one this fixes.
    # Rolling back here rather than leaving it to the caller keeps that
    # guarantee a property of this function.
    try:
        save_calendar_for_user(db, user_id, calendar_map, commit=False)
        stamp_line_kinds(db, user_id, year, month, line_kinds)
        stamp_line_metadata(
            db,
            user_id,
            year,
            month,
            {line: {AMOUNT_KEY: mark.json()} for line, mark in amount_marks.items()},
        )
        _stamp_lowered(db, user_id, year, month, lowered)

        if template_month:
            from app.services.expense_lines import freeze_rules, month_rules

            saved_rules = month_rules(db, user_id, date(*template_month, 1))
            freeze_rules(
                db,
                user_id,
                date(year, month, 1),
                set(allocations) & set(saved_rules),
                {k: v[0] for k, v in saved_rules.items()},
                {k: v[1] for k, v in saved_rules.items()},
            )
        # Accrue this month's OWN spend. rebuild_month_plan zeroes spent_amount
        # and re-derives it from non-deleted transactions inside this month
        # only, then replays any overspend through the redistributor and stamps
        # day statuses. Prior-month actuals cannot leak in: it never reads
        # outside the month, and nothing above copied spent_amount from the
        # template.
        rebuild_month_plan(
            db,
            user_id,
            date(year, month, 1),
            tz=user_timezone_of(db, user_id),
            commit=False,
        )

        if commit:
            db.commit()
        else:
            db.flush()
    except Exception:
        # IntegrityError is re-raised for ensure_month_plan to absorb as a lost
        # race; anything else propagates to the caller. Either way the partial
        # month is gone. Only roll back a transaction we own.
        if commit:
            db.rollback()
        raise

    result = _result_for_rows(
        _month_rows(db, user_id, year, month),
        year,
        month,
        created=True,
        source=source,
        template_month=template_month,
        reason=(
            f"rolled forward from {template_month[0]}-{template_month[1]:02d}"
            if template_month
            else "generated from user profile"
        ),
    )

    logger.info(
        "monthly_plan: materialized user=%s %s-%02d source=%s template=%s "
        "rows=%d planned_total=%s lowered=%d",
        user_id,
        year,
        month,
        source,
        f"{template_month[0]}-{template_month[1]:02d}" if template_month else "-",
        result.row_count,
        result.planned_total,
        len(lowered),
    )
    return result


# ---------------------------------------------------------------------------
# The boundary the read paths call
# ---------------------------------------------------------------------------
#
# Read paths call ONLY these. They never raise: a GET that renders a budget
# must not turn into a 500 because a plan could not be built. The generators
# below have real failure modes a read cannot control —
# generate_budget_from_answers raises ValueError("Fixed expenses exceed
# income."), build-time money conservation is asserted, and the DB can deadlock
# or time out — and on any of them the correct behavior is the one the endpoint
# already had before this service existed: return what is persisted, which may
# be nothing. The difference from the old silent-empty bug is that this is
# logged at ERROR with the user and month, instead of vanishing.


def ensure_month_plan_safe(
    db: Session,
    user_id: UUID,
    year: int,
    month: int,
) -> Optional[MonthPlanResult]:
    """``ensure_month_plan`` that degrades instead of raising. Returns None on
    failure, having rolled the session back to a usable state."""
    try:
        return ensure_month_plan(db, user_id, year, month)
    except Exception:  # noqa: BLE001 - a read path must never 500 over this
        logger.exception(
            "monthly_plan: could not materialize %s-%02d for user %s; "
            "serving whatever is persisted",
            year,
            month,
            user_id,
        )
        try:
            db.rollback()
        except Exception:  # noqa: BLE001 - already failing; keep the original
            logger.warning("monthly_plan: rollback after failure also failed")
        return None


def ensure_months_span_safe(
    db: Session,
    user_id: UUID,
    months,
) -> None:
    """Materialize several months. Used by readers whose window crosses a month
    boundary — the dashboard's 7-day strip reaches into the previous month for
    the first six days of every month, and ensuring only the current one would
    leave that strip on its ``monthly_income / 30`` placeholder."""
    for year, month in dict.fromkeys(months):
        ensure_month_plan_safe(db, user_id, year, month)


async def ensure_month_plan_async(
    db,
    user_id: UUID,
    year: int,
    month: int,
) -> Optional[MonthPlanResult]:
    """``ensure_month_plan_safe`` for the async routers.

    ``AsyncSession.run_sync`` hands over the greenlet-bridged sync ``Session``
    that the ledger code (``lock_user_ledger``, ``rebuild_month_plan``) is
    written against — the same bridge ``POST /transactions`` already commits
    through. The commit is deliberate and must stay: ``get_async_db`` does not
    commit on exit, so without it every generated row would be discarded when
    the request ended.
    """
    return await db.run_sync(
        lambda sync_session: ensure_month_plan_safe(sync_session, user_id, year, month)
    )


async def ensure_months_span_async(db, user_id: UUID, months) -> None:
    """``ensure_months_span_safe`` for the async routers (one bridge hop)."""
    await db.run_sync(
        lambda sync_session: ensure_months_span_safe(sync_session, user_id, months)
    )


def months_covering(days) -> list:
    """``(year, month)`` pairs covering an iterable of dates, in order."""
    return list(dict.fromkeys((day.year, day.month) for day in days))

"""One month of the user's money, day by day: MITA's financial calendar.

Read-only. Every figure is a sum of stored rows — ``daily_plan`` allocations,
the ledger's non-deleted expenses keyed by local day, the user's saved
regular payments — or what MITA's forecast engine computes from the same rows
(``plan.forecast_from_rows``, the code behind ``get_budget_forecast``).
Nothing is projected per day: a future date shows its plan, never a forecast
of what will be spent on it. Definitions and limits:
docs/chatgpt-app/financial-calendar.md.

**A budget is not a schedule** (owner brief 2026-11-11,
docs/chatgpt-app/flexible-envelopes-calendar.md). What a date holds is one
of four different things, and this module never merges them:

* recorded spending — on the date it was recorded;
* a saved bill — on its due date (``bills``);
* a planned purchase — on the date the user's stated pattern gives
  (``purchases``); both make up what is SCHEDULED on a date
  (``planned_scheduled``, each line's ``DayLine.scheduled``);
* a flexible budget — a monthly limit with **no dates**. The plan rows keep
  its money evenly over the month only as bookkeeping (and move it to the
  dates it is spent on); that per-date share (``planned_flexible``) is
  never a plan, a purchase or a limit for a date. Its figures are the
  line's: planned, spent, remaining and the daily guidance
  (``CalendarLine.guidance``) — analysis, said to be guidance.

Since 2.11.0 the component draws that figure on today and every date ahead
as a second, labelled layer — the average left per day (``flexible_per_day``
for all categories, a flexible line's ``left_per_day`` under its filter): an
arithmetic average, said so, never a personalized recommendation — beside,
never inside, what the date has recorded or scheduled
(docs/chatgpt-app/calendar-guidance-layer.md). Nothing here changes for it:
the guide is never added to ``planned_scheduled``, ``scheduled_after_today``
or a date's lines.

The month's budget lines are the ones ``get_budget_status`` shows
(``categories.group_lines``), and each line belongs to exactly one group, so
the groups always add up to the plan (owner decision 2026-10-24):

* **set aside** — savings, goal reservations, investments
  (``category_priority.SET_ASIDE_CATEGORIES``). Never spendable; shown apart
  from every day's spending plan, as in ``get_budget_status.today``.
* **commitments** — the bills of the forecast's reserve (R3,
  ``budget_forecast_engine.commitment_expectations``): essential lines MITA
  can see paid (``is_bill_line``: rent, mortgage, utilities) plus the lines
  of the recordable categories of the user's saved regular payments that
  belong to the month (``counts_in_month``: the reviewed budget's own rule).
  Other SACRED names — the budget engine's medical-insurance allowance,
  school fees, debt repayment, online courses — are never recorded against,
  so they are everyday lines (still never a rebalancing donor).
* **everyday** — every other line, including spending with no budget line.

**Spending with no budget line** (2.13.2). A flat tire in a budget without a
Transport line: the ledger keeps it on a row of its own and MITA moves money
onto that row from other budgets to cover it. That money is no plan of the
user's, so the line is ``unplanned``, has no source, puts nothing on its date
as scheduled and is no budget the suggestions or periods could split. What
tells it apart is the reviewed plan (``plan.budgeted_lines``): a line of a
month laid out before 2.7.0 (``legacy``) has money there, this one never
does. Until 2.13.2 both were called ``legacy``, and MITA said of a budget
saved that morning that it "was laid out before MITA asked how you spend".

A day's ``over`` / ``within`` state compares EVERYDAY spending with that
date's everyday plan: rent planned on the 1st and paid on the 3rd is a
commitment paid, not €850 of overspending on the 3rd. A date with no everyday
plan is never "over" (the dashboard rule: no allocation, no verdict).

Saved bills (owner decision 2026-11-02, F-8; docs/chatgpt-app/bill-due-dates.md)
are planned in full on their due dates. Each bill date carries what is paid
on it — ONLY the expenses the user linked to that due date
(``obligation_payments``; docs/chatgpt-app/behavioral-budget.md): a purchase
in the bill's category never pays it — and its state relative to the user's
today: ``paid``, ``overdue`` (past and not paid in MITA), ``due_today``,
``upcoming`` (within ``REMINDER_DAYS``) or ``later``. "Paid" means the user
told MITA which expense paid it; MITA has no bank connection to confirm it.

The pure ``build_calendar`` takes plain inputs so the sign-in page's
fictional example runs through exactly this code (tests_mcp/test_auth_ui.py).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.category_priority import is_set_aside
from app.db.models import McpWindowDecision, ScheduledExpense
from app.mcp.categories import group_lines, line_key, line_source
from app.mcp.queries import budget_lines, ledger, obligations, personalization, plan
from app.mcp.queries.periods import UserContext, month_days
from app.services.core.engine.budget_forecast_engine import (
    RISK_PACE_RATIO,
    ForecastResult,
    is_bill_line,
    is_recordable,
)
from app.services.core.engine.income_fit import Lowered
from app.services.core.engine.spending_rhythm import (
    HELD_NO_CADENCE,
    NO_CADENCE,
    PROPOSED,
    STATED,
    Cadence,
    LineInput,
    MonthSuggestions,
    month_suggestions,
    rhythm_of,
)
from app.services.core.engine.spending_schedule import (
    dates_are_stated,
    describe,
    describe_once,
    purchase_dates,
)
from app.services.core.engine.spending_windows import (
    LineWindowInput,
    MonthWindows,
    WindowSpec,
    decisions_by_line,
    month_windows,
)
from app.services.monthly_obligations import due_dates_in_month, due_in_month
from app.services.obligation_lines import bill_key, is_bill_key, month_is_keyed
from app.services.spending_patterns import (
    LinePatterns,
    line_patterns,
    period_answers,
    stored_statements,
)

ZERO = Decimal("0.00")

GROUP_SET_ASIDE = "set_aside"
GROUP_COMMITMENT = "commitment"
GROUP_EVERYDAY = "everyday"
ALL_GROUPS = (GROUP_SET_ASIDE, GROUP_COMMITMENT, GROUP_EVERYDAY)

# ScheduledExpenseIn: recurrence in {"once", "weekly", "monthly"} or null.
MONTHLY = "monthly"
WEEKLY = "weekly"

# A bill is announced this many calendar days before its due date (owner
# decision 2026-11-02). A reminder window, never an allocation: the bill's
# money stays on its due date.
REMINDER_DAYS = 5

BILL_PAID = "paid"
BILL_OVERDUE = "overdue"
BILL_DUE_TODAY = "due_today"
BILL_UPCOMING = "upcoming"
BILL_LATER = "later"
REMINDER_STATES = (BILL_OVERDUE, BILL_DUE_TODAY, BILL_UPCOMING)


@dataclass(frozen=True)
class SavedPayment:
    """One pending regular or one-time payment the user saved in MITA."""

    category: str
    amount: Decimal
    merchant: Optional[str]
    anchor: date  # scheduled_date: the next date the user scheduled it for
    recurrence: Optional[str]
    obligation_id: Optional[UUID] = None  # scheduled_expenses.id
    # the monthly day the user asked for, apart from the clamped anchor
    # (scheduled_expenses.day_of_month, migration 0045); None = the anchor's
    day_of_month: Optional[int] = None
    # where it was made (scheduled_expenses.origin, 0045): a row made in the
    # mobile app is one occurrence and never counts before its anchor
    origin: Optional[str] = None
    # the user stopped paying it from this date (0047): no date on or after
    ends_on: Optional[date] = None


@dataclass(frozen=True)
class BillOccurrence:
    day: date
    category: str
    amount: Decimal
    merchant: Optional[str]
    recurrence: Optional[str]  # "monthly" | "weekly" | None (one-time)
    obligation_id: Optional[UUID] = None


@dataclass(frozen=True)
class DayLine:
    line: str
    planned: Decimal  # the stored plan row(s) of the line on the date
    spent: Decimal
    # What is scheduled on the date for the line: a bill due, a planned
    # purchase, a legacy line's layout, money set aside. Always 0 for a
    # flexible budget — a monthly limit has no dates, so the share of it
    # the plan rows keep on a date is never a plan for that date — and for
    # spending with no budget line, which nobody planned.
    scheduled: Decimal = ZERO


@dataclass(frozen=True)
class Purchase:
    """One planned purchase of a planned line: its date, the money the
    reviewed plan put on it and what was spent on the line that date."""

    line: str
    day: date
    planned: Decimal
    spent: Decimal
    proposed: bool = False  # a date MITA proposed, not one the user named


@dataclass(frozen=True)
class CalendarDay:
    day: date
    kind: str  # past | today | future
    planned: Decimal  # every line except set-aside ones
    planned_everyday: Decimal
    set_aside: Decimal
    spent: Decimal
    spent_everyday: Decimal
    lines: Tuple[DayLine, ...]
    # The share of the flexible budgets' monthly money the plan rows keep on
    # this date, and what MITA moved to it to cover spending with no budget
    # line: bookkeeping, never a plan, a purchase or a limit for the date.
    # The rest of ``planned`` is what is scheduled on it.
    planned_flexible: Decimal = ZERO
    purchases: Tuple[Purchase, ...] = ()
    # The everyday part of what is scheduled on this date (planned purchases,
    # a legacy line's layout): ``planned_everyday`` without any flexible
    # budget's share.
    scheduled_everyday: Decimal = ZERO
    # today: what the whole month has left to spend, never below 0
    most: Optional[Decimal] = None

    @property
    def planned_scheduled(self) -> Decimal:
        """What is scheduled on this date: planned purchases and bills due
        (and a legacy month's layout). The only plan a date has."""
        return self.planned - self.planned_flexible

    @property
    def planned_commitments(self) -> Decimal:
        return self.planned - self.planned_everyday

    @property
    def spent_commitments(self) -> Decimal:
        return self.spent - self.spent_everyday

    @property
    def status(self) -> str:
        """over | within | unplanned | quiet for a day that has begun;
        planned | free for a date still ahead.

        A date's plan is what is scheduled on it (``scheduled_everyday``). A
        flexible budget is no plan for any date: a date ahead holding only
        its share is ``free``, and a begun date with only its share gets no
        within/quiet-against-a-plan verdict (``unplanned`` when something
        was spent, ``quiet`` when nothing was). ``over`` is unchanged: the
        everyday spending is more than the plan rows hold on the date, the
        flexible budgets' own money included — spending inside a monthly
        limit is never over."""
        if self.kind == "future":
            return "planned" if self.scheduled_everyday > ZERO else "free"
        if self.planned_everyday > ZERO and self.spent_everyday > self.planned_everyday:
            return "over"
        if self.scheduled_everyday > ZERO:
            return "within"
        return "unplanned" if self.spent_everyday > ZERO else "quiet"

    @property
    def everyday_left(self) -> Optional[Decimal]:
        """What the plan rows hold on the date minus the everyday spending,
        for a begun date with a verdict (``over`` or ``within``); negative
        when over, and today never more than the month has left. None for a
        date with no scheduled everyday plan."""
        if self.status not in ("over", "within"):
            return None
        left = self.planned_everyday - self.spent_everyday
        return left if self.most is None else min(left, self.most)


@dataclass(frozen=True)
class CalendarLine:
    key: str
    label: str
    codes: Tuple[str, ...]
    group: str
    planned: Decimal
    spent: Decimal
    source: Optional[str] = None  # categories.line_source
    # a user line's stored MITA lines it takes the place of (mcp_budget_lines)
    replaces: Tuple[str, ...] = ()
    # obligation | planned | flexible | set_aside; legacy for a month laid out
    # before spending patterns existed; unplanned for spending with no budget
    # line (``_spending_type``)
    spending_type: str = "legacy"
    pattern: Optional[str] = None
    purchases: Tuple[Purchase, ...] = ()
    next_purchase: Optional[Purchase] = None  # the first from today on
    days_left: int = 0  # today and the days after it, for a month not ended
    # True when the user named the purchase days; False when MITA proposed
    # them (about once a week / N times a month with no day named).
    purchase_dates_stated: Optional[bool] = None
    # The forecast engine's pace for this line (get_budget_forecast's own
    # per-category figures): spent per day so far, the plan per day of the
    # month, and spent pace ÷ planned pace.
    pace_per_day: Optional[Decimal] = None
    planned_per_day: Optional[Decimal] = None
    pace_ratio: Optional[Decimal] = None
    days_until_exhausted: Optional[int] = None

    @property
    def remaining(self) -> Decimal:
        return self.planned - self.spent

    def guidance(self) -> Tuple[Optional[Decimal], Optional[Decimal]]:
        """For a flexible line of a month not ended: what is left of it per
        day (today included) and per week — arithmetic, never a forecast."""
        if self.spending_type != "flexible" or self.days_left <= 0:
            return None, None
        left = max(ZERO, self.remaining)
        per_day = (left / self.days_left).quantize(Decimal("0.01"), ROUND_HALF_UP)
        per_week = (
            (left * 7 / self.days_left).quantize(Decimal("0.01"), ROUND_HALF_UP)
            if self.days_left >= 7
            else left
        )
        return per_day, per_week

    @property
    def pace_status(self) -> Optional[str]:
        """For a flexible line: not_started | on_pace | faster_than_pace
        (spending at least RISK_PACE_RATIO × its planned pace — the
        forecast's "at risk" rule) | over_limit (beyond the month's amount).
        Guidance, not a verdict on any date."""
        if self.spending_type != "flexible" or self.planned <= ZERO:
            return None
        if self.spent > self.planned:
            return PACE_OVER_LIMIT
        if self.spent <= ZERO:
            return PACE_NOT_STARTED
        if self.pace_ratio is not None and self.pace_ratio >= RISK_PACE_RATIO:
            return PACE_FAST
        return PACE_ON


PACE_NOT_STARTED = "not_started"
PACE_ON = "on_pace"
PACE_FAST = "faster_than_pace"
PACE_OVER_LIMIT = "over_limit"


@dataclass(frozen=True)
class CalendarBill:
    occurrence: BillOccurrence
    line: str
    # the month's budget has money for this bill's line — not what MITA moved
    # onto it from other budgets once a bill the plan leaves out was paid
    in_plan: bool
    # The expenses the user linked to this due date (obligation_payments),
    # whenever they were recorded.
    paid: Decimal = ZERO
    paid_on: Tuple[date, ...] = ()
    state: str = BILL_LATER
    days_until: int = 0

    @property
    def reminder_from(self) -> date:
        return self.occurrence.day - timedelta(days=REMINDER_DAYS)

    @property
    def outstanding(self) -> Decimal:
        return max(ZERO, self.occurrence.amount - self.paid)


def bill_state(day: date, amount: Decimal, paid: Decimal, today: date) -> str:
    """paid | overdue | due_today | upcoming | later, relative to today.
    Paid in full ends the reminders; a part paid does not."""
    if amount > ZERO and paid >= amount:
        return BILL_PAID
    if day < today:
        return BILL_OVERDUE
    if day == today:
        return BILL_DUE_TODAY
    if (day - today).days <= REMINDER_DAYS:
        return BILL_UPCOMING
    return BILL_LATER


@dataclass(frozen=True)
class CalendarMonth:
    year: int
    month: int
    position: str  # past | current | future
    today: date
    plan_generated: bool
    days: List[CalendarDay]
    lines: List[CalendarLine]
    bills: List[CalendarBill]
    forecast: Optional[ForecastResult]
    stated_income: Optional[Decimal]
    other_currencies: Tuple[str, ...]
    # bills to remind of from today: due within REMINDER_DAYS (this month or
    # the first days of the next), due today, or past due and not recorded
    reminders: Tuple[CalendarBill, ...] = ()
    # 2.11: the everyday lines' spending suggestions from today — the one
    # scheduler (spending_rhythm), from the same plan lines; never stored,
    # never part of a date's amount, a total or a balance
    suggestions: Optional[MonthSuggestions] = None
    # 2.12 (owner brief 2026-12-18, §7): periods for the lines MITA has no
    # days for — proposed by MITA, or the user's own — from the same capped
    # line money as the suggestions; never stored as purchases
    windows: Optional[MonthWindows] = None
    # the day this month's plan was first saved, when after the 1st (2.12):
    # MITA's periods start then; spending recorded earlier still counts
    plan_started: Optional[date] = None
    # the day a line was first given its purchase dates, when after the
    # plan's own first day (owner brief 2026-12-22, §2)
    schedule_since: Mapping[str, date] = field(default_factory=dict)
    # what MITA lowered of its own suggestions when it opened the month
    lowered: Mapping[str, Lowered] = field(default_factory=dict)

    def line_started(self, line: str) -> Optional[date]:
        """The day a line's schedule began in this month, when after the 1st:
        its own, else the plan's."""
        return self.schedule_since.get(line) or self.plan_started

    def _sum(self, group: Optional[str], attr: str) -> Decimal:
        return sum(
            (
                getattr(line, attr)
                for line in self.lines
                if group is None or line.group == group
            ),
            ZERO,
        )

    @property
    def total_planned(self) -> Decimal:
        return self._sum(None, "planned")

    @property
    def total_spent(self) -> Decimal:
        return self._sum(None, "spent")

    @property
    def commitments_planned(self) -> Decimal:
        return self._sum(GROUP_COMMITMENT, "planned")

    @property
    def set_aside_planned(self) -> Decimal:
        return self._sum(GROUP_SET_ASIDE, "planned")

    @property
    def everyday_planned(self) -> Decimal:
        return self._sum(GROUP_EVERYDAY, "planned")

    @property
    def everyday_held(self) -> Decimal:
        """``plan.held_together`` over the everyday lines the budget has."""
        return plan.held_together(
            line.remaining
            for line in self.lines
            if line.group == GROUP_EVERYDAY and line.spending_type != "unplanned"
        )

    @property
    def commitments_spent(self) -> Decimal:
        return self._sum(GROUP_COMMITMENT, "spent")

    @property
    def everyday_spent(self) -> Decimal:
        return self._sum(GROUP_EVERYDAY, "spent")

    @property
    def planned_after_today(self) -> Decimal:
        """The plan on the dates after today (every line except money set
        aside). After MITA's automatic rebalancing it can hold less than what
        is left to spend: rebalancing takes money from later dates to cover a
        day that went over, and money left unspent on a past date stays on
        that date (``realtime_rebalancer.rebalance_after_overspend``)."""
        return sum((d.planned for d in self.days if d.kind == "future"), ZERO)

    @property
    def scheduled_after_today(self) -> Decimal:
        """What is scheduled on the dates after today: planned purchases and
        bills due (a legacy month's layout too). No flexible budget is in
        it — what those still hold is ``flexible_left``, for the whole
        month, on no date."""
        return sum((d.planned_scheduled for d in self.days if d.kind == "future"), ZERO)

    @property
    def flexible_lines(self) -> List[CalendarLine]:
        return [line for line in self.lines if line.spending_type == "flexible"]

    def _most(self) -> Optional[Decimal]:
        """What is left to spend, never below 0: the most any budget of a month
        not ended may still offer."""
        if self.forecast is None or self.position == "past":
            return None
        return max(ZERO, self.forecast.left_to_spend)

    @property
    def flexible_left(self) -> Decimal:
        """What the flexible budgets still hold for the month (never below 0
        per line: an overspent line holds nothing), and never more than what is
        left to spend."""
        held = sum((max(ZERO, line.remaining) for line in self.flexible_lines), ZERO)
        most = self._most()
        return held if most is None else min(held, most)

    def _flexible_guides(self) -> Optional[Decimal]:
        """The sum of the flexible lines' left per day; None when no line
        has guidance (no flexible budget, or the month has ended)."""
        days = [line.guidance()[0] for line in self.flexible_lines]
        known = [d for d in days if d is not None]
        return sum(known, ZERO) if known else None

    def _guide_cap(self) -> Optional[Decimal]:
        """The month's safe average a day (never below 0): the most the
        flexible budgets' guidance may say, for a month not ended."""
        most = self._most()
        if most is not None and self.forecast.safe_daily_limit is not None:
            return max(ZERO, self.forecast.safe_daily_limit)
        return most  # the month's last day: what is left today bounds it (ME-2)

    def line_guidance(
        self, line: CalendarLine
    ) -> Tuple[Optional[Decimal], Optional[Decimal]]:
        """A line's own average a day and a week (``CalendarLine.guidance``),
        never more than the whole month has left."""
        per_day, per_week = line.guidance()
        cap, most = self._guide_cap(), self._most()
        if per_day is None or per_week is None or cap is None or most is None:
            return per_day, per_week
        return min(per_day, cap), min(per_week, most)

    @property
    def flexible_per_day(self) -> Optional[Decimal]:
        """The flexible budgets' guidance for each day left, today included:
        the sum of each line's left per day — never more than the month's
        safe average a day (the forecast's safe_daily_limit, never below 0).
        Envelopes can still hold money that is no longer safe to spend (an
        overspend nothing could cover, a bill paid without its link); then
        the safe average is the guide. Guidance, not cash on hand.

        An arithmetic average, not a personalized recommendation: nothing
        here weighs days by the user's habits, income level, country or pay
        days. The calendar draws it (since 2.11.0) as the average left per day
        on today and every date ahead — a layer of its own, never part of what
        a date has scheduled (docs/chatgpt-app/calendar-guidance-layer.md)."""
        guide = self._flexible_guides()
        if guide is None:
            return None
        cap = self._guide_cap()
        return guide if cap is None else min(guide, cap)

    @property
    def flexible_per_day_capped(self) -> Optional[bool]:
        """Which branch of ``flexible_per_day``'s ``min`` applied: True when
        the flexible lines' own guidance adds up to more than the safe
        average a day, so the guide is that average; False when the guide is
        their sum; None without a guide. No new figure — the reason the two
        can differ (a bill not paid yet, spending outside the flexible
        budgets) is the forecast's."""
        guide = self._flexible_guides()
        if guide is None:
            return None
        cap = self._guide_cap()
        return cap is not None and guide > cap

    @property
    def bills_due_after_today(self) -> Decimal:
        return sum(
            (b.occurrence.amount for b in self.bills if b.occurrence.day > self.today),
            ZERO,
        )


# --- saved payments -> dated occurrences ----------------------------------------


def occurrences_in_month(
    payment: SavedPayment, year: int, month: int
) -> List[BillOccurrence]:
    """The dates a saved payment falls on in one month, from the rule the user
    stated (``monthly_obligations.due_dates_in_month``, the dates the plan
    holds its money on) — never before the date it was scheduled for
    (``anchor``), the rule itself since MB-1 (the filter below only restates
    it).

    Monthly: the anchor's day of the month, on the month's last day when the
    month is shorter. Weekly: every matching weekday. One-time: the anchor.
    """
    days = due_dates_in_month(
        payment.anchor,
        payment.recurrence,
        year,
        month,
        payment.day_of_month,
        payment.origin,
        payment.ends_on,
    )
    return [
        BillOccurrence(
            day=day,
            category=payment.category,
            amount=payment.amount,
            merchant=payment.merchant,
            recurrence=(
                payment.recurrence if payment.recurrence in (MONTHLY, WEEKLY) else None
            ),
            obligation_id=payment.obligation_id,
        )
        for day in days
        if day >= payment.anchor
    ]


def counts_in_month(payment: SavedPayment, year: int, month: int) -> bool:
    """Whether a saved payment belongs to the month's commitments — the rule
    the reviewed budget uses for its obligations
    (``budget_draft.obligations_for_month``): a payment counts in a month that
    has one of its dates on or after its first date (MB-1, owner decision
    2026-11-29: a bill saved after this month's date has passed is first due
    next month and asks nothing of this one); a one-time payment only in its
    own month — the same dates ``occurrences_in_month`` draws."""
    return (
        due_in_month(
            payment.amount,
            payment.anchor,
            payment.recurrence,
            year,
            month,
            payment.day_of_month,
            payment.origin,
            payment.ends_on,
        )
        > ZERO
    )


# --- the pure builder -----------------------------------------------------------


def _total(
    entries: Mapping[str, List[Decimal]],
    group_of: Mapping[str, str],
    index: int,
    groups: Tuple[str, ...],
) -> Decimal:
    """One day's planned (index 0) or spent (index 1) over the given groups."""
    return sum(
        (
            values[index]
            for key, values in entries.items()
            if group_of.get(key, GROUP_EVERYDAY) in groups
        ),
        ZERO,
    )


def _bill_line(o: BillOccurrence, buckets: Set[str], keyed: bool) -> str:
    """The plan line a bill's money is on: its own in a keyed month, its
    category's (shown with its paired bucket) in a legacy one."""
    if keyed and o.obligation_id is not None:
        return bill_key(o.obligation_id)
    return line_key(o.category, buckets)


def _settled_bills(
    occurrences: Sequence[BillOccurrence],
    payments: Mapping[Tuple[UUID, date], Sequence[Tuple[date, Decimal]]],
    buckets: Set[str],
    planned_lines: Set[str],
    today: date,
    keyed: bool,
) -> List[CalendarBill]:
    """Each bill date with what the user linked to it as paid
    (``obligation_payments``); nothing else counts."""
    bills = []
    for o in occurrences:
        linked = list(payments.get((o.obligation_id, o.day), ()))
        paid = sum((amount for _, amount in linked), ZERO)
        line = _bill_line(o, buckets, keyed)
        bills.append(
            CalendarBill(
                occurrence=o,
                line=line,
                in_plan=line in planned_lines,
                paid=paid,
                paid_on=tuple(sorted({day for day, _ in linked})),
                state=bill_state(o.day, o.amount, paid, today),
                days_until=(o.day - today).days,
            )
        )
    return bills


def _next_month(year: int, month: int) -> Tuple[int, int]:
    return (year + 1, 1) if month == 12 else (year, month + 1)


def _reminders(
    bills: Sequence[CalendarBill],
    payments: Sequence[SavedPayment],
    year: int,
    month: int,
    today: date,
    buckets: Set[str],
    planned_lines: Set[str],
    next_month_paid: Optional[
        Mapping[Tuple[UUID, date], Sequence[Tuple[date, Decimal]]]
    ] = None,
) -> Tuple[CalendarBill, ...]:
    """The bills to remind of from today: this month's bills due within
    REMINDER_DAYS, due today or past due and not paid (the current month
    only), and the next month's bills due within REMINDER_DAYS of today —
    with what the user already linked to them (``next_month_paid``)."""
    current = (year, month) == (today.year, today.month)
    found = [
        bill
        for bill in bills
        if bill.state in (BILL_DUE_TODAY, BILL_UPCOMING)
        or (bill.state == BILL_OVERDUE and current)
    ]
    following = _next_month(year, month)
    horizon = today + timedelta(days=REMINDER_DAYS)
    next_month_paid = next_month_paid or {}
    for payment in payments:
        for o in occurrences_in_month(payment, *following):
            if today <= o.day <= horizon:
                linked = list(next_month_paid.get((o.obligation_id, o.day), ()))
                paid = sum((amount for _, amount in linked), ZERO)
                if o.amount > ZERO and paid >= o.amount:
                    continue  # already paid early: nothing to remind of
                line = line_key(o.category, buckets)
                found.append(
                    CalendarBill(
                        occurrence=o,
                        line=line,
                        in_plan=line in planned_lines,
                        paid=paid,
                        paid_on=tuple(sorted({day for day, _ in linked})),
                        state=bill_state(o.day, o.amount, paid, today),
                        days_until=(o.day - today).days,
                    )
                )
    found.sort(
        key=lambda b: (b.occurrence.day, b.occurrence.category, -b.occurrence.amount)
    )
    return tuple(found)


def _day_kind(day: date, today: date) -> str:
    if day < today:
        return "past"
    return "today" if day == today else "future"


def _spending_type(
    key: str,
    codes: Sequence[str],
    group: str,
    kinds: Mapping[str, str],
    budgeted: Optional[Set[str]],
) -> str:
    """How a line's money is laid out in the month: the kind stamped on its
    rows when the budget was saved, else what the reviewed plan says of it.

    A line with no stamp is a month laid out before 2.7.0 (``legacy``) only
    when the reviewed plan has money on it. Without any it is spending the
    budget has no line for (``unplanned``) or the line of a saved payment the
    plan leaves out (``obligation``: a bill saved after the budget). Goal
    reservations carry no stamp in any month: ``set_aside`` beside stamped
    lines. ``budgeted`` None: the caller gave no reviewed plan."""
    stamped = next((kinds[c] for c in codes if c in kinds), None)
    if stamped is not None:
        return stamped
    if group == GROUP_SET_ASIDE:
        return "set_aside" if kinds else "legacy"
    if budgeted is None or key in budgeted:
        return "legacy"
    return "obligation" if is_bill_key(key) else "unplanned"


def build_calendar(
    *,
    year: int,
    month: int,
    today: date,
    planned: Mapping[Tuple[date, str], Decimal],
    spent: Mapping[Tuple[date, str], Decimal],
    payments: Iterable[SavedPayment] = (),
    plan_generated: bool,
    forecast: Optional[ForecastResult] = None,
    stated_income: Optional[Decimal] = None,
    other_currencies: Sequence[str] = (),
    replaces: Optional[Mapping[str, Sequence[str]]] = None,
    paid: Optional[Mapping[Tuple[UUID, date], Sequence[Tuple[date, Decimal]]]] = None,
    next_month_paid: Optional[
        Mapping[Tuple[UUID, date], Sequence[Tuple[date, Decimal]]]
    ] = None,
    commitment_lines: Optional[Iterable[str]] = None,
    names: Optional[Mapping[str, str]] = None,
    kinds: Optional[Mapping[str, str]] = None,
    base: Optional[Mapping[Tuple[date, str], Decimal]] = None,
    patterns: Optional[Mapping[str, str]] = None,
    stated_dates: Optional[Mapping[str, bool]] = None,
    history: Optional[Mapping[str, Cadence]] = None,
    window_decisions: Optional[Mapping[str, Tuple[str, Tuple[WindowSpec, ...]]]] = None,
    plan_saved_on: Optional[date] = None,
    pay_days: Sequence[int] = (),
    undated: frozenset = frozenset(),
    schedule_since: Optional[Mapping[str, date]] = None,
    lowered: Optional[Mapping[str, Lowered]] = None,
) -> CalendarMonth:
    """The calendar of one month from per-(local day, plan line) plan and
    spend. Pure: no I/O, no clock. ``replaces``: the user's own lines and
    the MITA lines each takes the place of, as stored. ``paid``: per (saved
    payment, due date) the ``(recorded day, amount)`` of the expenses the
    user linked to it. ``commitment_lines``: the month's commitments
    (``obligation_lines.month_commitments``); without them (the sign-in
    page's fictional month) they are derived from the plan and the saved
    payments' categories, as before obligations had lines of their own.
    ``names``: the user's names for their saved payments' lines. ``kinds``:
    each line's kind as the month's rows say (``spending_schedule``); ``base``:
    the month's reviewed plan per (date, line) — a planned line's purchases,
    and what tells a budget line from spending without one (None: not given,
    every line with money is taken for a budget line);
    ``patterns``: each planned line's pattern in words. ``history``: each
    line's cadence in the user's own complete months
    (``personalization.line_history``) — with the month's plan it gives the
    spending suggestions (``spending_rhythm``). ``schedule_since``: the day a
    line was first given its purchase dates, when after the plan's first.
    ``lowered``: what MITA lowered when it opened the month."""
    replaces = replaces or {}
    paid = paid or {}
    kinds = kinds or {}
    patterns = patterns or {}
    stated_dates = stated_dates or {}
    first, last = month_days(year, month)
    planned_by_cat: Dict[str, Decimal] = defaultdict(lambda: ZERO)
    spent_by_cat: Dict[str, Decimal] = defaultdict(lambda: ZERO)
    for (_, category), amount in planned.items():
        planned_by_cat[category] += amount
    for (_, category), amount in spent.items():
        spent_by_cat[category] += amount
    buckets: Set[str] = set(planned_by_cat)
    budgeted = None if base is None else plan.budgeted_lines(base, buckets)
    base = base or {}
    since = {
        line_key(code, buckets): day
        for code, day in (schedule_since or {}).items()
        if first < day <= last
    }

    payments = list(payments)
    occurrences = sorted(
        (
            occurrence
            for payment in payments
            for occurrence in occurrences_in_month(payment, year, month)
        ),
        key=lambda o: (o.day, o.category, -o.amount),
    )

    keyed = month_is_keyed(buckets)
    grouped = group_lines(
        planned_by_cat, spent_by_cat, names, getattr(spent, "sources", None)
    )
    # The forecast's bills: the month's commitments — the rule
    # ``get_budget_status.today`` uses too (``plan.bill_line_keys``).
    codes_in_month = [code for _, _, codes, _, _ in grouped for code in codes]
    if commitment_lines is None:
        commitment_lines = [c for c in codes_in_month if is_bill_line(c)] + [
            p.category
            for p in payments
            if counts_in_month(p, year, month) and is_recordable(p.category)
        ]
    commitment_keys = plan.bill_line_keys(codes_in_month, buckets, commitment_lines)

    # A planned line's purchases: the reviewed plan's dates and amounts,
    # with what was spent on the line each date.
    spent_on: Dict[Tuple[date, str], Decimal] = defaultdict(lambda: ZERO)
    for (day, code), amount in spent.items():
        spent_on[(day, line_key(code, buckets))] += amount
    purchases_of: Dict[str, List[Purchase]] = defaultdict(list)
    for (day, code), amount in sorted(base.items()):
        if kinds.get(code) == "planned" and amount > ZERO:
            key = line_key(code, buckets)
            purchases_of[key].append(
                Purchase(
                    key,
                    day,
                    amount,
                    spent_on[(day, key)],
                    proposed=stated_dates.get(key) is False,
                )
            )
    month_open = (year, month) >= (today.year, today.month)
    days_left = 0 if not month_open else (last - max(today, first)).days + 1

    pace = (
        {c.category: c for c in forecast.all_categories}
        if forecast is not None and plan_generated
        else {}
    )
    lines: List[CalendarLine] = []
    group_of: Dict[str, str] = {}
    # the lines the budget has no money for: what is on their rows MITA moved
    # there from other budgets, after the money was spent
    unbudgeted: Set[str] = set()
    for key, name, codes, line_planned, line_spent in grouped:
        if any(is_set_aside(c) for c in codes):
            group = GROUP_SET_ASIDE
        elif key in commitment_keys:
            group = GROUP_COMMITMENT
        else:
            group = GROUP_EVERYDAY
        group_of[key] = group
        if budgeted is not None and key not in budgeted and group != GROUP_SET_ASIDE:
            unbudgeted.add(key)
        purchases = tuple(purchases_of.get(key, ()))
        lines.append(
            CalendarLine(
                key=key,
                label=name,
                codes=tuple(codes),
                group=group,
                planned=line_planned,
                spent=line_spent,
                source=(
                    None if key in unbudgeted else line_source(codes, line_planned)
                ),
                replaces=tuple(replaces.get(key, ())),
                spending_type=_spending_type(key, codes, group, kinds, budgeted),
                pattern=patterns.get(key),
                purchases=purchases,
                # the first still ahead: a purchase made today is not upcoming
                next_purchase=next(
                    (
                        p
                        for p in purchases
                        if p.day > today or (p.day == today and p.spent <= ZERO)
                    ),
                    None,
                ),
                days_left=days_left,
                purchase_dates_stated=stated_dates.get(key),
                pace_per_day=pace[key].daily_pace if key in pace else None,
                planned_per_day=pace[key].planned_per_day if key in pace else None,
                pace_ratio=pace[key].overspend_ratio if key in pace else None,
                days_until_exhausted=(
                    pace[key].days_until_exhausted if key in pace else None
                ),
            )
        )
    lines.sort(key=lambda line: (-line.planned, -line.spent, line.key))
    # money that is on no date of its own: a flexible budget's share, and what
    # covers spending with no budget line
    undated_money = {
        line.key for line in lines if line.spending_type == "flexible"
    } | unbudgeted
    purchases_by_day: Dict[date, List[Purchase]] = defaultdict(list)
    for line in lines:
        for p in line.purchases:
            purchases_by_day[p.day].append(p)

    per_day: Dict[date, Dict[str, List[Decimal]]] = defaultdict(
        lambda: defaultdict(lambda: [ZERO, ZERO])
    )
    for (day, code), amount in planned.items():
        per_day[day][line_key(code, buckets)][0] += amount
    for (day, code), amount in spent.items():
        per_day[day][line_key(code, buckets)][1] += amount

    days: List[CalendarDay] = []
    day = first
    while day <= last:
        entries = per_day.get(day, {})
        days.append(
            CalendarDay(
                day=day,
                kind=_day_kind(day, today),
                planned=_total(
                    entries, group_of, 0, (GROUP_COMMITMENT, GROUP_EVERYDAY)
                ),
                planned_everyday=_total(entries, group_of, 0, (GROUP_EVERYDAY,)),
                set_aside=_total(entries, group_of, 0, (GROUP_SET_ASIDE,)),
                spent=_total(entries, group_of, 1, ALL_GROUPS),
                spent_everyday=_total(entries, group_of, 1, (GROUP_EVERYDAY,)),
                planned_flexible=sum(
                    (v[0] for k, v in entries.items() if k in undated_money), ZERO
                ),
                scheduled_everyday=sum(
                    (
                        v[0]
                        for k, v in entries.items()
                        if k not in undated_money
                        and group_of.get(k, GROUP_EVERYDAY) == GROUP_EVERYDAY
                    ),
                    ZERO,
                ),
                most=(
                    max(ZERO, forecast.left_to_spend)
                    if day == today and forecast is not None and plan_generated
                    else None
                ),
                purchases=tuple(purchases_by_day.get(day, ())),
                lines=tuple(
                    sorted(
                        (
                            DayLine(
                                line=key,
                                planned=values[0],
                                spent=values[1],
                                # neither has a date of its own
                                scheduled=(ZERO if key in undated_money else values[0]),
                            )
                            for key, values in entries.items()
                            if values[0] != ZERO or values[1] != ZERO
                        ),
                        # largest first by what the date shows for the line:
                        # what is scheduled on it, or what was spent
                        key=lambda dl: (-max(dl.scheduled, dl.spent), dl.line),
                    )
                ),
            )
        )
        day += timedelta(days=1)

    planned_lines = (
        {line.key for line in lines if line.planned > ZERO}
        if budgeted is None
        else budgeted
    )
    bills = _settled_bills(occurrences, paid, buckets, planned_lines, today, keyed)
    reminders = _reminders(
        bills,
        payments,
        year,
        month,
        today,
        buckets,
        planned_lines,
        next_month_paid,
    )
    position = (
        "past"
        if (year, month) < (today.year, today.month)
        else "future" if (year, month) > (today.year, today.month) else "current"
    )
    suggestions = None
    windows = None
    started = None
    if plan_generated and position != "past":
        history = history or {}
        # a planned line's money on each date as the stored plan holds it
        # (with the line's own settlement), which its suggestions follow
        held_on: Dict[str, Dict[date, Decimal]] = defaultdict(
            lambda: defaultdict(lambda: ZERO)
        )
        for (day, code), amount in planned.items():
            if kinds.get(code) == "planned":
                held_on[line_key(code, buckets)][day] += amount
        started = plan_start(year, month, plan_saved_on)

        def line_start(key: str) -> Optional[date]:
            return since.get(key) or started

        def before_start(key: str) -> Decimal:
            begun = line_start(key)
            if begun is None:
                return ZERO
            return sum(
                (a for (day, k), a in spent_on.items() if k == key and day < begun),
                ZERO,
            )

        # the user's answers for this month's periods win over a habit MITA
        # infers from their records (independent review 2026-12-21)
        decided = frozenset(window_decisions or {})
        items = [
            LineInput(
                line=line.key,
                planned=line.planned,
                spent=line.spent,
                rhythm=rhythm_of(line.key, line.replaces),
                no_date_this_month=(
                    line.key in undated and line.spending_type != "planned"
                ),
                user_decided=line.key in decided,
                purchase_dates=(
                    tuple(p.day for p in line.purchases)
                    if line.spending_type == "planned"
                    else ()
                ),
                dates_stated=not any(p.proposed for p in line.purchases),
                history=history.get(line.key, NO_CADENCE),
                spent_today=spent_on[(today, line.key)] > ZERO,
                purchase_amounts=(
                    tuple(sorted(held_on[line.key].items()))
                    if line.spending_type == "planned"
                    else ()
                ),
                started=line_start(line.key),
                spent_before_start=before_start(line.key),
            )
            for line in lines
            if line.group == GROUP_EVERYDAY
            and line.planned > ZERO
            and line.key not in unbudgeted
        ]
        limit = forecast.left_to_spend if forecast is not None else None
        suggestions = month_suggestions(items, year, month, today, limit)
        windows = _windows(
            suggestions,
            items,
            spent_on,
            window_decisions or {},
            year,
            month,
            today,
            started,
            pay_days,
            laid_out=frozenset(
                line.key for line in lines if line.spending_type == "legacy"
            ),
        )
    return CalendarMonth(
        year=year,
        month=month,
        position=position,
        today=today,
        plan_generated=plan_generated,
        days=days,
        lines=lines,
        bills=bills,
        forecast=forecast if plan_generated else None,
        stated_income=stated_income,
        other_currencies=tuple(other_currencies),
        reminders=reminders,
        suggestions=suggestions,
        windows=windows,
        plan_started=started,
        schedule_since=since,
        lowered=lowered or {},
    )


def _windows(
    suggestions: MonthSuggestions,
    items: Sequence[LineInput],
    spent_on: Mapping[Tuple[date, str], Decimal],
    decisions: Mapping[str, Tuple[str, Tuple[WindowSpec, ...]]],
    year: int,
    month: int,
    today: date,
    started: Optional[date] = None,
    pay_days: Sequence[int] = (),
    laid_out: frozenset = frozenset(),
) -> MonthWindows:
    """Windows for the everyday lines the suggestions hold with no date
    because MITA does not know how often the user spends on them: never for a
    line with stated days or a habit, never for a reserve, and never for a
    line of a legacy month (``laid_out``: its stored layout is already on
    every date, so periods would show the same money twice — owner brief
    2026-12-20). MITA's proposals start on ``started`` (the day the month's
    plan was first saved), never before the plan existed."""
    by_line = {item.line: item for item in items}
    inputs = []
    for line in suggestions.lines:
        decision, specs = decisions.get(line.line, (None, ()))
        if line.opportunities or line.cadence.source in (STATED, PROPOSED):
            continue  # dated: the days the user named or a frequency they gave
        if line.line in laid_out:
            continue  # a legacy month's layout: on its dates already
        if decision is None:
            # MITA proposes periods only where it knows no habit and the line
            # is not a reserve; the user's own answer for the month wins over
            # both (independent review 2026-12-21: their periods and "a
            # limit with no dates" vanished once their records showed a habit)
            if line.cadence.source != "none":
                continue  # their own habit
            if line.held_reason not in (HELD_NO_CADENCE, None):
                continue  # a reserve
        item = by_line.get(line.line)
        if item is None:
            continue
        inputs.append(
            LineWindowInput(
                line=line.line,
                rhythm=line.rhythm,
                planned=line.planned,
                spent_by_day={
                    day: amount
                    for (day, key), amount in spent_on.items()
                    if key == line.line
                    and amount != ZERO
                    and day.year == year
                    and day.month == month
                },
                money=line.held,
                decision=decision,
                user_specs=specs,
                pay_days=tuple(pay_days),
            )
        )
    return month_windows(inputs, year, month, today, start=started)


def plan_start(year: int, month: int, saved_on: Optional[date]) -> Optional[date]:
    """The day this month's plan began, inside the month: the day it was first
    saved in ChatGPT when that is after the 1st, else None (the 1st)."""
    if saved_on is None:
        return None
    first, last = month_days(year, month)
    if saved_on <= first or saved_on > last:
        return None
    return saved_on


# --- from the database ----------------------------------------------------------


def saved_payments(db: Session, ctx: UserContext) -> List[SavedPayment]:
    rows = (
        db.query(
            ScheduledExpense.id,
            ScheduledExpense.category,
            ScheduledExpense.amount,
            ScheduledExpense.merchant,
            ScheduledExpense.scheduled_date,
            ScheduledExpense.recurrence,
            ScheduledExpense.day_of_month,
            ScheduledExpense.origin,
            ScheduledExpense.ends_on,
        )
        .filter(
            ScheduledExpense.user_id == ctx.user_id,
            ScheduledExpense.deleted_at.is_(None),
            ScheduledExpense.status == "pending",
        )
        .order_by(
            ScheduledExpense.scheduled_date,
            ScheduledExpense.category,
            ScheduledExpense.id,
        )
        .all()
    )
    return [
        SavedPayment(
            category=category,
            amount=Decimal(str(amount)),
            merchant=(merchant or "").strip() or None,
            anchor=anchor,
            recurrence=recurrence,
            obligation_id=obligation_id,
            day_of_month=day_of_month,
            origin=origin,
            ends_on=ends_on,
        )
        for (
            obligation_id,
            category,
            amount,
            merchant,
            anchor,
            recurrence,
            day_of_month,
            origin,
            ends_on,
        ) in rows
    ]


def _as_pairs(found) -> Dict[Tuple[UUID, date], List[Tuple[date, Decimal]]]:
    return {
        key: [(p.day, p.amount) for p in payments] for key, payments in found.items()
    }


def calendar_month(
    db: Session, ctx: UserContext, year: int, month: int
) -> CalendarMonth:
    """Indexed reads inside the caller's READ ONLY transaction (plan, ledger,
    base plan and saved payments for the bills' reserve); never materializes a
    month (``ensure_month_plan`` writes)."""
    first, last = month_days(year, month)
    view = plan.month_plan(db, ctx, year, month)  # the month's rows, once
    planned, generated, kinds, base = (
        view.planned,
        view.generated,
        view.kinds,
        view.base,
    )
    spent = plan.month_spent(db, ctx, year, month, view)
    commitments = plan.commitments_from(db, ctx, year, month, view)
    # Stored patterns describe the month's planned lines — and a line laid
    # out with no date this month although the user gave a pattern (every
    # two weeks from a date after it), which is held, not proposed periods.
    # One rule with the preview and setup (``line_patterns``): a line of the
    # user's own shows what they said for the MITA line it takes the place of.
    said = (
        line_patterns(
            stored_statements(db, ctx.user_id),
            view.lines.replaces,
            period_answers(db, ctx.user_id),
        )
        if {"planned", "flexible"} & set(kinds.values())
        else LinePatterns()
    )
    stated = said.patterns
    # A stored pattern describes a planned line only when it gives this plan's
    # own dates (one changed after the month was saved applies once it is
    # saved again).
    current = view.described(said.said, year, month)
    # planned purchases with no date this month: the user's pattern gives
    # none before the next date they gave (the month was laid out flexible)
    no_date = {
        line: stated[line]
        for line, kind in kinds.items()
        if kind == "flexible"
        and line in stated
        and stated[line].kind == "planned"
        and not purchase_dates(stated[line], year, month)
    }
    forecast = (
        plan.plan_forecast(ctx, year, month, view, spent, commitments)
        if generated
        else None
    )
    following = (year + 1, 1) if month == 12 else (year, month + 1)
    buckets = {code for (_, code) in planned}
    # suggestions are for a month not ended: an ended month reads no history
    history = (
        personalization.line_history(db, ctx, buckets, year, month, lines=view.lines)
        if generated and (year, month) >= (ctx.today.year, ctx.today.month)
        else None
    )
    return build_calendar(
        year=year,
        month=month,
        today=ctx.today,
        planned=planned,
        spent=spent,
        payments=saved_payments(db, ctx),
        plan_generated=generated,
        forecast=forecast,
        stated_income=ctx.stated_monthly_income,
        other_currencies=ledger.other_currencies_in_range(db, ctx, first, last),
        replaces=budget_lines.stored_lines(db, ctx),
        paid=_as_pairs(obligations.payments_by_due(db, ctx, year, month)),
        next_month_paid=_as_pairs(obligations.payments_by_due(db, ctx, *following)),
        commitment_lines=commitments.lines,
        names=obligations.obligation_names(db, ctx),
        kinds=kinds,
        base=base,
        patterns={
            line: (
                describe_once(p, view.purchase_days(line))
                if line in view.once
                else describe(p)
            )
            for line, p in {**current, **no_date}.items()
        },
        stated_dates={line: dates_are_stated(p) for line, p in current.items()},
        undated=frozenset(no_date),
        history=(
            {line: history.cadence(line) for line in history.days}
            if history is not None
            else None
        ),
        # the user's answers to the periods (2.12): read with the history,
        # i.e. only for a month not ended that has a plan
        window_decisions=(
            window_decisions(db, ctx, year, month) if history is not None else None
        ),
        plan_saved_on=view.saved_on,
        schedule_since=view.schedule_since,
        # stated paydays split a few-times-a-month line per paycheck (2.12)
        pay_days=ctx.pay_days if ctx.pay_frequency == "twice_monthly" else (),
        lowered=view.lowered,
    )


def window_decisions(db: Session, ctx: UserContext, year: int, month: int):
    """The user's answers to the periods of one month, by line
    (``mcp_window_decisions``, 0047); a GET never writes one."""
    rows = db.execute(
        select(
            McpWindowDecision.line,
            McpWindowDecision.decision,
            McpWindowDecision.windows,
        )
        .where(
            McpWindowDecision.user_id == ctx.user_id,
            McpWindowDecision.month == date(year, month, 1),
        )
        .order_by(McpWindowDecision.line)
    ).all()
    return decisions_by_line([(r.line, r.decision, r.windows) for r in rows])

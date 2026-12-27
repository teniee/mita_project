"""A monthly budget draft, computed (never stored) from what MITA knows.

Inputs, in priority order — every one read from the database, none from the
model: the user's stated monthly net income; their saved repeating
obligations (scheduled expenses); their monthly savings target; the canonical
engine (``monthly_plan_service.allocations_from_profile`` →
``generate_budget_from_answers``, laid out by ``distribute_budget_over_days``).
Each saved obligation is planned in full on its due dates
(``monthly_obligations.due_dates_in_month``; owner decision 2026-11-02, F-8),
never spread over other days.

Economic personalization (2.11, owner brief 2026-12-01;
docs/chatgpt-app/economic-personalization.md): MITA's own lines — only those
still in the plan after the user's lines, "does not apply" and the user's
"that is everything" — take their amount from the strongest evidence
(``queries/personalization``): purchases the user described × their usual
amount, then the user's own history on the line (at least two complete
months), then official statistics for the household's national income fifth
(or every household in the country), then MITA's generic share, the same
for every class. The class comes from the official income distribution,
never from numbers set in another currency. Like every MITA line they are only ever
scaled down to fit (the weakest evidence first, to the cent); the user's
amounts, bills and savings are never touched, and what no line takes stays
unallocated. No LLM.

Personalized onboarding (2.8): when the user said the spending they described
is what they regularly spend on (``mcp_setup_answers.everyday_spending =
described``), MITA's lines they never confirmed are ``unknown`` and left out —
the same engine run, with those lines among the replaced buckets — and their
money stays unallocated (outside the calendar). They are listed
with what MITA would suggest, so the user can add them. Without that answer a
draft is computed exactly as before (every MITA line suggested).

Budget lines the user names and sets themselves (F-11: "Fuel €200",
"Cigarettes €200") are kept exactly — the month's saved lines plus the ones
asked for in this preview — and MITA allocates only the money left, leaving
out its own lines that a user line replaces (``mcp_budget_lines``).
ChatGPT decides what the user's words mean; nothing here interprets them.
Two things only the user can say about such a line (2.13.2): whether its
amount is a limit for every month or what the month's own purchases cost
(``queries/own_amounts``), and whether it is money the plan already has under
another name (``queries/same_spending``) — one name is one line, everything
else is asked.

Against a saved plan the draft keeps two lists apart (owner brief 2026-12-22,
§2): ``changes`` — lines whose monthly money differs — and
``schedule_changes`` — lines whose dates do: a spending line's kind, how
often and its dates, or a bill whose due dates really moved. Each names its
line and nothing the plan's rows do not show. Continued into a month with no
plan, the user's own lines are listed (``carried_over``) with what is unclear
about them, and a line the user said is for one month only stays in it
(``once``).

What the user described and this budget does not hold is never dropped in
silence (2.13.2, ``queries/described``): a line no money was left for is in
``ProfileAllocation.requested``, every other one in ``described`` with the
question that would budget it.

The draft's digest covers exactly what would be saved (allocations and the
day-by-day layout). ``save_monthly_budget`` recomputes the draft from the
same inputs and saves it only if the digest is unchanged — so what the user
reviewed is, byte for byte, what is saved, and a draft can never be edited
in transit (see ``app/mcp/crypto.py`` for the signed token).
"""

from __future__ import annotations

import calendar
import hashlib
import json
import os
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, FrozenSet, List, Mapping, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.country_profiles_loader import CONFIG_DIR as PROFILE_DIR
from app.db.models import ScheduledExpense
from app.mcp.categories import PLAN_LABELS, label, source_of
from app.mcp.crypto import DraftClaims
from app.mcp.errors import ValidationError
from app.mcp.queries import (
    assignment,
    budget_lines,
    described,
    ledger,
    own_amounts,
    personalization,
)
from app.mcp.queries import plan as plan_queries
from app.mcp.queries import same_spending
from app.mcp.queries import setup as setup_queries
from app.mcp.queries.own_amounts import OwnAmount
from app.mcp.queries.periods import UserContext, month_days
from app.mcp.queries.spending import count_question, day_question
from app.services.core.engine.counted_purchases import (
    IS_LIMIT,
    IS_NOT_SAID,
    IS_PURCHASES,
    AmountMark,
)
from app.services.core.engine.spending_rhythm import (
    HISTORY_MONTHS,
    complete_months_before,
)
from app.services.core.engine.spending_schedule import (
    DATES,
    KIND_NOT_APPLICABLE,
    KIND_PLANNED,
    LINE_FLEXIBLE,
    LINE_OBLIGATION,
    LINE_PLANNED,
    MONTHLY,
    PatternError,
    SpendingPattern,
    describe,
    describe_once,
    pattern_json,
    purchase_dates,
)
from app.services.core.engine.user_budget_lines import (
    ENGINE_BUCKETS,
    PlanConflict,
    is_user_line,
)
from app.services.expense_lines import line_map, month_rules
from app.services.financial_features import enabled
from app.services.monthly_obligations import due_dates_in_month
from app.services.monthly_plan_service import (
    ProfileAllocation,
    allocations_from_profile,
    behavioral_month_calendar,
    latest_plan_month_before,
)
from app.services.obligation_lines import bill_key, is_bill_key
from app.services.spending_patterns import (
    LinePatterns,
    Statement,
    line_patterns,
    not_applicable,
    period_answers,
    stored_statements,
)

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
# How long a reviewed preview stays savable. Integrity does not depend on it —
# save_monthly_budget rebuilds the draft under the ledger lock and compares the
# digest, refuses changed inputs and a month that has ended — so this only
# bounds how stale a confirmation may be: one sitting, including a pause to
# check other figures before saying yes.
DRAFT_TTL = timedelta(hours=2)
UNSTATED_REGIONS = {None, "", "ZZ"}


@dataclass(frozen=True)
class Obligation:
    name: Optional[str]
    category: str
    amount: Decimal  # counted in this month
    basis: str
    # the dates it is due on in the month, each for ``unit_amount``
    due_dates: Tuple[date, ...] = ()
    unit_amount: Decimal = ZERO
    obligation_id: Optional[UUID] = None  # scheduled_expenses.id

    @property
    def line(self) -> str:
        """Its own plan line (``obligation_lines``): its money never shares
        a row with everyday money of the same category."""
        return bill_key(self.obligation_id) if self.obligation_id else self.category


@dataclass(frozen=True)
class HistorySummary:
    months_used: int
    period_start: Optional[date]
    period_end: Optional[date]
    average_monthly_spending: Optional[Decimal]
    category_averages: Dict[str, Decimal] = field(default_factory=dict)


# One requested line: (name or line key, monthly amount — None when MITA
# counts it (``amount_is``) or it stays as it is —, MITA lines it replaces —
# None keeps the saved choice for an existing line).
RequestLine = Tuple[str, Optional[Decimal], Optional[Tuple[str, ...]]]
# One requested spending pattern: (line name or key, how it is bought).
RequestPattern = Tuple[str, SpendingPattern]


def _pattern_claim(name: str, p: SpendingPattern):
    return (
        name,
        p.kind,
        p.frequency,
        tuple(p.weekdays),
        tuple(p.days_of_month),
        p.times_per_month,
        p.anchor_date.isoformat() if p.anchor_date else None,
        format(p.typical_amount, "f") if p.typical_amount is not None else None,
    )


def _pattern_from_claim(claim) -> RequestPattern:
    name, kind, freq, wd, dom, times, anchor, typical = claim
    return name, SpendingPattern(
        kind=kind,
        frequency=freq,
        weekdays=tuple(wd),
        days_of_month=tuple(dom),
        times_per_month=times,
        anchor_date=date.fromisoformat(anchor) if anchor else None,
        typical_amount=Decimal(typical) if typical is not None else None,
    )


@dataclass(frozen=True)
class DraftRequest:
    """The user's own budget lines asked for in a preview (F-11), lines to
    take out of the month's plan, and how the user buys for a line (spending
    patterns, saved with the plan)."""

    lines: Tuple[RequestLine, ...] = ()
    remove: Tuple[str, ...] = ()
    patterns: Tuple[RequestPattern, ...] = ()
    # (line name or key, True: for this month only | False: every month)
    once: Tuple[Tuple[str, bool], ...] = ()
    # (line name or key, what the user said its amount is: own_amounts.ANSWERS)
    amount_is: Tuple[Tuple[str, str], ...] = ()
    counts: Tuple[Tuple[str, Tuple[str, ...]], ...] = ()
    apply_existing: bool = False

    @property
    def empty(self) -> bool:
        return not (self.lines or self.remove or self.patterns)

    def claims(self, year: int, month: int, expires: int, digest: bytes) -> DraftClaims:
        return DraftClaims(
            year,
            month,
            expires,
            digest,
            tuple(
                (key, None if amount is None else format(amount, "f"), replaces)
                for key, amount, replaces in self.lines
            ),
            self.remove,
            tuple(_pattern_claim(name, p) for name, p in self.patterns),
            self.once,
            self.amount_is,
            self.counts,
            self.apply_existing,
        )

    @classmethod
    def from_claims(cls, claims: DraftClaims) -> "DraftRequest":
        return cls(
            tuple(
                (key, None if amount is None else Decimal(amount), replaces)
                for key, amount, replaces in claims.lines
            ),
            tuple(claims.remove),
            tuple(_pattern_from_claim(c) for c in claims.patterns),
            tuple(claims.once),
            tuple(claims.amount_is),
            claims.counts,
            claims.apply_existing,
        )


@dataclass(frozen=True)
class FreedMoney:
    """Where the money of MITA's lines the user said do not apply went,
    measured against the same engine run with those lines kept: shown, never
    moved silently (F-12)."""

    excluded: Dict[str, Decimal]  # what each left-out line would have had
    added: Dict[str, Decimal]  # what each of MITA's other lines gained
    unallocated: Decimal  # what stayed unassigned to any line

    @property
    def total(self) -> Decimal:
        return sum(self.excluded.values(), ZERO)


@dataclass(frozen=True)
class LineChange:
    category: str
    before: Optional[Decimal]
    after: Optional[Decimal]


@dataclass(frozen=True)
class SchedulePart:
    """When one line's money is spent, in one plan of a month."""

    kind: str  # planned | flexible | obligation
    how: Optional[str]  # in words; None when only its dates are known
    dates: Tuple[date, ...]  # purchase or due dates; () for a limit


# What about a line's schedule differs from the saved plan.
CHANGED_KIND = "line_type"
CHANGED_FREQUENCY = "frequency"
CHANGED_DATES = "dates"
CHANGED_BILL_DATES = "bill_dates"


@dataclass(frozen=True)
class ScheduleChange:
    """A line the saved plan and this draft both have, spent on other terms.
    Money is ``LineChange``'s: here it is only said to be the same or not."""

    line: str
    changed: Tuple[str, ...]
    before: SchedulePart
    after: SchedulePart
    amount_before: Decimal
    amount_after: Decimal


@dataclass(frozen=True)
class CarriedLine:
    line: str
    amount: Decimal  # in this month
    # monthly_limit: a whole month's plan held it, the user kept it through a
    # second month, or said so. purchases: what this month's purchases cost.
    # unclear: what the amount was for is not known.
    reading: str
    # unclear: why — the plan it comes from began late, its date may have
    # been a single occasion, or it is what that month's purchases cost and
    # may as well be a limit
    why: Optional[str] = None
    # purchases: the line's amount in the month it comes from
    before: Optional[Decimal] = None

    def with_amount(self, own: OwnAmount) -> "CarriedLine":
        """The line as this month has it. What the user said about its amount
        stands against MITA's doubts about the plan it comes from."""
        if own.meaning == IS_PURCHASES:
            return replace(
                self,
                amount=own.amount,
                reading=READING_PURCHASES,
                why=None,
                before=self.amount,
            )
        if own.meaning == IS_LIMIT:
            return replace(self, reading=READING_MONTHLY, why=None)
        if own.meaning == IS_NOT_SAID:
            return replace(self, reading=READING_UNCLEAR, why=WHY_NOT_SAID)
        return self


READING_MONTHLY = "monthly_limit"
READING_PURCHASES = "purchases"
READING_UNCLEAR = "unclear"
WHY_PART_MONTH = "part_month"
WHY_DATED = "dated"
WHY_NOT_SAID = "not_said"
# A plan first saved in the month's first week is read as the whole month's.
WHOLE_MONTH_UNTIL = 7


@dataclass(frozen=True)
class CarriedOver:
    """The user's own lines a month without a plan continues from an earlier
    one, with the same amounts, or this month's own purchases for a line that
    counts them; ``left_out``: the ones for that month only."""

    year: int
    month: int
    began: Optional[date]  # the earlier plan's first day, when a late one
    lines: Tuple[CarriedLine, ...]
    left_out: Tuple[Tuple[str, Decimal], ...] = ()

    @property
    def unclear(self) -> Tuple[CarriedLine, ...]:
        return tuple(x for x in self.lines if x.reading == READING_UNCLEAR)


@dataclass(frozen=True)
class BudgetDraft:
    year: int
    month: int
    income: Decimal
    savings_requested: Decimal
    obligations: List[Obligation]
    allocation: ProfileAllocation
    calendar_map: Dict[str, Dict[str, Decimal]]
    digest: bytes
    existing_plan: bool
    history: HistorySummary
    # The request with every name resolved to its line key (what the token
    # carries), MITA's lines each user line replaces, what differs from the
    # saved month, and notes for the user.
    request: DraftRequest = field(default_factory=DraftRequest)
    replaces: Dict[str, Tuple[str, ...]] = field(default_factory=dict)
    counts: dict = field(default_factory=dict)
    moves: tuple = ()
    changes: Tuple[LineChange, ...] = ()
    notes: Tuple[str, ...] = ()
    # How each line's money is laid out (spending_schedule.LINE_KINDS) and
    # the stated pattern behind it; where it came from (the user's saved
    # pattern, or this preview); MITA lines the user said do not apply.
    line_kinds: Dict[str, str] = field(default_factory=dict)
    patterns: Dict[str, SpendingPattern] = field(default_factory=dict)
    pattern_sources: Dict[str, str] = field(default_factory=dict)
    not_applicable: Tuple[str, ...] = ()
    freed: Optional["FreedMoney"] = None
    # 2.8: MITA lines left out because the user never confirmed them (with
    # what MITA would suggest), where that money went, and how much MITA
    # knows: "personalized" or "preliminary", the topics still open.
    unconfirmed: Optional["FreedMoney"] = None
    personalization: str = "preliminary"
    payments_state: str = "unknown"
    spending_state: str = "unknown"
    # the topics a personalized budget needs that are unknown or only partly
    # known (``SetupState.unknown_required_topics``): a draft with any is
    # saved only after the user chose a preliminary plan
    open_topics: Tuple[str, ...] = ()
    # saved payments first due after this month (MB-1): (name, first date) —
    # saved, so the user did answer, but nothing of this month's
    starts_later: Tuple[Tuple[str, date], ...] = ()
    # 2.11: the household's income position and each MITA line's evidence
    evidence: Optional["personalization.Evidence"] = None
    evidence_first: bool = False
    # 2.13 (owner brief 2026-12-22): lines whose schedule differs from the
    # saved plan's; the lines continued from an earlier month; the lines for
    # this month only, with how each is bought; the day a line was first
    # given its dates, when after the plan's own; and the planned lines whose
    # dates before today nobody has spoken for
    schedule_changes: Tuple[ScheduleChange, ...] = ()
    carried_over: Optional[CarriedOver] = None
    once: Dict[str, Optional[SpendingPattern]] = field(default_factory=dict)
    schedule_since: Dict[str, date] = field(default_factory=dict)
    past_dates: Dict[str, Tuple[date, ...]] = field(default_factory=dict)
    # 2.13.2: what the user described that this budget has no money for and
    # does not name among what was left without any
    described: Tuple["described.DescribedLine", ...] = ()
    # described as spending, but saved payments: {line: the payments in words}
    as_payments: Mapping[str, Tuple[str, ...]] = field(default_factory=dict)
    # each of the user's own lines: its amount, what it is and what the
    # month's own purchases cost
    own_amounts: Mapping[str, OwnAmount] = field(default_factory=dict)
    # what MITA takes for granted about which spending is which
    # (``queries/same_spending``)
    assumed: Tuple[str, ...] = ()
    # what the user's savings goals already reserve in the month, beside the
    # plan: not in it, and nothing in it is planned with that money
    goals: Decimal = ZERO

    @property
    def user_lines(self) -> FrozenSet[str]:
        return frozenset(self.allocation.manual)

    @property
    def needs_choice(self) -> bool:
        """Saving this draft would make a preliminary plan the user did not
        choose: a required topic is still unknown or only partly known (a
        skipped one is the user's choice)."""
        return bool(self.open_topics)

    @property
    def user_set_total(self) -> Decimal:
        return sum(self.allocation.manual.values(), ZERO)

    @property
    def plan_total(self) -> Decimal:
        return sum(self.allocation.allocations.values(), ZERO)

    @property
    def fixed_total(self) -> Decimal:
        return sum(self.allocation.fixed.values(), ZERO)

    @property
    def days_in_month(self) -> int:
        return calendar.monthrange(self.year, self.month)[1]

    @property
    def flexible_total(self) -> Decimal:
        """Only funded suggestions in the new preview. Older services include the reserve."""
        if self.evidence_first:
            return sum(self.allocation.discretionary.values(), ZERO)
        return self.allocation.discretionary_total

    @property
    def daily_flexible_average(self) -> Decimal:
        """Spending money a day: MITA's flexible part and the user's own lines."""
        flexible = self.flexible_total + self.user_set_total
        return (flexible / self.days_in_month).quantize(CENT, rounding=ROUND_HALF_UP)

    def calendar_entries(self) -> Dict[Tuple[date, str], Decimal]:
        return {
            (date.fromisoformat(day), category): Decimal(str(amount))
            for day, categories in self.calendar_map.items()
            for category, amount in categories.items()
        }


def _months_after(year: int, month: int, count: int) -> Tuple[int, int]:
    index = year * 12 + (month - 1) + count
    return index // 12, index % 12 + 1


def target_month(ctx: UserContext, month: Optional[str]) -> Tuple[int, int]:
    """'YYYY-MM' limited to the user's current or next month."""
    current = (ctx.today.year, ctx.today.month)
    allowed = (current, _months_after(*current, 1))
    if month is None:
        return current
    try:
        year, number = (int(part) for part in month.split("-"))
    except ValueError:
        raise ValidationError("month must be written YYYY-MM.") from None
    if (year, number) not in allowed:
        raise ValidationError(
            f"A budget can be planned for the current month ({allowed[0][0]}-"
            f"{allowed[0][1]:02d}) or the next one ({allowed[1][0]}-{allowed[1][1]:02d})."
        )
    return year, number


def payments_starting_after(
    db: Session, ctx: UserContext, year: int, month: int
) -> Tuple[Tuple[str, date], ...]:
    """``(name, first due date)`` of the saved REGULAR payments (monthly or
    weekly — what ``get_setup_status`` counts) first due after the month:
    saved, so not "none saved", but nothing of this month's (MB-1)."""
    last = date(year, month, calendar.monthrange(year, month)[1])
    rows = db.execute(
        select(
            ScheduledExpense.merchant,
            ScheduledExpense.category,
            ScheduledExpense.scheduled_date,
        )
        .where(
            ScheduledExpense.user_id == ctx.user_id,
            ScheduledExpense.deleted_at.is_(None),
            ScheduledExpense.status == "pending",
            ScheduledExpense.recurrence.in_(("monthly", "weekly")),
            ScheduledExpense.scheduled_date > last,
        )
        .order_by(ScheduledExpense.scheduled_date, ScheduledExpense.id)
    ).all()
    return tuple(
        ((merchant or "").strip() or label(category), first)
        for merchant, category, first in rows
    )


def obligations_for_month(
    db: Session, ctx: UserContext, year: int, month: int
) -> List[Obligation]:
    """The user's saved obligations that fall in this month.

    Each counts from its first due date (``monthly_obligations``, MB-1): a
    monthly one once, a weekly one once per matching weekday on or after its
    first date; a one-time one only when dated inside the month.
    """
    rows = db.execute(
        select(
            ScheduledExpense.id,
            ScheduledExpense.merchant,
            ScheduledExpense.category,
            ScheduledExpense.amount,
            ScheduledExpense.scheduled_date,
            ScheduledExpense.recurrence,
            ScheduledExpense.day_of_month,
            ScheduledExpense.origin,
            ScheduledExpense.ends_on,
        )
        .where(
            ScheduledExpense.user_id == ctx.user_id,
            ScheduledExpense.deleted_at.is_(None),
            ScheduledExpense.status == "pending",
        )
        .order_by(
            ScheduledExpense.scheduled_date,
            ScheduledExpense.category,
            ScheduledExpense.id,
        )
    ).all()
    found: List[Obligation] = []
    for (
        obligation_id,
        merchant,
        category,
        amount,
        due,
        recurrence,
        day,
        origin,
        ends_on,
    ) in rows:
        amount = Decimal(str(amount))
        name = (merchant or "").strip() or None
        dates = tuple(
            due_dates_in_month(due, recurrence, year, month, day, origin, ends_on)
        )
        counted = amount * len(dates)
        if counted <= ZERO:
            continue
        if recurrence == "monthly":
            basis = "monthly"
        elif recurrence == "weekly":
            basis = f"weekly × {len(dates)} {calendar.day_name[due.weekday()]}s"
        else:
            basis = f"one-time on {due.isoformat()}"
        found.append(
            Obligation(name, category, counted, basis, dates, amount, obligation_id)
        )
    return found


def dated_bills(obligations: List[Obligation]) -> List[Tuple[date, str, Decimal]]:
    """``(due date, plan line, amount)`` for every date an obligation is due
    on: what ``month_calendar`` places in full on those dates."""
    return [
        (day, item.line, item.unit_amount)
        for item in obligations
        for day in item.due_dates
    ]


def comparable_saved_totals(
    saved_totals: Dict[str, Decimal], obligations: List[Obligation]
) -> Tuple[Dict[str, Decimal], bool]:
    """The saved month's line totals as the draft names its lines, and
    whether a legacy plan's obligations were re-keyed to compare them.

    A plan saved before obligations had lines of their own holds each saved
    payment's money under its category (``transportation`` 270.00 for the
    car loan). When a category holds exactly what its obligations ask for,
    it is those obligations: compared on their own lines, it is unchanged.
    """
    if any(is_bill_key(c) for c in saved_totals):
        return dict(saved_totals), False
    by_category: Dict[str, List[Obligation]] = {}
    for item in obligations:
        by_category.setdefault(item.category, []).append(item)
    out = dict(saved_totals)
    rekeyed = False
    for category, items in by_category.items():
        if out.get(category) == sum((i.amount for i in items), ZERO):
            out.pop(category)
            for item in items:
                out[item.line] = out.get(item.line, ZERO) + item.amount
            rekeyed = True
    return out, rekeyed


def history_before(
    db: Session,
    ctx: UserContext,
    year: int,
    month: int,
    first_recorded: object = personalization.READ_FIRST,
    categories: Optional[Mapping[str, Decimal]] = None,
) -> HistorySummary:
    """Recorded spending in up to three complete months before the target,
    counting only months recorded from their first day
    (``spending_rhythm.first_full_month``), in the user's own currency only
    (MITA converts nothing). The overall average counts every expense; each
    category's average counts what MITA's history amounts count — no
    payment linked to a saved bill — from ``categories`` (the same window's
    ``LineHistory.categories``) when the caller has read it."""
    if first_recorded is personalization.READ_FIRST:
        first_recorded = ledger.first_expense_day(db, ctx)
    if first_recorded is None:
        return HistorySummary(0, None, None, None)
    # one window with the evidence (spending_rhythm.complete_months_before):
    # complete months recorded from their first day, so a line never shows
    # two different averages and a month begun part-way never reads low
    months = complete_months_before(
        ctx.today, first_recorded, HISTORY_MONTHS, target=(year, month)
    )
    if not months:
        return HistorySummary(0, None, None, None)
    start = date(*months[0], 1)
    end = month_days(*months[-1])[1]
    totals = ledger.totals_by_category(db, ctx, start, end, own_currency_only=True)
    count = Decimal(len(months))
    overall = sum((t.total for t in totals), ZERO)
    if categories is None:
        categories = defaultdict(lambda: ZERO)
        for (_day, code), amount in ledger.unlinked_daily_totals(
            db, ctx, start, end
        ).items():
            if amount > ZERO:
                categories[code] += amount
    return HistorySummary(
        months_used=len(months),
        period_start=start,
        period_end=end,
        average_monthly_spending=(overall / count).quantize(CENT, ROUND_HALF_UP),
        category_averages={
            code: (total / count).quantize(CENT, ROUND_HALF_UP)
            for code, total in sorted(categories.items())
        },
    )


def _digest(
    year: int,
    month: int,
    allocation: ProfileAllocation,
    calendar_map,
    replaces: Optional[Dict[str, Tuple[str, ...]]] = None,
    kinds: Optional[Dict[str, str]] = None,
    patterns: Optional[Dict[str, SpendingPattern]] = None,
    once: Optional[Dict[str, Optional[SpendingPattern]]] = None,
    marks: Optional[Dict[str, AmountMark]] = None,
) -> bytes:
    canonical = {
        "month": f"{year:04d}-{month:02d}",
        "allocations": sorted(
            (category, str(amount))
            for category, amount in allocation.allocations.items()
        ),
        "days": sorted(
            (day, category, str(Decimal(str(amount))))
            for day, categories in calendar_map.items()
            for category, amount in categories.items()
        ),
    }
    if allocation.manual:
        # Only with user lines: a plan without them keeps the digest a bd1_
        # token issued before F-11 was signed over.
        canonical["lines"] = sorted(
            (key, sorted((replaces or {}).get(key, ()))) for key in allocation.manual
        )
    if kinds:
        # What each line is (a planned purchase and a flexible budget can
        # share dates) and the patterns that would be saved with the plan.
        canonical["kinds"] = sorted(kinds.items())
        canonical["patterns"] = sorted(
            _pattern_claim(line, pattern) for line, pattern in (patterns or {}).items()
        )
    if once:
        canonical["once"] = sorted(
            (line, json.dumps(pattern_json(pattern), sort_keys=True))
            for line, pattern in once.items()
        )
    if marks:
        # what the user said an amount is, saved with the plan
        canonical["amounts"] = sorted(
            (line, json.dumps(mark.json(), sort_keys=True))
            for line, mark in marks.items()
        )
    text = json.dumps(canonical, separators=(",", ":"), default=str)
    return hashlib.sha256(text.encode()).digest()


SAVINGS_NOT_BELOW_INCOME = (
    "The user's monthly savings target ({savings}) is not less than their "
    "stated monthly net income ({income}): nothing would be left for bills or "
    "spending, so MITA prepared nothing. Tell the user both amounts and ask "
    "which to change (update_financial_profile); never lower the target "
    "yourself and never treat it as zero."
)

PLAN_DOES_NOT_FIT = (
    "The user's own budget lines, their bills and fixed payments and their "
    "savings target add up to more than their stated monthly net income "
    "({excess} over), so MITA prepared nothing. Tell the user each part "
    "(details) and ask what to change; never lower their amounts yourself."
)

NO_INCOME = (
    "The user's stated monthly net income is 0.00, so there is nothing to "
    "build a budget from and MITA prepared nothing. Ask whether an income is "
    "expected (update_financial_profile); never assume one."
)

ASKS_FOR = (
    " The month asks for {asked} — bills, savings, the user's own budget lines "
    "and what their savings goals reserve — {excess} more than the income "
    "(details)."
)


def _refuse_over_income(
    ctx: UserContext, asks: PlanConflict, amounts: Mapping[str, OwnAmount]
) -> None:
    """What only the user can lower is more than the income: nothing is
    prepared, and every part is said to the cent (owner decision 2026-12-23;
    before, a zero income and bills above the income were refused without an
    amount)."""
    if asks.income <= ZERO:
        text = NO_INCOME + (_asks_for(asks) if asks.asked > ZERO else "")
        details = {"reason": "no_income", "currency": ctx.currency, **asks.details()}
    elif asks.savings > ZERO and asks.savings >= asks.income:
        # Never a stated target silently turned into zero (owner brief
        # 2026-12-20, §2; the rollover's clamp did that here): a target the
        # income cannot leave room beside is the user's choice to change.
        text = SAVINGS_NOT_BELOW_INCOME.format(
            savings=format(asks.savings, ".2f"), income=format(asks.income, ".2f")
        )
        details = {
            "reason": "savings_not_below_income",
            "currency": ctx.currency,
            "monthly_savings_target": format(asks.savings, ".2f"),
            "monthly_net_income": format(asks.income, ".2f"),
        }
        if asks.asked > asks.savings:
            text += _asks_for(asks)
            details.update(asks.details())
    elif asks.excess > ZERO:
        text = PLAN_DOES_NOT_FIT.format(excess=format(asks.excess, ".2f"))
        if asks.goals > ZERO:
            text += _asks_for(asks)
        text += own_amounts.counted_words(amounts, ctx.currency)
        details = {"reason": "plan_exceeds_income", "currency": ctx.currency}
        details.update(asks.details())
    else:
        return
    raise ValidationError(text, details=details)


def _asks_for(asks: PlanConflict) -> str:
    return ASKS_FOR.format(
        asked=format(asks.asked, ".2f"), excess=format(asks.excess, ".2f")
    )


def _user_lines(
    db: Session,
    ctx: UserContext,
    year: int,
    month: int,
    saved_totals: Mapping[str, Decimal],
    request: DraftRequest,
    said: Mapping[str, Statement],
) -> Tuple[FrozenSet[str], Dict[str, Tuple[str, ...]], DraftRequest]:
    """The month's user lines after the request: ``(their keys, {key: MITA
    lines it replaces}, the request with names resolved to keys)`` — its
    patterns are resolved by ``_requested_patterns``, the amounts settled by
    ``own_amounts``. ``said``: the lines the user described, with or without
    an amount: the same name is the same line, and one MITA asks about can be
    taken out too ("no, leave it out" answers the question)."""
    if request.empty and not any(is_user_line(c) for c in saved_totals):
        return frozenset(), {}, request  # an automatic-only budget, as before F-11
    stored = budget_lines.stored_lines(db, ctx)
    for line, (hide, _take) in month_rules(
        db, ctx.user_id, date(year, month, 1), inherit=True
    ).items():
        stored[line] = hide
    known = set(stored) | {c for c in (*saved_totals, *said) if is_user_line(c)}
    lines = {c for c in saved_totals if is_user_line(c)}
    replaces = {key: stored.get(key, ()) for key in lines}
    asked_once, answers = dict(request.once), dict(request.amount_is)
    once: List[Tuple[str, bool]] = []
    amount_is: List[Tuple[str, str]] = []

    removed: List[str] = []
    for name in request.remove:
        key = budget_lines.key_for(name, known)
        if (
            key not in lines
            and key
            not in described.own_lines(db, ctx, said, lines, year, month).waiting
        ):
            raise ValidationError(
                f"{label(key)} is not one of the user's budget lines in "
                f"{year:04d}-{month:02d}'s plan.",
                details={"reason": "unknown_budget_line"},
            )
        lines.discard(key)
        replaces.pop(key, None)
        removed.append(key)

    resolved: List[RequestLine] = []
    named = set()
    for name, amount, replaced in request.lines:
        key = budget_lines.key_for(name, known)
        if key.casefold() in named or key in removed:
            raise ValidationError(
                f"{label(key)} is named more than once. Give each budget line "
                "once: one amount, or remove it.",
                details={"reason": "duplicate_budget_line"},
            )
        named.add(key.casefold())
        known.add(key)
        lines.add(key)
        if replaced is not None:
            replaces[key] = tuple(sorted(set(replaced)))
        else:
            replaces[key] = stored.get(key, replaces.get(key, ()))
        resolved.append((key, amount, replaced))
        if name in asked_once:
            once.append((key, asked_once[name]))
        if name in answers:
            amount_is.append((key, answers[name]))
    return (
        frozenset(lines),
        replaces,
        DraftRequest(
            tuple(resolved),
            tuple(removed),
            once=tuple(once),
            amount_is=tuple(amount_is),
        ),
    )


def _carried_over(
    db: Session,
    ctx: UserContext,
    template: Tuple[int, int],
    patterns: Mapping[str, SpendingPattern],
) -> Tuple[Dict[str, Decimal], Mapping[str, AmountMark], CarriedOver]:
    """The user's own lines of an earlier month, as a month without a plan
    continues them: ``({line: amount there}, what that plan says its amounts
    are, what to show about them)``.

    Amounts are never scaled: they are carried exactly, and a line that
    counts its purchases counts this month's (``CarriedLine.with_amount``). A
    line said to be for that month only stays there. An amount from a plan
    first saved after the month's first week may have been meant for the rest
    of that month, and a day of the month may have been a single occasion:
    MITA cannot tell and says so — unless the month before that plan already
    had the line, which makes it the user's monthly one."""
    view = plan_queries.month_plan(db, ctx, *template)
    totals = {
        line: amount
        for line, amount in view.base_by_line().items()
        if is_user_line(line)
    }
    left_out = tuple(sorted((c, a) for c, a in totals.items() if c in view.once))
    totals = {c: a for c, a in totals.items() if c not in view.once}
    first, last = month_days(*template)
    late = view.saved_on
    if late is None or not first <= late <= last or late.day <= WHOLE_MONTH_UNTIL:
        late = None
    dated = {
        line
        for line in totals
        if (pattern := patterns.get(line)) is not None
        and pattern.kind == KIND_PLANNED
        and pattern.frequency in (MONTHLY, DATES)
    }
    kept_before: FrozenSet[str] = frozenset()
    if totals and (late is not None or dated):
        earlier = latest_plan_month_before(db, ctx.user_id, *template)
        if earlier is not None:
            before = plan_queries.month_plan(db, ctx, *earlier)
            kept_before = frozenset(set(before.base_by_line()) - set(before.once))

    def read(line: str, amount: Decimal) -> CarriedLine:
        if line in kept_before:
            return CarriedLine(line, amount, READING_MONTHLY)
        if late is not None:
            return CarriedLine(line, amount, READING_UNCLEAR, WHY_PART_MONTH)
        if line in dated:
            return CarriedLine(line, amount, READING_UNCLEAR, WHY_DATED)
        return CarriedLine(line, amount, READING_MONTHLY)

    return (
        totals,
        view.amounts,
        CarriedOver(
            *template,
            began=late,
            lines=tuple(
                read(line, amount)
                for line, amount in sorted(totals.items(), key=lambda x: (-x[1], x[0]))
            ),
            left_out=left_out,
        ),
    )


def _counts_here_notes(
    asked: Sequence[RequestLine],
    replaces: Mapping[str, Sequence[str]],
    stored: Mapping[str, Sequence[str]],
) -> List[str]:
    """What the preview changes about which recorded expenses count on one of
    the user's lines, where the line's name does not say it: they agree to it
    together with the budget. ``replaces``: after the request."""
    takes, leaves = [], []
    for line, _amount, codes in asked:
        if codes is None:
            continue  # the earlier choice stays
        now, before = set(replaces.get(line, ())), set(stored.get(line, ()))
        new = same_spending.of_another_name(line, sorted(now - before))
        gone = same_spending.of_another_name(line, sorted(before - now))
        if new:
            takes.append(same_spending.takes_words(line, new))
        if gone:
            leaves.append(same_spending.takes_words(line, gone))
    notes = []
    if takes:
        notes.append(
            "Everything recorded in the category in brackets will count on that "
            f"budget: {'; '.join(takes)}. Tell the user in one sentence. If a "
            "budget is for an occasion, or holds only some of that spending, it "
            "is not the same spending: preview again with replaces [] for it."
        )
    if leaves:
        notes.append(
            "Expenses recorded in the category in brackets no longer count on "
            f"that budget once this is saved, this month's included: "
            f"{'; '.join(leaves)}. Without a budget of its own, that spending "
            "is in none, and the other budgets have that much less."
        )
    return notes


def _same_name_notes(
    allocation: ProfileAllocation, patterns: Mapping[str, SpendingPattern]
) -> List[str]:
    """A user line named like one of MITA's lines still in the plan, or like
    one the user described that the plan has no money for."""
    notes = []
    for key in sorted(allocation.manual):
        for bucket, pattern in sorted(patterns.items()):
            if (
                bucket in ENGINE_BUCKETS
                and bucket not in allocation.discretionary
                and pattern.kind != KIND_NOT_APPLICABLE
                and PLAN_LABELS[bucket].casefold() == label(key).casefold()
            ):
                notes.append(
                    f"The user described MITA's '{PLAN_LABELS[bucket]}' line "
                    f"({bucket}) and has a line of their own called "
                    f"'{label(key)}'. If they are the same spending, preview "
                    f"again with replaces ['{bucket}'] for the user's line: what "
                    "they said about it then counts for their line."
                )
    for key in sorted(allocation.manual):
        folded = label(key).casefold()
        for bucket in sorted(allocation.discretionary):
            if PLAN_LABELS.get(bucket, "").casefold() == folded:
                notes.append(
                    f"The user's line '{label(key)}' has the same name as MITA's "
                    f"'{PLAN_LABELS[bucket]}' line ({bucket}), which is still in "
                    "the plan. If they are the same spending, preview again with "
                    f"replaces ['{bucket}'] for the user's line, so it is not "
                    "budgeted twice."
                )
    return notes


def build_draft(
    db: Session,
    ctx: UserContext,
    year: int,
    month: int,
    request: DraftRequest = DraftRequest(),
) -> BudgetDraft:
    if not setup_queries.income_set(ctx) or ctx.stated_monthly_income is None:
        raise ValidationError(
            "MITA needs the user's monthly net income to build a budget. Ask for it "
            "and save it with update_financial_profile first."
        )
    if not setup_queries.currency_set(ctx):
        raise ValidationError(
            "MITA does not know the user's currency yet. Ask for it and save it "
            "with update_financial_profile first."
        )
    income = ctx.stated_monthly_income
    savings = setup_queries.known_monthly_savings(ctx) or ZERO
    obligations = obligations_for_month(db, ctx, year, month)
    starts_later = payments_starting_after(db, ctx, year, month)
    fixed: Dict[str, Decimal] = {}
    for item in obligations:
        fixed[item.line] = fixed.get(item.line, ZERO) + item.amount

    view = plan_queries.month_plan(db, ctx, year, month)
    saved = view.base
    saved_totals = view.base_by_line()
    statements = stored_statements(db, ctx.user_id)
    notes: List[str] = []
    # the plan the user's own lines are in now, and its month
    line_totals: Mapping[str, Decimal] = saved_totals
    marks, plan_month = view.amounts, (year, month)
    carried: Optional[CarriedOver] = None
    if not saved:
        # No plan for the month yet: the user's own lines continue from their
        # latest month, as MITA's rollover carries a month forward.
        template = latest_plan_month_before(db, ctx.user_id, year, month)
        if template is not None:
            line_totals, marks, carried = _carried_over(
                db, ctx, template, {k: said.pattern for k, said in statements.items()}
            )
            plan_month = template
    lines, replaces, resolved = _user_lines(
        db, ctx, year, month, line_totals, request, statements
    )
    # One spending is budgeted once (``same_spending``): never beside the
    # saved payment of the same name, nor beside MITA's own line of it.
    payments = same_spending.saved_payments(db, ctx, year, month)
    same_spending.refuse_reserved_twice(
        [key for key, *_ in resolved.lines], payments, savings, ctx.currency
    )
    joined = same_spending.joined_by_name(lines, replaces)
    replaces.update({line: (code,) for line, code in joined.items()})
    counts = assignment.resolve(
        db,
        ctx,
        date(year, month, 1),
        lines,
        request,
        replaces,
        notes,
        view.lines.claims,
    )
    if not enabled("MONTH_RULES", ctx) and any(
        codes is not None for _line, _amount, codes in resolved.lines
    ):
        notes.extend(
            _counts_here_notes(
                resolved.lines, replaces, budget_lines.stored_lines(db, ctx)
            )
        )
    # How the user buys for each line: one rule for every surface
    # (``spending_patterns.line_patterns``), overridden by what this preview
    # asks for (saved with the plan). A line for this month only has its own.
    asked = _requested_patterns(request.patterns, lines, replaces)
    once = {line: p for line, p in view.once.items() if line in lines}
    for key, only in resolved.once:
        if only:
            said = statements.get(key)
            once.setdefault(key, said.pattern if said is not None else None)
        elif key in once:
            # every month again: how it is bought becomes the user's habit
            kept = once.pop(key)
            if kept is not None and key not in asked:
                asked[key] = kept
    once = {line: asked.get(line, pattern) for line, pattern in once.items()}
    said_for = line_patterns(
        {
            line: said
            for line, said in statements.items()
            if (line in lines and line not in once) or line in ENGINE_BUCKETS
        },
        line_map(lines, replaces).replaces,
        period_answers(db, ctx.user_id),
    )
    patterns: Dict[str, SpendingPattern] = dict(said_for.patterns)
    for line, pattern in once.items():
        patterns.pop(line, None)
        if pattern is not None:
            patterns[line] = pattern
    # what described the saved plan's lines before this request
    stated_before = {
        **said_for.said,
        **{line: statements[line].pattern for line in once if line in statements},
    }
    # what the amounts of the user's own lines have been until now
    known = own_amounts.known_lines(
        {line: a for line, a in line_totals.items() if is_user_line(line)},
        marks,
        patterns,
        *plan_month,
    )
    patterns.update(asked)
    notes.extend(_pattern_notes(said_for, set(asked) | set(once), statements))
    for line, pattern in sorted(asked.items()):
        which = day_question(label(line), pattern)
        if which is not None:
            notes.append(which)
    sources = {line: (ASKED if line in asked else SAVED) for line in patterns}
    # A number of purchases a month no month can always hold ("five times a
    # month on Saturdays") is the user's to clarify — never fewer purchases
    # fitted by MITA (independent review 2026-12-21).
    for line, pattern in sorted(patterns.items()):
        question = count_question(label(line), pattern, year, month)
        if question is not None:
            if sources[line] == SAVED:
                question += (
                    " (This is the pattern saved earlier: save the user's "
                    "answer with spending_patterns.)"
                )
            raise ValidationError(
                question,
                details={"reason": "purchases_exceed_days", "line": line},
            )
    given = {key: a for key, a, _replaces in resolved.lines if a is not None}
    amounts = own_amounts.settle(
        lines,
        given,
        dict(resolved.amount_is),
        known,
        patterns,
        once,
        year,
        month,
        ctx.currency,
    )
    _refuse_over_income(
        ctx,
        PlanConflict(
            income=income,
            bills=sum(fixed.values(), ZERO),
            savings=savings,
            user_set=sum((own.amount for own in amounts.values()), ZERO),
            goals=view.goals,
        ),
        amounts,
    )
    if carried is not None:
        # an amount this request sets, or what it says of one, is the user's
        # answer: nothing is continued there
        answered = {*given, *(key for key, _said in resolved.amount_is)}
        carried = replace(
            carried,
            lines=tuple(
                x.with_amount(amounts[x.line])
                for x in carried.lines
                if x.line in amounts and x.line not in answered
            ),
        )
        if not (carried.lines or carried.left_out):
            carried = None
    # a line it continues is asked about there, with the others
    continued = {x.line for x in carried.lines} if carried is not None else set()
    which = own_amounts.question(
        [
            (line, own)
            for line, own in amounts.items()
            if own.meaning == IS_NOT_SAID and line not in continued
        ],
        year,
        month,
        ctx.currency,
    )
    if which is not None:
        notes.append(which)
    excluded = tuple(sorted(not_applicable(patterns)))
    confirmed = {line for line, p in patterns.items() if p.kind != KIND_NOT_APPLICABLE}
    replaced_by_user = {code for codes in replaces.values() for code in codes}
    # MITA's own guess at spending the user saved as a payment
    as_payment = same_spending.suggested_as_payment(
        ENGINE_BUCKETS - confirmed - set(excluded) - replaced_by_user, payments
    )
    elsewhere = replaced_by_user | set(as_payment)
    answers = setup_queries.setup_answers(db, ctx.user_id)
    unknown: Tuple[str, ...] = ()
    if setup_queries.personalized_spending(answers):
        unknown = tuple(sorted(ENGINE_BUCKETS - confirmed - set(excluded) - elsewhere))
    # 2.11 economic personalization: the household's class from official
    # statistics, and each of MITA's remaining lines' evidence — what the
    # user said, their history, statistics for their income fifth — read
    # inside this transaction, so the save under the ledger lock rebuilds the
    # same draft (the digest covers the amounts they produce).
    # Every MITA line whose money is nowhere else in the plan — the draft's and
    # those it leaves out (not_applicable, never confirmed): the comparison
    # runs keep the latter, so freed_money and not_included.would_suggest show
    # what MITA would really give them (independent review 2026-12-02, F3).
    # The draft run removes them before the fit: its amounts are unchanged.
    mita_lines = ENGINE_BUCKETS - elsewhere
    first_recorded = ledger.first_expense_day(db, ctx)  # one read, two uses
    found = personalization.evidence(
        db,
        ctx,
        lines=mita_lines,
        patterns=patterns,
        year=year,
        month=month,
        buckets=ENGINE_BUCKETS | set(lines),
        first_recorded=first_recorded,
        bill_categories={item.category for item in obligations},
        # the ledger's rule over this draft's lines: fuel recorded as ``gas``
        # is the user's own Fuel line's history when it replaces MITA's
        line_map=line_map(mita_lines | set(lines), replaces, counts),
    )
    # Opt in per MCP deployment. Keep a month already built with generic
    # shares editable under its original rules. A new month starts fresh.
    # Exclude unsupported lines from both comparison runs as well as the
    # draft so they cannot come back as fictitious "freed" money.
    unsupported = mita_lines - found.line_amounts.keys()
    evidence_first = os.getenv("MITA_EVIDENCE_FIRST", "").strip().lower() in {
        "1",
        "on",
        "true",
    } and unsupported.isdisjoint(saved_totals)
    if evidence_first:
        elsewhere = elsewhere | unsupported
    engine_inputs = dict(
        monthly_income=income,
        savings_goal=savings,
        region=ctx.region,
        fixed_expenses=fixed,
        manual_allocations={line: own.amount for line, own in amounts.items()},
        income_tier=personalization.engine_tier(found.position),
        line_amounts=found.line_amounts,
        line_ranks=found.line_ranks,
        reserved_for_goals=view.goals,
    )
    allocation = allocations_from_profile(
        **engine_inputs,
        replaced_buckets=elsewhere | set(excluded) | set(unknown),
    )
    # Each comparison is the draft against the same engine run with exactly
    # one set of lines kept, so each conserves to the cent and names only
    # lines of this draft: not_applicable lines (as in 2.7.0 when nothing is
    # unconfirmed) and the lines the user never confirmed.
    freed = _freed_money(
        allocation,
        excluded,
        dict(engine_inputs, replaced_buckets=elsewhere | set(unknown)),
    )
    unconfirmed = (
        _compare(
            allocations_from_profile(
                **engine_inputs, replaced_buckets=elsewhere | set(excluded)
            ),
            allocation,
            unknown,
        )
        if unknown
        else None
    )
    if freed is not None:
        gained = sum((a for a in freed.added.values() if a > ZERO), ZERO)
        notes.append(
            "Leaving out "
            + ", ".join(label(c) for c in sorted(freed.excluded))
            + f" freed {format(freed.total, 'f')}: MITA's other lines got "
            f"{format(gained, 'f')} in total and "
            f"{format(freed.unallocated, 'f')} stays unallocated (freed_money). "
            "Show the user; to give it to particular lines instead, set their "
            "amounts with budget_lines (kept exactly) and preview again."
        )
    calendar_map, kinds = behavioral_month_calendar(
        year, month, allocation.allocations, dated_bills(obligations), patterns
    )
    theirs = described.own_lines(
        db, ctx, statements, {*lines, *resolved.remove}, year, month
    )
    not_held = described.not_budgeted(
        {
            **{c: p for c, p in patterns.items() if c in ENGINE_BUCKETS},
            **theirs.waiting,
        },
        set(allocation.allocations)
        | {c for c, amount in allocation.requested.items() if amount > ZERO},
        year,
        month,
    )
    shown = {
        line: p
        for line, p in patterns.items()
        if line in allocation.allocations or line in excluded
    }
    for line, pattern in sorted(shown.items()):
        own = amounts.get(line)
        if (
            pattern.typical_amount is not None
            and kinds.get(line) == "planned"
            and line in allocation.allocations
            # else the question about its amount has said both figures
            and (own is None or own.meaning != IS_NOT_SAID)
        ):
            dates = purchase_dates(pattern, year, month)
            each = (allocation.allocations[line] / len(dates)).quantize(
                CENT, ROUND_HALF_UP
            )
            if dates and abs(each - pattern.typical_amount) >= CENT:
                notes.append(
                    f"{label(line)}: {len(dates)} purchases this month of about "
                    f"{format(each, 'f')} each from its monthly amount; the user "
                    f"said a purchase is usually {format(pattern.typical_amount, 'f')}."
                    + (own_amounts.COUNT_INSTEAD if own and not own.meaning else "")
                )
    if not enabled("MONTH_RULES", ctx):
        notes.extend(
            same_spending.joined_words(line, code)
            for line, code in sorted(joined.items())
        )
    notes.extend(
        same_spending.questions(
            allocation.manual,
            replaces,
            allocation.discretionary,
            confirmed,
            payments,
            allocation.savings,
            ctx.currency,
        )
    )
    notes.extend(_same_name_notes(allocation, patterns))
    assumed = [
        same_spending.left_out_words(line, found_payments)
        for line, found_payments in as_payment.items()
    ]
    apart = same_spending.assumed_apart(
        allocation.manual, replaces, allocation.discretionary
    )
    if apart:
        assumed.append(apart)
    compared, rekeyed = comparable_saved_totals(saved_totals, obligations)
    schedule_changes = _schedule_changes(
        view,
        stated_before,
        SchedulePlan(calendar_map, kinds, patterns, once),
        compared,
        allocation.allocations,
        year,
        month,
    )
    if saved and rekeyed:
        notes.append(OWN_LINES_NOTE.format(month=f"{year:04d}-{month:02d}"))
    if (
        saved
        and not view.kinds
        and compared == allocation.allocations
        and saved != _entries(calendar_map)
        and not rekeyed
    ):
        # a fact of the saved rows (no line kinds), not a guess at a cause
        notes.append(LEGACY_LAYOUT_NOTE.format(month=f"{year:04d}-{month:02d}"))
    schedule_since, past_dates = _dates_from_today(
        db, ctx, year, month, view, kinds, calendar_map, allocation, replaces
    )
    changes = tuple(
        LineChange(
            category, compared.get(category), allocation.allocations.get(category)
        )
        for category in sorted(
            set(compared) | set(allocation.allocations),
            key=lambda c: (source_of(c) != "set_by_you", c),
        )
        if saved and compared.get(category) != allocation.allocations.get(category)
    )
    # One decision for setup, preview, save and reconnect (owner brief
    # 2026-12-20, §2): the topics are judged by get_setup_status's own rule
    # (``SetupState``), never a second one here — before, one saved bill
    # made regular payments "answered" in the draft while setup said
    # "partially_known", a skip with a bill saved became "answered", and
    # "described" with no bill was "unknown" here but "none" in setup.
    state = setup_queries.setup_state(db, ctx)
    payments_state = state.topic_state(setup_queries.TOPIC_REGULAR_PAYMENTS)
    spending_state = state.topic_state(setup_queries.TOPIC_EVERYDAY_SPENDING)
    if spending_state == setup_queries.STATE_UNKNOWN and (statements or lines):
        # what the user says in this very preview (their lines, patterns)
        spending_state = setup_queries.STATE_PARTIAL
    moves = assignment.changes(
        db, ctx, year, month, view, allocation, replaces, counts, notes
    )

    def digest_with_rules(original):
        if not enabled("MONTH_RULES", ctx):
            return original
        # Include the target routing and affected amounts in the preview.
        return hashlib.sha256(
            original + json.dumps([counts, moves], sort_keys=True).encode()
        ).digest()

    return BudgetDraft(
        counts=counts,
        moves=moves,
        year=year,
        month=month,
        income=income,
        savings_requested=savings,
        obligations=obligations,
        allocation=allocation,
        calendar_map=calendar_map,
        digest=digest_with_rules(
            _digest(
                year,
                month,
                allocation,
                calendar_map,
                replaces,
                kinds,
                asked,
                once,
                {
                    line: own.mark
                    for line, own in amounts.items()
                    if own.mark is not None
                },
            )
        ),
        existing_plan=bool(saved),
        history=history_before(
            db, ctx, year, month, first_recorded, found.history.categories
        ),
        request=DraftRequest(
            resolved.lines,
            resolved.remove,
            tuple(sorted(asked.items())),
            resolved.once,
            resolved.amount_is,
            request.counts,
            request.apply_existing,
        ),
        replaces={key: replaces.get(key, ()) for key in allocation.manual},
        changes=changes,
        notes=tuple(notes),
        line_kinds=kinds,
        patterns=shown,
        pattern_sources={line: sources[line] for line in shown},
        not_applicable=excluded,
        freed=freed,
        unconfirmed=unconfirmed,
        personalization=(
            "personalized"
            if state.budget_readiness == setup_queries.READINESS_PERSONALIZED
            else "preliminary"
        ),
        payments_state=payments_state,
        spending_state=spending_state,
        open_topics=tuple(state.unknown_required_topics),
        starts_later=starts_later,
        evidence=found,
        evidence_first=evidence_first,
        schedule_changes=schedule_changes,
        carried_over=carried,
        once=once,
        schedule_since=schedule_since,
        past_dates=past_dates,
        described=not_held,
        as_payments=theirs.payments,
        own_amounts=amounts,
        assumed=tuple(assumed),
        goals=view.goals,
    )


def _compare(
    kept: ProfileAllocation, allocation: ProfileAllocation, left_out: Tuple[str, ...]
) -> Optional[FreedMoney]:
    """``allocation`` (lines ``left_out`` removed) against ``kept`` (the same
    engine run keeping them): what they had, what the other lines gained, what
    stayed unallocated.

    A left-out line the kept run asked money for is listed even when a tight
    month gave it nothing (with evidence, MITA's own shares give way first):
    the user is still asked whether it applies; it freed 0.00 (independent
    review 2026-12-02: such lines vanished from ``not_included``)."""
    asked = kept.requested or kept.discretionary
    excluded = {
        code: kept.discretionary.get(code, ZERO)
        for code in left_out
        if asked.get(code, ZERO) > ZERO
    }
    if not excluded:
        return None
    added = {
        code: amount - kept.discretionary.get(code, ZERO)
        for code, amount in allocation.discretionary.items()
        if amount != kept.discretionary.get(code, ZERO)
    }
    return FreedMoney(
        excluded=excluded,
        added=added,
        unallocated=allocation.unallocated - kept.unallocated,
    )


def _freed_money(
    allocation: ProfileAllocation, excluded: Tuple[str, ...], engine_inputs: dict
) -> Optional[FreedMoney]:
    """The engine run without the exclusions, compared line by line."""
    if not excluded:
        return None
    try:
        kept = allocations_from_profile(**engine_inputs)
    except ValueError:  # PlanDoesNotFit included: nothing to compare with
        return None
    return _compare(kept, allocation, excluded)


# Where a line's pattern came from.
SAVED = "saved"  # the user stated it earlier (spending_patterns)
ASKED = "this_preview"  # stated now, saved with the plan


def resolve_line(name: str, user_lines) -> str:
    """The plan line a name refers to: one of the user's own lines (by name
    or ``my:`` key), else one of MITA's lines (by code or display name)."""
    text = " ".join(str(name or "").split())
    folded = text.casefold()
    for key in user_lines:
        if folded in (key.casefold(), label(key).casefold()):
            return key
    for code in ENGINE_BUCKETS:
        if folded in (code.casefold(), PLAN_LABELS.get(code, "").casefold()):
            return code
    raise ValidationError(
        f"'{text[:60]}' is not a line of this plan. Name one of the user's own "
        "lines (budget_lines) or one of MITA's lines "
        f"({', '.join(sorted(ENGINE_BUCKETS))}).",
        details={"reason": "unknown_budget_line"},
    )


def _requested_patterns(
    requested: Tuple[RequestPattern, ...],
    user_lines,
    replaces: Mapping[str, Tuple[str, ...]],
) -> Dict[str, SpendingPattern]:
    found: Dict[str, SpendingPattern] = {}
    for name, pattern in requested:
        line = resolve_line(name, user_lines)
        if pattern.kind != KIND_NOT_APPLICABLE:
            line = own_line_of(line, replaces)
        if line in found:
            raise ValidationError(
                f"{label(line)} has more than one spending pattern. Give each "
                "line one pattern.",
                details={"reason": "duplicate_pattern"},
            )
        try:
            pattern = pattern.validated()
        except PatternError as error:
            raise ValidationError(f"{label(line)}: {error}") from None
        if pattern.kind == KIND_NOT_APPLICABLE and line not in ENGINE_BUCKETS:
            raise ValidationError(
                f"{label(line)} is the user's own line: to take it out of the "
                "plan, use remove_lines.",
                details={"reason": "not_applicable_user_line"},
            )
        found[line] = pattern
    return found


def own_line_of(line: str, replaces: Mapping[str, Tuple[str, ...]]) -> str:
    """The line a statement about ``line`` is about: the user's own line when
    one takes its place in the plan ("coffee every day" is said about their
    Кофе), else ``line``."""
    own = sorted(key for key, codes in replaces.items() if line in codes)
    if len(own) > 1:
        raise ValidationError(
            f"{label(line)} is covered by more than one of the user's lines "
            f"({' and '.join(label(key) for key in own)}). Ask which one they "
            "mean and name it.",
            details={"reason": "ambiguous_budget_line"},
        )
    return own[0] if own else line


def _pattern_notes(
    found: LinePatterns, settled: set, statements: Mapping[str, object]
) -> List[str]:
    """One sentence for each line whose schedule MITA did not decide by
    itself; none for a line this preview gives a pattern."""
    notes: List[str] = []
    for line, codes in sorted(found.unclear.items()):
        if line in settled:
            continue
        said = " and ".join(
            f"{label(code)} {describe(statements[code].pattern)}" for code in codes
        )
        why = (
            f"it takes the place of lines the user buys differently ({said})"
            if len(codes) > 1
            else f"it is one of the user's lines for what they buy as {said}, and "
            "MITA does not know how much of that is for this one"
        )
        notes.append(
            f"{label(line)}: {why}. Ask once: how often, and on which days, for "
            f"{label(line)}? Until they say (spending_patterns) it is a monthly "
            "limit with no purchase dates."
        )
    for line, code in sorted(found.newer_elsewhere.items()):
        if line in settled:
            continue
        notes.append(
            f"{label(line)}: the user set this line to "
            f"{describe(statements[line].pattern)} and later said "
            f"{describe(statements[code].pattern)} about {label(code)}, the "
            "same spending. Ask once: which of the two is right now? Until they "
            "say (spending_patterns) their own line stays as they set it."
        )
    for line, pattern in sorted(found.overridden.items()):
        if line in settled:
            continue
        notes.append(
            f"{label(line)}: the user's later answer about its periods stands, "
            f"so it has no purchase dates; the earlier '{describe(pattern)}' is "
            "not brought back unless they say it again (spending_patterns)."
        )
    return notes


@dataclass(frozen=True)
class SchedulePlan:
    """The draft's side of a schedule comparison."""

    calendar_map: Mapping[str, Mapping[str, Decimal]]
    kinds: Mapping[str, str]
    patterns: Mapping[str, SpendingPattern]
    once: Mapping[str, Optional[SpendingPattern]]


LIMIT_WORDS = "a monthly limit with no purchase dates"


def _how(
    kind: str,
    pattern: Optional[SpendingPattern],
    dates: Tuple[date, ...],
    only_this_month: bool,
) -> Optional[str]:
    """How a spending line's money is spent, in words; None when its dates
    are known and no statement explains them."""
    if kind == LINE_FLEXIBLE:
        if pattern is not None and pattern.kind == KIND_PLANNED:
            # planned, with no purchase date in this month
            return f"{describe(pattern)}, with no purchase date this month"
        return LIMIT_WORDS
    if pattern is None:
        return None
    return describe_once(pattern, dates) if only_this_month else describe(pattern)


def _schedule_changes(
    view: "plan_queries.MonthPlan",
    stated: Mapping[str, SpendingPattern],
    plan: SchedulePlan,
    amounts_before: Mapping[str, Decimal],
    amounts_after: Mapping[str, Decimal],
    year: int,
    month: int,
) -> Tuple[ScheduleChange, ...]:
    """The lines both plans have whose money is spent on other terms: a
    spending line's kind, how often and its dates; a bill's due dates.

    Compared line by line on what the saved rows hold, so a line turned from
    a limit into a purchase every day is seen though every date holds the
    same money, and a bill is named only when its own dates differ. A line
    saved before MITA kept its kind is not compared (``LEGACY_LAYOUT_NOTE``)."""
    if not view.base:
        return ()
    after_days: Dict[str, set] = defaultdict(set)
    for (day, line), amount in _entries(plan.calendar_map).items():
        if amount:
            after_days[line].add(day)
    described = view.described(stated, year, month)
    found: List[ScheduleChange] = []
    for line, was in view.kinds.items():
        now = plan.kinds.get(line)
        if now is None or line not in amounts_before:
            continue  # it leaves the plan: a change of money
        days_before = view.purchase_days(line)
        days_after = tuple(sorted(after_days[line]))
        money = (amounts_before[line], amounts_after.get(line, ZERO))
        if was == now == LINE_OBLIGATION:
            if days_before != days_after:
                found.append(
                    ScheduleChange(
                        line,
                        (CHANGED_BILL_DATES,),
                        SchedulePart(was, None, days_before),
                        SchedulePart(now, None, days_after),
                        *money,
                    )
                )
            continue
        if not {was, now} <= {LINE_PLANNED, LINE_FLEXIBLE}:
            continue
        before = SchedulePart(
            was,
            _how(was, described.get(line), days_before, line in view.once),
            days_before if was == LINE_PLANNED else (),
        )
        after = SchedulePart(
            now,
            _how(now, plan.patterns.get(line), days_after, line in plan.once),
            days_after if now == LINE_PLANNED else (),
        )
        if was == now == LINE_FLEXIBLE:
            continue  # a limit with no dates in both
        changed = []
        if was != now:
            changed.append(CHANGED_KIND)
        if before.how is not None and before.how != after.how:
            changed.append(CHANGED_FREQUENCY)
        if before.dates != after.dates:
            changed.append(CHANGED_DATES)
        if changed:
            found.append(ScheduleChange(line, tuple(changed), before, after, *money))
    return tuple(
        sorted(found, key=lambda c: (source_of(c.line) != "set_by_you", c.line))
    )


def _dates_from_today(
    db: Session,
    ctx: UserContext,
    year: int,
    month: int,
    view: "plan_queries.MonthPlan",
    kinds: Mapping[str, str],
    calendar_map,
    allocation: ProfileAllocation,
    replaces: Mapping[str, Tuple[str, ...]],
) -> Tuple[Dict[str, date], Dict[str, Tuple[date, ...]]]:
    """Schedules that begin today, part-way through the month: ``({line: the
    day it was first given its dates}, {line: its dates before today that
    nobody has spoken for})``.

    "Four times a month" said on the 22nd says nothing about the 4th, the
    12th and the 20th — whether the month's plan begins today too or has run
    since the 1st (owner brief 2026-12-22, §2). A line that already had
    purchase dates in the saved plan keeps its earlier day; a line with
    spending recorded this month before today has its answer in the records."""
    planned = {line for line, kind in kinds.items() if kind == LINE_PLANNED}
    since = {line: day for line, day in view.schedule_since.items() if line in planned}
    if (year, month) != (ctx.today.year, ctx.today.month):
        return since, {}
    first = month_days(year, month)[0]
    fresh = {line for line in planned if view.kinds.get(line) != LINE_PLANNED}
    if view.base and ctx.today > first:
        since.update({line: ctx.today for line in fresh})
    past: Dict[str, List[date]] = {}
    for (day, line), amount in sorted(_entries(calendar_map).items()):
        if line in fresh and amount and day < ctx.today:
            past.setdefault(line, []).append(day)
    if not past:
        return since, {}
    recorded = ledger.spend_by_day_and_category(
        db,
        ctx,
        first,
        ctx.today - timedelta(days=1),
        keyed=any(is_bill_key(line) for line in allocation.allocations),
        lines=line_map(set(allocation.allocations), replaces),
    )
    spent = {line for (_day, line), amount in recorded.items() if amount > ZERO}
    return since, {
        line: tuple(days) for line, days in past.items() if line not in spent
    }


OWN_LINES_NOTE = (
    "The plan saved for {month} kept the user's regular payments under their "
    "categories. Saving this preview gives each saved payment a line of its "
    "own (same amount, on its due dates): only an expense the user says paid "
    "it settles it — other spending in the same category no longer does."
)

LEGACY_LAYOUT_NOTE = (
    "No amount differs from the plan saved for {month}. That plan was laid out "
    "before MITA asked how the user spends, with an amount on its dates for "
    "every line; saving this preview keeps the amounts and dates only what has "
    "a date: saved payments on their due dates and lines the user buys on "
    "known days."
)


def _entries(calendar_map) -> Dict[Tuple[date, str], Decimal]:
    return {
        (date.fromisoformat(day), category): Decimal(str(amount))
        for day, categories in calendar_map.items()
        for category, amount in categories.items()
    }


def region_note(region: Optional[str]) -> str:
    """Which of MITA's own allocation rules the engine used — truthfully: a
    country without rules of its own uses the default ones."""
    if region in UNSTATED_REGIONS:
        return "No region is stated, so MITA's default allocation rules are used."
    if not has_region_rules(region):
        return (
            f"MITA has no allocation rules specific to {region}, so its default "
            "rules are used (MITA's own shares, not regional statistics)."
        )
    return (
        f"MITA's allocation rules for region {region} are used (MITA's own "
        "shares, not regional statistics)."
    )


def has_region_rules(region: Optional[str]) -> bool:
    """True when the engine has a profile of its own for ``region``
    (``app/config/country_profiles/<REGION>.yaml``; DEFAULT is not one)."""
    code = (region or "").strip().upper()
    if not code or code == "DEFAULT" or not all(c.isalnum() or c == "-" for c in code):
        return False
    return (PROFILE_DIR / f"{code}.yaml").is_file()

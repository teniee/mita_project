"""Spending windows: when a flexible budget's money could be spent, as
periods MITA proposes and the user can accept, change, reject or turn into a
limit with no dates (owner brief 2026-12-18, §7; rules in
docs/chatgpt-app/release-2.12/spending-periods.md).

A window is an interval of local dates holding a share of ONE line's money
— never a second amount: one line, one remainder. Windows only cut the
line's money in time. They are proposed only for an everyday line MITA has
no days for (``spending_rhythm``: nothing stated, no habit in the user's own
records); a line with stated days or a habit keeps its dated suggestions, a
reserve stays a reserve, and "no dates, only a limit" is respected.

What MITA proposes is a design choice by the kind of spending, said so
(``rationale_code``, ``source = mita_proposal``, ``confidence = low``), never
a statistic about the user or a norm: a staple bought again and again gets a
window a week (days 1-7, 8-14, 15-21, 22-end); spending that comes a few times
a month (eating out, outings) one window to the end of the month, which the
user can split; an occasional purchase (clothes) one longer period. The user
can change the number of windows, their dates and amounts.

Accounting, in integer cents (``split_amount_exactly`` /
``_allocate_cents``):

* each window keeps its share of the line's month (``original_allocation``);
  an expense counts once, in the window of its local date;
* spending in a window reduces that window (fuel 200.00 in four windows, 42.00
  spent in the first: 8.00 left in it, 150.00 in the others, 158.00 in all);
* a window that has ended keeps what was not spent in it as ``held`` — never
  assumed still on hand (a user who starts on the 18th may have spent it
  without recording it) and never pushed into the next window by itself;
* the month's last window is the exception (2.14.0): no later one is left to
  keep money for, so what the ended ones left is part of it (``carried``, asked
  about once). Until then a budget had two amounts for the same days: "86.30
  through Dec 31" in its window and 220.50 left through Dec 31 in the budget;
* spending beyond a window's share comes first out of that held money, then
  out of the open windows in proportion to their money; what is beyond the
  whole line is ``over_by``, shown apart;
* when the month has less to spend than the lines hold (``money``: the
  line's money after ``spending_rhythm.cap``), the open windows give way the
  same way and the difference is ``withheld``. ``because`` names what took it:
  another budget overspent, spending in no budget, the bills and savings, or
  an income that covers less. Until 2.13.2 it was called bills and savings
  whatever it was.

Per line: sum of ``available`` over open windows + ``held`` + ``withheld`` =
max(0, planned - spent). Pure and deterministic: no clock, no randomness, no
I/O; re-reading gives the same windows (their ids are digests of the line and
dates).
"""

from __future__ import annotations

import calendar
import hashlib
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from app.services.core.engine.calendar_engine import split_amount_exactly
from app.services.core.engine.spending_rhythm import (
    OCCASIONAL,
    RESERVE,
    ROUTINE,
    UNKNOWN,
    _allocate_cents,
)

ZERO = Decimal("0.00")
CENT = Decimal("0.01")

# Where a window's dates and amounts came from.
MITA_PROPOSAL = "mita_proposal"
USER_CHANGED = "user_changed"

# A window's state.
PROPOSED = "proposed"  # MITA proposes it; nothing was confirmed
ACCEPTED = "accepted"  # the user accepted MITA's proposal
CHANGED = "changed"  # the user's own dates or amounts
CLOSED = "closed"  # it ended before today
STATUSES = (PROPOSED, ACCEPTED, CHANGED, CLOSED)

# The user's answer for a line of a month (mcp_window_decisions.decision).
DECISION_ACCEPTED = "accepted"
DECISION_CHANGED = "changed"
DECISION_REJECTED = "rejected"
DECISION_LIMIT_ONLY = "limit_only"
DECISIONS = (
    DECISION_ACCEPTED,
    DECISION_CHANGED,
    DECISION_REJECTED,
    DECISION_LIMIT_ONLY,
)

# Why MITA proposes these windows (a design choice by the kind of spending,
# never a statistic about the user).
WEEKLY_STAPLE = "weekly_staple"  # bought again and again: a window a week
UNTIL_MONTH_END = "flexible_until_month_end"  # a few times a month
ONE_PERIOD = "occasional_one_period"  # an occasional purchase
USER_WINDOWS = "user_windows"  # the user's own windows
# a few times a month, paid twice a month: a period per paycheck, each
# lasting until the next one (2.12, owner brief 2026-12-19, §3)
UNTIL_NEXT_PAYDAY = "until_next_payday"
RATIONALES = (
    WEEKLY_STAPLE,
    UNTIL_MONTH_END,
    ONE_PERIOD,
    USER_WINDOWS,
    UNTIL_NEXT_PAYDAY,
)

# What made a window's money what it is.
LIMIT_SHARE = "line_share"  # its share of the line's month
LIMIT_SPENT = "spent_in_window"  # spending in it
LIMIT_EARLIER_OVERSPEND = "overspend_in_another_window"
# the month has less than the budgets hold (the safe-to-spend cap), because of
LIMIT_SAFE = "bills_and_savings_first"  # bills or savings that need more
LIMIT_SPENDING = "spending_elsewhere"  # a budget overspent, or no budget at all
LIMIT_INCOME = "income_does_not_cover"  # an income that covers less

# Occasional lines that are a single larger purchase, not an outing.
ONE_PERIOD_LINES = frozenset({"clothing"})

# A period of fewer days than this is nothing to plan by: it belongs to the
# one beside it.
MIN_PERIOD_DAYS = 4


@dataclass(frozen=True)
class WindowSpec:
    """A window's dates and, for the user's own windows, its amount."""

    start: date
    end: date
    amount: Optional[Decimal] = None


@dataclass(frozen=True)
class Window:
    line: str
    window_id: str
    start: date
    end: date
    original_allocation: Decimal
    spent: Decimal
    available: Decimal  # what is left in it now; 0.00 once it ended
    status: str
    source: str
    rationale_code: str
    limiting_factor: str
    # spending in it beyond its own share (shown apart, never hidden)
    over: Decimal = ZERO

    @property
    def active_on(self) -> Tuple[date, date]:
        return self.start, self.end

    def contains(self, day: date) -> bool:
        return self.start <= day <= self.end


@dataclass(frozen=True)
class LineWindows:
    line: str
    planned: Decimal
    spent: Decimal
    decision: Optional[str]  # the user's answer, if any
    rationale_code: Optional[str]
    windows: Tuple[Window, ...] = ()
    # money of windows that ended, not spent in them (never assumed on hand)
    held: Decimal = ZERO
    # the same money in the month's last window, where it is part of what is
    # left: no later window to keep it for (``held`` is 0.00 then)
    carried: Decimal = ZERO
    # what the month does not have for it (the safe-to-spend cap)
    withheld: Decimal = ZERO
    # spending beyond the whole line
    over_by: Decimal = ZERO
    # the user's answer no longer applies: their own windows no longer add up
    # to the line, or MITA's accepted periods changed (the plan or paydays)
    stale_decision: bool = False
    # spending recorded on the line before its first window (a plan begun
    # mid-month): it counts, out of the open windows
    spent_before: Decimal = ZERO

    @property
    def remaining(self) -> Decimal:
        return max(ZERO, self.planned - self.spent)

    @property
    def available(self) -> Decimal:
        return sum((w.available for w in self.windows), ZERO)

    def active(self, today: date) -> Optional[Window]:
        for w in self.windows:
            if w.contains(today):
                return w
        return None

    def next_after(self, today: date) -> Optional[Window]:
        ahead = [w for w in self.windows if w.start > today and w.available > ZERO]
        return ahead[0] if ahead else None


@dataclass(frozen=True)
class MonthWindows:
    year: int
    month: int
    lines: Tuple[LineWindows, ...] = ()
    # lines the user wants as a limit with no dates, or whose proposal they
    # rejected: shown, never proposed again this month
    limit_only: Tuple[str, ...] = ()
    rejected: Tuple[str, ...] = ()
    # the day MITA's proposals start (the plan's first day), None = the 1st
    start: Optional[date] = None

    @property
    def items(self) -> List[Window]:
        return [w for line in self.lines for w in line.windows]

    @property
    def available(self) -> Decimal:
        return sum((line.available for line in self.lines), ZERO)

    @property
    def held(self) -> Decimal:
        return sum((line.held for line in self.lines), ZERO)

    @property
    def carried(self) -> Decimal:
        return sum((line.carried for line in self.lines), ZERO)

    def on(self, day: date) -> List[Window]:
        return [w for w in self.items if w.contains(day)]


@dataclass(frozen=True)
class LineWindowInput:
    """What the windows need of one everyday line of a month."""

    line: str
    rhythm: str
    planned: Decimal
    # recorded spending on the line by local date
    spent_by_day: Mapping[date, Decimal] = field(default_factory=dict)
    # the line's money after the safe-to-spend cap (spending_rhythm.cap):
    # its held money there; None = no cap applies
    money: Optional[Decimal] = None
    # what took the difference (LIMIT_SAFE | LIMIT_SPENDING | LIMIT_INCOME)
    because: str = LIMIT_SAFE
    decision: Optional[str] = None
    # the user's own windows (decision 'changed'), or the periods exactly as
    # the user accepted them (decision 'accepted': dates and amounts)
    user_specs: Tuple[WindowSpec, ...] = ()
    # the days of the month the user's income arrives (stated; twice a month
    # splits a few-times-a-month line at its paydays)
    pay_days: Tuple[int, ...] = ()

    @property
    def spent(self) -> Decimal:
        return sum(self.spent_by_day.values(), ZERO)


def last_day(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def rationale_for(line: str, rhythm: str) -> Optional[str]:
    """MITA's proposal for a kind of spending; None = MITA proposes no
    windows (a reserve is held for when it is needed)."""
    if rhythm == RESERVE:
        return None
    if rhythm == ROUTINE:
        return WEEKLY_STAPLE
    if rhythm == OCCASIONAL and line in ONE_PERIOD_LINES:
        return ONE_PERIOD
    if rhythm in (OCCASIONAL, UNKNOWN):
        return UNTIL_MONTH_END
    return None


def pay_split(
    year: int, month: int, begin: date, pay_days: Sequence[int]
) -> List[date]:
    """The paydays after ``begin`` in the month (31 = the month's last day)
    that start a period: where one that must last until the next paycheck ends.
    A payday that would leave fewer than ``MIN_PERIOD_DAYS`` days before it or
    after it starts none. The commonest pay in the US is the 15th and the last
    day: until 2.13.2 December was cut into the 1st-14th, 15th-30th and the
    31st alone, so a third of the money was set aside for one day."""
    end = last_day(year, month)
    found = sorted(
        {date(year, month, min(day, end.day)) for day in pay_days if 1 <= day <= 31}
    )
    starts: List[date] = []
    since = begin
    for day in found:
        if (day - since).days < MIN_PERIOD_DAYS:
            continue
        if (end - day).days + 1 < MIN_PERIOD_DAYS:
            continue
        starts.append(day)
        since = day
    return starts


def rationale_with_paydays(
    rationale: Optional[str], year: int, month: int, begin: date, pay_days
) -> Optional[str]:
    """Spending a few times a month, for a user paid twice a month with a
    payday still ahead in the period: a period per paycheck instead of one
    to the month's end. Otherwise the kind of spending decides."""
    if rationale == UNTIL_MONTH_END and len(tuple(pay_days)) == 2:
        if pay_split(year, month, begin, pay_days):
            return UNTIL_NEXT_PAYDAY
    return rationale


def proposed_specs(
    rationale: str,
    year: int,
    month: int,
    start: Optional[date] = None,
    pay_days: Sequence[int] = (),
) -> List[WindowSpec]:
    """The dates MITA proposes, from ``start`` (the day the month's plan began;
    the 1st when None) to the month's end — never a period that ended before
    the plan existed (owner brief 2026-12-19, §3). Weekly: seven days at a
    time from the start, the last few days (fewer than four) joined to the
    week before — from the 1st: 1-7, 8-14, 15-21, 22 to the end (a month
    never has "four weeks" of 7 days); from the 18th of December: 18-24,
    25-31. One share per purchase cycle, never per day. Otherwise one window
    from the start to the month's end."""
    end = last_day(year, month)
    first = date(year, month, 1)
    begin = start if start is not None and first < start <= end else first
    if rationale == WEEKLY_STAPLE:
        specs: List[WindowSpec] = []
        day = begin
        while day <= end:
            stop = min(end, day + timedelta(days=6))
            specs.append(WindowSpec(day, stop))
            day = stop + timedelta(days=1)
        last_days = (specs[-1].end - specs[-1].start).days + 1
        if len(specs) > 1 and last_days < MIN_PERIOD_DAYS:
            last = specs.pop()
            specs[-1] = WindowSpec(specs[-1].start, last.end)
        return specs
    if rationale == UNTIL_NEXT_PAYDAY:
        specs = []
        day = begin
        for payday in pay_split(year, month, begin, pay_days):
            specs.append(WindowSpec(day, payday - timedelta(days=1)))
            day = payday
        specs.append(WindowSpec(day, end))
        return specs
    return [WindowSpec(begin, end)]


def window_id(year: int, month: int, line: str, spec: WindowSpec) -> str:
    raw = (
        f"{year:04d}-{month:02d}|{line}|{spec.start.isoformat()}|{spec.end.isoformat()}"
    )
    return "w_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def check_user_specs(
    specs: Sequence[WindowSpec], planned: Decimal, year: int, month: int
) -> Optional[str]:
    """Why the user's windows cannot hold this line's month, or None: inside
    the month, in order, not overlapping, every amount > 0 and all of them
    adding up to the line's planned amount exactly (one line, one remainder)."""
    if not specs:
        return "no windows"
    first, end = date(year, month, 1), last_day(year, month)
    previous: Optional[date] = None
    total = ZERO
    for spec in specs:
        if spec.start > spec.end:
            return "a window ends before it starts"
        if spec.start < first or spec.end > end:
            return "a window is outside the month"
        if previous is not None and spec.start <= previous:
            return "windows overlap or are out of order"
        if spec.amount is None or spec.amount <= ZERO:
            return "every window needs an amount above 0"
        previous = spec.end
        total += spec.amount
    if total != planned:
        return f"the windows add up to {total}, the line holds {planned}"
    return None


def _shares(specs: Sequence[WindowSpec], planned: Decimal) -> List[Decimal]:
    if all(s.amount is not None for s in specs):
        return [Decimal(s.amount).quantize(CENT) for s in specs]
    return [part.quantize(CENT) for part in split_amount_exactly(planned, len(specs))]


def _take(amounts: List[Decimal], need: Decimal) -> Tuple[List[Decimal], Decimal]:
    """Take ``need`` out of ``amounts`` in proportion to them, to the cent;
    returns what is left of each and what could not be taken."""
    have = sum(amounts, ZERO)
    if need <= ZERO or have <= ZERO:
        return amounts, max(ZERO, need)
    if need >= have:
        return [ZERO for _ in amounts], need - have
    keep = [part.quantize(CENT) for part in _allocate_cents(have - need, amounts)]
    return keep, ZERO


def line_windows(
    item: LineWindowInput,
    year: int,
    month: int,
    today: date,
    start: Optional[date] = None,
) -> Optional[LineWindows]:
    """One line's windows this month; None when it gets none (a reserve, a
    rejected proposal, a limit with no dates, an ended month). MITA's
    proposals start on ``start`` (the plan's first day); spending recorded
    before it still counts on the line, out of the open windows."""
    end = last_day(year, month)
    if end < today:
        return None
    if item.decision in (DECISION_REJECTED, DECISION_LIMIT_ONLY):
        return None
    stale = False
    specs: List[WindowSpec] = []
    rationale: Optional[str]
    if item.decision == DECISION_CHANGED and item.user_specs:
        if check_user_specs(item.user_specs, item.planned, year, month) is None:
            specs, rationale = list(item.user_specs), USER_WINDOWS
        else:
            stale = True  # an older plan: MITA proposes again, and says so
    if not specs:
        rationale = rationale_for(item.line, item.rhythm)
        if rationale is None:
            return None
        first = date(year, month, 1)
        begin = start if start is not None and start > first else first
        # A paycheck says when money for outings runs short. About a budget of
        # the user's own that MITA cannot place (car maintenance, home) it says
        # nothing: its limit stays one amount for the month.
        pay_days = item.pay_days if item.rhythm == OCCASIONAL else ()
        rationale = rationale_with_paydays(rationale, year, month, begin, pay_days)
        specs = proposed_specs(rationale, year, month, start, pay_days)
    if item.planned <= ZERO:
        return None
    shares = _shares(specs, item.planned)
    spent = [
        sum(
            (v for d, v in item.spent_by_day.items() if s.start <= d <= s.end),
            ZERO,
        )
        for s in specs
    ]
    # spending outside every window (a user's windows need not cover the
    # month) is spending on the line all the same: it comes out like an
    # overspend
    outside = item.spent - sum(spent, ZERO)
    is_open = [s.end >= today for s in specs]
    left = [max(ZERO, share - used) for share, used in zip(shares, spent)]
    over = [max(ZERO, used - share) for share, used in zip(shares, spent)]
    excess = sum(over, ZERO) + max(ZERO, outside)

    held = sum((left[i] for i in range(len(specs)) if not is_open[i]), ZERO)
    open_idx = [i for i in range(len(specs)) if is_open[i]]
    open_left = [left[i] for i in open_idx]
    factors = {
        i: (LIMIT_SPENT if spent[i] > ZERO else LIMIT_SHARE) for i in range(len(specs))
    }

    # spending beyond a window's share: out of the held money first, then the
    # open windows in proportion to their money
    taken_held = min(held, excess)
    held -= taken_held
    excess -= taken_held
    before = list(open_left)
    open_left, over_by = _take(open_left, excess)
    for i, was, now in zip(open_idx, before, open_left):
        if now < was:
            factors[i] = LIMIT_EARLIER_OVERSPEND

    # what the month does not have: the line's money after the cap
    withheld = ZERO
    if item.money is not None:
        have = held + sum(open_left, ZERO)
        cut = max(ZERO, have - max(ZERO, item.money))
        if cut > ZERO:
            from_held = min(held, cut)
            held -= from_held
            before = list(open_left)
            open_left, _rest = _take(open_left, cut - from_held)
            for i, was, now in zip(open_idx, before, open_left):
                if now < was:
                    factors[i] = item.because
            withheld = cut

    # the month's last window: nothing is kept apart any more
    carried = ZERO
    if held > ZERO and len(open_idx) == 1:
        last = specs[open_idx[0]]
        if last.start <= today and last.end == end:
            carried, held = held, ZERO
            open_left = [open_left[0] + carried]

    source = USER_CHANGED if rationale == USER_WINDOWS else MITA_PROPOSAL
    if rationale == USER_WINDOWS:
        status_open = CHANGED
    elif item.decision == DECISION_ACCEPTED:
        # An acceptance holds only for the periods the user accepted: MITA's
        # proposal regenerated with other dates or amounts (new paydays, a
        # new amount for the line) is MITA's again until the user says yes
        # (independent review 2026-12-21: two accepted $90 periods became
        # three $60 ones still marked accepted).
        now = [(spec.start, spec.end, share) for spec, share in zip(specs, shares)]
        then = [(spec.start, spec.end, spec.amount) for spec in item.user_specs]
        if now == then:
            status_open = ACCEPTED
        else:
            status_open = PROPOSED
            stale = True
    else:
        status_open = PROPOSED
    available = dict(zip(open_idx, open_left))
    windows = tuple(
        Window(
            line=item.line,
            window_id=window_id(year, month, item.line, spec),
            start=spec.start,
            end=spec.end,
            original_allocation=shares[i],
            spent=spent[i],
            available=available.get(i, ZERO),
            status=status_open if is_open[i] else CLOSED,
            source=source,
            rationale_code=rationale,
            limiting_factor=factors[i],
            over=over[i],
        )
        for i, spec in enumerate(specs)
    )
    return LineWindows(
        line=item.line,
        planned=item.planned,
        spent=item.spent,
        decision=item.decision,
        rationale_code=rationale,
        windows=windows,
        held=held,
        carried=carried,
        withheld=withheld,
        over_by=over_by,
        stale_decision=stale,
        spent_before=sum(
            (v for d, v in item.spent_by_day.items() if d < specs[0].start), ZERO
        ),
    )


def month_windows(
    items: Sequence[LineWindowInput],
    year: int,
    month: int,
    today: date,
    start: Optional[date] = None,
) -> MonthWindows:
    lines: List[LineWindows] = []
    limit_only: List[str] = []
    rejected: List[str] = []
    for item in items:
        if item.decision == DECISION_LIMIT_ONLY:
            limit_only.append(item.line)
            continue
        if item.decision == DECISION_REJECTED:
            rejected.append(item.line)
            continue
        found = line_windows(item, year, month, today, start)
        if found is not None and found.windows:
            lines.append(found)
    return MonthWindows(
        year=year,
        month=month,
        lines=tuple(lines),
        limit_only=tuple(sorted(limit_only)),
        rejected=tuple(sorted(rejected)),
        start=start,
    )


def decisions_by_line(
    rows: Sequence[Tuple[str, str, list]]
) -> Dict[str, Tuple[str, Tuple[WindowSpec, ...]]]:
    """Stored decisions ``(line, decision, windows JSON)`` as the engine reads
    them; a malformed stored window is dropped (MITA proposes again)."""
    out: Dict[str, Tuple[str, Tuple[WindowSpec, ...]]] = {}
    for line, decision, raw in rows:
        specs: List[WindowSpec] = []
        for item in raw or []:
            try:
                specs.append(
                    WindowSpec(
                        date.fromisoformat(item["start"]),
                        date.fromisoformat(item["end"]),
                        Decimal(str(item["amount"])).quantize(CENT),
                    )
                )
            except (KeyError, TypeError, ValueError, ArithmeticError):
                specs = []
                break
        out[line] = (decision, tuple(specs))
    return out


__all__ = [
    "ACCEPTED",
    "CHANGED",
    "CLOSED",
    "DECISIONS",
    "DECISION_ACCEPTED",
    "DECISION_CHANGED",
    "DECISION_LIMIT_ONLY",
    "DECISION_REJECTED",
    "LineWindowInput",
    "LineWindows",
    "MITA_PROPOSAL",
    "MonthWindows",
    "PROPOSED",
    "RATIONALES",
    "STATUSES",
    "USER_CHANGED",
    "Window",
    "WindowSpec",
    "check_user_specs",
    "decisions_by_line",
    "line_windows",
    "month_windows",
    "proposed_specs",
    "rationale_for",
    "window_id",
]

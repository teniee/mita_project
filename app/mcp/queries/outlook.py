"""What matters on the calendar's first screen: what each budget still has and
why it is worth a look now (``highlights``), and what is coming (``ahead``).

The calendar review of 2026-12-25: the calendar was a grid of empty dates
with the useful part three screens below it. A person who opens it wants to
know in five seconds how much is left, on what, and what comes next. Both
answers are read here from the same calendar month every other surface shows;
nothing is a figure of its own, and nothing is invented to fill a date:

* one row per budget, never two amounts: what can still be spent on it
  (``CalendarLine.can_spend``), or what is dated today;
* a row says why it is there only from evidence: a day the person named, their
  own habit, a period, a purchase planned for a date that passed with nothing
  recorded, or money that goes faster than the plan's own days
  (``runs_out_early``: enough of the plan's days gone, ``plan.MIN_PACE_DAYS``,
  and ``MIN_PURCHASE_DAYS`` days with spending - one big shop on the first day
  is no pace);
* at most ONE question, and only when the answer changes much: whether the
  purchases dated before the plan began were made (money is kept for them),
  else about the largest budget with no date, when it holds at least
  ``WORTH_ASKING`` of what is left;
* an even share of what is left is arithmetic and only given beside the
  averages the person asked for, never as what to spend.

Pure: the calendar month in, plain values out; no clock, no database.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional, Sequence, Tuple

from app.mcp.categories import label as category_label
from app.mcp.today_words import (
    BeforeStart,
    before_start,
    is_rest_of_month,
    period_kind,
    say_day,
    say_days,
    say_money,
)
from app.services.core.engine.budget_forecast_engine import RISK_PACE_RATIO
from app.services.core.engine.spending_rhythm import (
    HELD_BEFORE_START,
    HELD_NO_CADENCE,
    HELD_NO_OCCASION_LEFT,
    HELD_RESERVE,
    HISTORY,
    PROPOSED,
    ROUTINE,
    STATED,
)
from app.services.core.engine.spending_windows import CLOSED

ZERO = Decimal("0.00")
CENT = Decimal("0.01")

# Why a budget is on the first screen, in the order it is shown there.
TODAY = "today"  # money dated today
NOT_RECORDED = "not_recorded"  # planned for a date that passed, nothing recorded
RUNS_OUT = "runs_out_early"  # goes faster than the plan's own days
PERIOD = "period"  # a period open now
NEXT = "next_purchase"  # its next date is ahead
LEFT = "left"  # left for the rest of the month, on no date
RESERVE = "reserve"  # kept for when it is needed
USED_UP = "used_up"  # nothing left
OVER = "over"  # more spent than its limit
KINDS = (
    TODAY,
    NOT_RECORDED,
    RUNS_OUT,
    PERIOD,
    NEXT,
    LEFT,
    RESERVE,
    USED_UP,
    OVER,
)

MIN_PURCHASE_DAYS = 2
WORTH_ASKING = Decimal("0.25")
MIN_DAYS_TO_ASK = 3

WHY_DATED = {
    STATED: "a day you named",
    PROPOSED: "a date MITA proposes",
    HISTORY: "from your own records",
}


@dataclass(frozen=True)
class Highlight:
    """One budget on the first screen."""

    kind: str
    line: str
    amount: Decimal  # what can still be spent on it, or is dated for ``day``
    when: str  # what the amount is for: "left", "today", "through Dec 14"
    limit: Decimal
    spent: Decimal
    detail: str  # why it is here, in a few words
    until: Optional[date] = None
    day: Optional[date] = None
    over: Decimal = ZERO
    # what ``detail`` rests on when it is a pace: how much went in how many days
    pace: Optional[str] = None
    question: Optional[str] = None


@dataclass(frozen=True)
class Event:
    """Something the person knows of on a date: never an invented purchase."""

    day: date
    kind: str  # bill | purchase | payday
    name: str
    amount: Optional[Decimal] = None
    line: Optional[str] = None
    state: Optional[str] = None  # a bill's state, or why a purchase is dated
    more: int = 0  # its further dates in the same month
    ref: Optional[str] = None  # the saved payment a bill is an occurrence of


@dataclass(frozen=True)
class Ahead:
    today: Tuple[Event, ...]
    tomorrow: Tuple[Event, ...]
    # after tomorrow, the nearest first; a payment and a budget's purchases
    # once each, on their nearest date
    later: Tuple[Event, ...]
    week_ends: date
    week_days: int
    week_bills: Decimal
    # planned purchases only: a likely one, from the person's own records, is
    # money of a flexible budget and is in ``week_even_share`` already
    week_purchases: Decimal
    # what the flexible budgets have, spread evenly, up to ``week_ends``
    week_even_share: Optional[Decimal]
    spent_today: Decimal  # on everyday things
    left_before_today: Optional[Decimal]
    left_now: Optional[Decimal]


def _weekday(day: date) -> str:
    return f"{day:%a}, {say_day(day)}"


def _percent(spent: Decimal, limit: Decimal) -> int:
    return int((spent * 100 / limit).quantize(Decimal("1"), ROUND_HALF_UP))


def runs_out_on(cal, line) -> Optional[date]:
    """The day a flexible budget is used up at the pace it is spent at, when
    that is before the month ends and there is enough to tell a pace by."""
    if line.spending_type != "flexible" or line.can_spend <= ZERO:
        return None
    if line.pace_ratio is None or line.pace_ratio < RISK_PACE_RATIO:
        return None
    if cal.position != "current" or line.days_until_exhausted is None:
        return None  # nothing spent yet, or too early to speak of a pace
    bought = {day.day for day in cal.days for x in day.lines
              if x.line == line.key and x.spent > ZERO}  # fmt: skip
    if len(bought) < MIN_PURCHASE_DAYS:
        return None
    gone = cal.today + timedelta(days=line.days_until_exhausted)
    return gone if gone < cal.days[-1].day else None


def _more(count: int) -> str:
    return f", {count} more ahead" if count else ""


def _spent_words(spent: Decimal, limit: Decimal, currency: str) -> str:
    if spent <= ZERO:
        return f"nothing of {say_money(limit, currency)} spent yet"
    return f"{say_money(spent, currency)} of {say_money(limit, currency)} spent"


def _pace_words(cal, line, gone: date) -> Tuple[str, str]:
    """When it is used up at this pace, and the pace itself."""
    since = cal.plan_started or cal.days[0].day
    if any(
        x.line == line.key and x.spent > ZERO and day.day < since
        for day in cal.days
        for x in day.lines
    ):
        since = cal.days[0].day
    days = (cal.today - since).days + 1
    total = (cal.days[-1].day - since).days + 1
    used = _percent(line.spent, line.limit or line.planned)
    when = "today" if gone == cal.today else f"by {say_day(gone)}"
    return f"on pace to run out {when}", f"{used}% used in {days} of {total} days"


def highlights(cal, currency: str) -> List[Highlight]:
    """Every everyday budget once, the most useful to look at now first; empty
    without a plan and for a month that has ended."""
    if not cal.plan_generated or cal.position == "past" or cal.suggestions is None:
        return []
    first, last = cal.days[0].day, cal.days[-1].day
    begin = max(cal.today, first)
    found = {x.line: x for x in cal.suggestions.lines}
    windows = {x.line: x for x in cal.windows.lines} if cal.windows else {}
    decided = (
        set(cal.windows.limit_only) | set(cal.windows.rejected)
        if cal.windows
        else set()
    )
    rows: List[Highlight] = []
    for line in cal.lines:
        if line.group != "everyday" or line.spending_type == "unplanned":
            continue
        if line.planned <= ZERO and line.limit <= ZERO:
            continue
        limit = line.limit or line.planned
        base = Highlight(LEFT, line.key, line.can_spend, "left", limit, line.spent, "")
        over = max(ZERO, line.spent - limit)
        if line.can_spend <= ZERO:
            rows.append(
                replace(
                    base,
                    kind=OVER if over > ZERO else USED_UP,
                    amount=ZERO,
                    over=over,
                    detail=(
                        f"{say_money(over, currency)} over its "
                        f"{say_money(limit, currency)} limit"
                        if over > ZERO
                        else (
                            f"all of {say_money(limit, currency)} is used"
                            if line.spent >= limit
                            else "used up by other spending"
                        )
                    ),
                )
            )
            continue
        said = found.get(line.key)
        dated = said.opportunities if said is not None else ()
        here = [o for o in dated if o.day == cal.today]
        if here and cal.position == "current":
            more = len(dated) - len(here)
            rows.append(
                replace(
                    base,
                    kind=TODAY,
                    amount=sum((o.amount for o in here), ZERO),
                    when="today",
                    day=cal.today,
                    until=cal.today,
                    detail=WHY_DATED[here[0].source] + _more(more),
                )
            )
            continue
        missed = _missed(cal, line, said)
        if missed is not None:
            when = _weekday(missed)
            rows.append(
                replace(
                    base,
                    kind=NOT_RECORDED,
                    day=missed,
                    detail=f"planned for {when}, nothing recorded yet",
                    question=(
                        f"Did you buy {category_label(line.key)} on {say_day(missed)}, "
                        "or is it still ahead?"
                    ),
                )
            )
            continue
        periods = windows.get(line.key)
        period = periods.active(begin) if periods is not None else None
        if period is not None and is_rest_of_month(period, periods):
            period = None
        elif period is None and periods is not None and cal.position == "current":
            # the user's own dates, with days between them that have no period
            following = periods.next_after(begin)
            if following is not None:
                rows.append(
                    replace(
                        base,
                        kind=NEXT,
                        amount=following.available,
                        when=f"from {say_day(following.start)}",
                        day=following.start,
                        until=following.end,
                        detail="your own split, no period today",
                    )
                )
                continue
        gone = runs_out_on(cal, line)
        words, pace = _pace_words(cal, line, gone) if gone is not None else ("", None)
        if period is not None:
            # a budget divided in time has the money of the period it is in;
            # what comes after is said beside it, never added to it
            later = [
                w for w in periods.windows if w.start > begin and w.status != CLOSED
            ]
            following = (
                f"then {say_money(later[0].available, currency)} "
                f"from {say_day(later[0].start)}"
                if later
                else ""
            )
            whose = {"kept": "the split you kept", "own": "your own split"}.get(
                period_kind(period), "" if following else "MITA's split"
            )
            rows.append(
                replace(
                    base,
                    kind=RUNS_OUT if gone is not None else PERIOD,
                    amount=period.available,
                    when=f"through {say_day(period.end)}",
                    until=period.end,
                    day=gone,
                    detail=", ".join(x for x in (whose, following) if x),
                    pace=pace,
                )
            )
            continue
        if gone is not None:
            rows.append(
                replace(
                    base,
                    kind=RUNS_OUT,
                    until=last,
                    day=gone,
                    detail=words,
                    pace=pace,
                )
            )
            continue
        if dated:
            nearest = dated[0]
            rows.append(
                replace(
                    base,
                    kind=NEXT,
                    amount=nearest.amount,
                    when=_weekday(nearest.day),
                    day=nearest.day,
                    until=nearest.day,
                    detail=WHY_DATED[nearest.source] + _more(len(dated) - 1),
                )
            )
            continue
        if said is not None and said.held_reason == HELD_RESERVE:
            rows.append(
                replace(
                    base, kind=RESERVE, until=last, detail="kept for when you need it"
                )
            )
            continue
        rows.append(
            replace(
                base,
                until=last,
                detail=_spent_words(line.spent, limit, currency),
            )
        )
    rows.sort(key=lambda h: _order(h, last))
    asked = _worth_asking(cal, rows, found, decided, currency)
    if asked is not None:
        rows = [replace(h, question=asked[1]) if h is asked[0] else h for h in rows]
    return rows


def _order(h: Highlight, last: date):
    """Today first, then what needs a look, then the nearest date, then the
    largest amount; what is used up last."""
    near = h.day or h.until or last
    return (
        KINDS.index(h.kind),
        near if h.kind in (PERIOD, NEXT) else last,
        -h.amount,
        h.line,
    )


def _missed(cal, line, said) -> Optional[date]:
    """The latest purchase date that passed with nothing paid on it, when no
    other date of the line is ahead: MITA does not know whether it was made."""
    if line.spending_type != "planned" or cal.position != "current":
        return None
    if said is None or said.held_reason not in (
        HELD_NO_OCCASION_LEFT,
        HELD_BEFORE_START,
    ):
        return None
    if said.opportunities:
        return None
    begun = cal.line_started(line.key)
    open_dates = [
        p.day
        for p in line.purchases
        if p.day < cal.today and p.paid <= ZERO and (begun is None or p.day >= begun)
    ]
    return open_dates[-1] if open_dates else None


def _made_before_start(cal, kept: BeforeStart, currency: str) -> str:
    """The short question about purchase dates from before the plan began."""
    one = len(kept.days) == 1
    since = (
        "this plan began" if kept.start == cal.plan_started else "you named its days"
    )
    return (
        f"{category_label(kept.line)}: {'was the purchase' if one else 'were the purchases'}"
        f" of {say_days(list(kept.days))} made, before {since}? "
        f"{say_money(kept.held, currency)} is kept for {'it' if one else 'them'}."
    )


def _worth_asking(
    cal,
    rows: Sequence[Highlight],
    found: Dict[str, object],
    decided,
    currency: str,
) -> Optional[Tuple[Highlight, str]]:
    """The one budget to ask about. First a budget that keeps money for
    purchase dates from before the plan began: only the person knows whether
    those were made. Then the largest with no date, when the answer changes
    what MITA can say about a good part of what is left."""
    if any(h.question for h in rows) or cal.position != "current":
        return None
    shown = {h.line: h for h in rows}
    kept = [k for k in before_start(cal) if k.line in shown]
    if kept:
        most = max(kept, key=lambda k: (k.held, k.line))
        return shown[most.line], _made_before_start(cal, most, currency)
    left = sum((line.can_spend for line in cal.lines if line.money is not None), ZERO)
    if left <= ZERO or cal.days_left < MIN_DAYS_TO_ASK:
        return None
    undated = [
        h
        for h in rows
        if h.kind in (LEFT, RUNS_OUT)
        and h.line not in decided
        and getattr(found.get(h.line), "held_reason", None) == HELD_NO_CADENCE
    ]
    if not undated:
        return None
    largest = max(undated, key=lambda h: (h.amount, h.line))
    if largest.amount < WORTH_ASKING * left:
        return None
    name = category_label(largest.line)
    rhythm = getattr(found[largest.line], "rhythm", None)
    if rhythm == ROUTINE:
        return largest, f"On which days do you usually buy {name.lower()}?"
    return largest, f"{name}: one purchase or several, and on which days?"


# --- what is coming -----------------------------------------------------------


def paydays_in(cal) -> List[date]:
    """The paydays the person named in the month the calendar shows."""
    last = cal.days[-1].day
    return sorted({last.replace(day=min(d, last.day)) for d in cal.paydays if d >= 1})


def paydays(cal) -> List[date]:
    """The stated paydays from tomorrow to the end of next month (31 = the
    month's last day); none for an income with no days on file."""
    found: List[date] = []
    year, month = cal.today.year, cal.today.month
    for _ in range(2):
        following = date(year + (month == 12), month % 12 + 1, 1)
        last = (following - timedelta(days=1)).day
        found += [date(year, month, min(day, last)) for day in cal.paydays if day >= 1]
        year, month = following.year, following.month
    return sorted({day for day in found if day > cal.today})


def _bill_event(bill) -> Event:
    o = bill.occurrence
    return Event(
        o.day,
        "bill",
        o.merchant or category_label(o.category),
        bill.outstanding,
        bill.line,
        bill.state,
        ref=str(o.obligation_id),
    )


def _what(e: Event) -> Tuple[str, Optional[str]]:
    """The payment or the budget an event belongs to."""
    return e.kind, e.ref or e.line


def _with_more(events: Sequence[Event]) -> List[Event]:
    """Each with how many further dates it has in the same month."""
    dates: Dict[object, List[date]] = defaultdict(list)
    for e in events:
        dates[_what(e)].append(e.day)
    return [
        replace(
            e,
            more=sum(
                1
                for day in dates[_what(e)]
                if day > e.day and (day.year, day.month) == (e.day.year, e.day.month)
            ),
        )
        for e in events
    ]


def _once(events: Sequence[Event], before: Sequence[Event]) -> List[Event]:
    """Every purchase and every payment once, on its nearest date: a coffee on
    each working day is one row with how many follow, not twenty; next month's
    rent is not listed behind the one due ``before`` it, paid late or not."""
    nearest = {_what(e): e.day.month for e in before if e.kind == "bill"}
    seen = set()
    rows: List[Event] = []
    for e in events:
        what = _what(e)
        if what in seen or nearest.get(what, e.day.month) != e.day.month:
            continue
        seen.add(what)
        rows.append(e)
    return rows


def ahead(cal) -> Optional[Ahead]:
    """What the person knows is coming from today: bills not paid yet, purchases
    with a date, paydays. None for another month than today's."""
    if cal.position != "current":
        return None
    unpaid = [
        _bill_event(b)
        for b in tuple(cal.bills) + tuple(cal.following_bills)
        if b.outstanding > ZERO
    ]
    overdue = [e for e in unpaid if e.day < cal.today]
    events = [e for e in unpaid if e.day >= cal.today]
    if cal.suggestions is not None:
        events += [
            Event(o.day, "purchase", category_label(o.line), o.amount, o.line, o.source)
            for items in cal.suggestions.days.values()
            for o in items
        ]
    events += [Event(day, "payday", "Payday") for day in paydays(cal)[:1]]
    order = {"bill": 0, "purchase": 1, "payday": 2}
    events.sort(key=lambda e: (e.day, order[e.kind], -(e.amount or ZERO), e.name))
    events = _with_more(events)
    tomorrow = cal.today + timedelta(days=1)
    last = cal.days[-1].day
    # the week as people say it: through Sunday; on a Sunday, the next one
    to_sunday = 6 - cal.today.weekday() or 7
    week_ends = min(last, cal.today + timedelta(days=to_sunday))
    week_days = (week_ends - cal.today).days + 1
    # each amount once: a flexible budget's money is in the even share below
    flexible = {line.key for line in cal.flexible_lines}
    in_week = [e for e in events if e.day <= week_ends and e.line not in flexible]

    def total(kind: str) -> Decimal:
        return sum((e.amount or ZERO for e in in_week if e.kind == kind), ZERO)

    even = None
    if cal.flexible_lines and cal.days_left > 0:
        even = (cal.flexible_left * week_days / cal.days_left).quantize(
            CENT, ROUND_HALF_UP
        )
    today = next(d for d in cal.days if d.day == cal.today)
    left = cal.forecast.left_to_spend if cal.forecast is not None else None
    return Ahead(
        today=tuple(e for e in events if e.day == cal.today),
        tomorrow=tuple(e for e in events if e.day == tomorrow),
        later=tuple(
            _once(
                [e for e in events if e.day > tomorrow],
                overdue + [e for e in events if e.day <= tomorrow],
            )
        ),
        week_ends=week_ends,
        week_days=week_days,
        week_bills=total("bill"),
        week_purchases=total("purchase"),
        week_even_share=even,
        spent_today=today.spent_everyday,
        left_before_today=left + today.spent_everyday if left is not None else None,
        left_now=left,
    )


__all__ = [
    "Ahead",
    "Event",
    "Highlight",
    "KINDS",
    "ahead",
    "highlights",
    "paydays",
    "paydays_in",
    "runs_out_on",
]

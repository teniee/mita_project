"""How a budget line's money is usually spent, and the spending opportunities
that follow from it: MITA's one scheduler (owner brief 2026-12-01; rules in
docs/chatgpt-app/economic-personalization.md §6).

A monthly amount is not a daily allowance. Each line has a **rhythm** — what
kind of spending it is — and, when MITA has evidence, a **cadence** — how
often and on which days the user spends on it. Evidence, first wins:

1. **stated** — the user named the days ("groceries every Sunday", "fuel
   every Saturday"): the line is planned (2.7.0) and its purchases are on
   those dates; or a frequency without a day ("about once a week"), whose
   dates MITA proposes and says so (``proposed``);
2. **history** — the user's own recorded spending on the line in complete
   months: in at least ``MIN_HISTORY_MONTHS`` of up to three complete months,
   how many days a month they spent on it and on which weekdays;
3. **none** — MITA holds the money for the line with no date and asks.

There is no third source: no official statistic gives purchase frequency by
category, weekday or income, and MITA never invents one (the legacy
``calendar_engine`` clusters and ``dynamic_threshold_service`` weekday tables
did). An income class changes amounts, never dates.

From the cadence, the line's **opportunities** from today: what is left of
the line (planned − spent, never below 0) split exactly to the cent over the
occasions still ahead. A purchase of the plan never gets more than it was
planned at: what the dates that passed did not use stays the line's money with
no date (``LineSuggestions.not_used``) — a coffee planned at 1.50 was suggested
at 2.14 once a few days had passed without one (found 2026-12-25), and nobody
pays more for the next one because of those. They are suggestions — never
stored, never an expense,
never a confirmed purchase — and they are re-derived on every read, so an
expense recorded today changes the ones after it at once. A line with no
occasion ahead, or a ``reserve`` line without evidence, holds its money with
no date. Across lines the opportunities never add up to more than what is
safe to spend (``cap``): unpaid bills and savings come first.

Pure and deterministic: integer cents (``split_amount_exactly``), real
calendar dates, no clock, no randomness.
"""

from __future__ import annotations

import calendar
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from app.services.core.engine.available_money import allocate_cents as _allocate_cents
from app.services.core.engine.available_money import share_out
from app.services.core.engine.calendar_engine import split_amount_exactly

ZERO = Decimal("0.00")
CENT = Decimal("0.01")

# What kind of spending a line is (the owner's brief, §5): it decides what
# MITA says and asks when there is no cadence, never a date by itself.
ROUTINE = "routine"  # bought again and again: groceries, fuel, transport, coffee
OCCASIONAL = "occasional"  # a few occasions a month: eating out, outings, clothes
RESERVE = "reserve"  # irregular or episodic: medical, travel — held, not dated
UNKNOWN = "unknown"  # a line of the user's own MITA cannot place
RHYTHMS: Dict[str, str] = {
    "groceries": ROUTINE,
    "coffee": ROUTINE,
    "transport public": ROUTINE,
    "transport gas": ROUTINE,
    "dining out": OCCASIONAL,
    "entertainment events": OCCASIONAL,
    "hobbies": OCCASIONAL,
    "clothing": OCCASIONAL,
    "out of pocket medical": RESERVE,
    "insurance medical": RESERVE,
    "flights": RESERVE,
}

# Where a line's cadence came from.
STATED = "stated"  # days the user named
PROPOSED = "proposed"  # a frequency the user stated, on dates MITA proposed
HISTORY = "history"  # the user's own recorded spending
NONE = "none"

# History is a habit only when it repeats: spending on the line in at least
# this many complete months (of the up to three MITA reads).
MIN_HISTORY_MONTHS = 2
# Purchase days a month a line needs in EVERY month read to be a habit: one
# entry a month is as likely a partial record as a habit (stated wherever
# history is named: "at least two purchase days in each of at least two
# fully recorded months").
MIN_DAYS_A_MONTH = 2
HISTORY_MONTHS = 3

# Why money of a line has no date.
HELD_RESERVE = "reserve"  # irregular spending, held for when it is needed
HELD_NO_CADENCE = "no_cadence"  # MITA does not know how often: it asks
HELD_NO_OCCASION_LEFT = "no_occasion_left"  # the line's days this month passed
HELD_OVER_SAFE = "over_safe_to_spend"  # bills and savings need it first
# its purchase dates that passed used less than they were planned at, or
# nothing: the line's money, for any day, never moved onto the next ones
HELD_NOT_USED = "not_used"
# a plan begun mid-month: purchase dates before it with nothing recorded
# before it — made or skipped, MITA does not know: held, asked once
HELD_BEFORE_START = "before_plan_start"


def rhythm_of(line: str, replaces: Sequence[str] = ()) -> str:
    """A MITA line's rhythm; a line of the user's own takes the rhythm of the
    MITA line it replaces (one only — two different ones say nothing)."""
    if line in RHYTHMS:
        return RHYTHMS[line]
    found = {RHYTHMS[code] for code in replaces if code in RHYTHMS}
    return found.pop() if len(found) == 1 else UNKNOWN


@dataclass(frozen=True)
class Cadence:
    source: str  # stated | proposed | history | none
    occasions_per_month: Optional[int] = None
    weekdays: Tuple[int, ...] = ()  # the weekdays its occasions fall on (0 = Mon)
    # history only: purchase days per weekday over the months used
    weekday_counts: Tuple[int, ...] = ()
    months_used: int = 0
    months_with_spending: int = 0


NO_CADENCE = Cadence(NONE)


def history_cadence(
    purchase_days: Iterable[date], months: Sequence[Tuple[int, int]]
) -> Cadence:
    """The cadence the user's own spending on a line shows: ``purchase_days``
    are the local days with spending on it within ``months`` (complete
    months, oldest first). A habit only when it repeats in EVERY month read
    and at least ``MIN_HISTORY_MONTHS`` were read; else ``none``."""
    months = list(months)
    inside = sorted({d for d in purchase_days if (d.year, d.month) in set(months)})
    with_spending = len({(d.year, d.month) for d in inside})
    if not is_habit(inside, months):
        return Cadence(
            NONE, months_used=len(months), months_with_spending=with_spending
        )
    counts = [0] * 7
    for d in inside:
        counts[d.weekday()] += 1
    per_month = (Decimal(len(inside)) / Decimal(len(months))).quantize(
        Decimal("1"), ROUND_HALF_UP
    )
    return Cadence(
        HISTORY,
        occasions_per_month=max(1, int(per_month)),
        weekdays=tuple(d for d in range(7) if counts[d] > 0),
        weekday_counts=tuple(counts),
        months_used=len(months),
        months_with_spending=with_spending,
    )


def is_habit(purchase_days: Iterable[date], months: Sequence[Tuple[int, int]]) -> bool:
    """History is a habit — enough to set an amount or a cadence — when at
    least ``MIN_HISTORY_MONTHS`` fully recorded months were read and the user
    bought on the line on at least ``MIN_DAYS_A_MONTH`` days in EVERY one of
    them. Independent review 2026-12-02: two €5 grocery entries, one a month,
    set a €5.00 line above the €164 statistic, and spending in two of three
    months made a habit of a stray month. Below it the next evidence applies
    and MITA asks. ``purchase_days``: local days with spending on the line."""
    months = list(months)
    if len(months) < MIN_HISTORY_MONTHS:
        return False
    per_month = Counter((d.year, d.month) for d in set(purchase_days))
    return all(per_month.get(m, 0) >= MIN_DAYS_A_MONTH for m in months)


def first_full_month(first_recorded: date) -> Tuple[int, int]:
    """The first month the user recorded from its first day: the month of the
    first expense when it was on the 1st, else the next one. A month begun
    part-way is not a complete record (it would read low)."""
    if first_recorded.day == 1:
        return first_recorded.year, first_recorded.month
    index = first_recorded.year * 12 + first_recorded.month
    return index // 12, index % 12 + 1


def complete_months_before(
    today: date,
    first_recorded: Optional[date],
    count: int = HISTORY_MONTHS,
    target: Optional[Tuple[int, int]] = None,
) -> List[Tuple[int, int]]:
    """The ``count`` months before ``target`` (today's month when not given)
    that are complete — before today's month — and not before the month of
    the first recorded expense, oldest first. The preview's own history
    window (``budget_draft.history_before``): a plan for next month reads the
    months before it that have ended, so the same line never shows two
    different averages."""
    if first_recorded is None:
        return []
    first = first_full_month(first_recorded)
    year, month = target if target is not None else (today.year, today.month)
    index = year * 12 + month - 1
    found: List[Tuple[int, int]] = []
    for back in range(count, 0, -1):
        y, m = divmod(index - back, 12)
        found_month = (y, m + 1)
        if first <= found_month < (today.year, today.month):
            found.append(found_month)
    return found


def _month_days(year: int, month: int) -> List[date]:
    last = calendar.monthrange(year, month)[1]
    return [date(year, month, day) for day in range(1, last + 1)]


def _spaced(candidates: Sequence[date], count: int) -> List[date]:
    """``count`` dates spread evenly over ``candidates`` (centered)."""
    if count >= len(candidates):
        return list(candidates)
    size = len(candidates)
    return [candidates[((2 * i + 1) * size) // (2 * count)] for i in range(count)]


def history_dates(year: int, month: int, cadence: Cadence) -> List[date]:
    """The month's occasions from a history cadence: its occasions shared
    between weekdays in proportion to the user's purchase days on each
    (largest remainder, ties to the busier weekday, then the earlier one),
    each weekday's spread over that weekday's dates of the month."""
    n = cadence.occasions_per_month or 0
    counts = cadence.weekday_counts
    if n <= 0 or not counts or sum(counts) == 0:
        return []
    days = _month_days(year, month)
    by_weekday = {w: [d for d in days if d.weekday() == w] for w in range(7)}
    total = Decimal(sum(counts))
    quotas = {w: Decimal(n) * counts[w] / total for w in range(7)}
    share = {w: min(int(quotas[w]), len(by_weekday[w])) for w in range(7)}
    order = sorted(
        range(7), key=lambda w: (-(quotas[w] - int(quotas[w])), -counts[w], w)
    )
    # the rest to the largest remainders, then to the busiest weekdays with room
    for w in order + sorted(range(7), key=lambda w: (-counts[w], w)):
        if sum(share.values()) >= n:
            break
        if counts[w] > 0 and share[w] < len(by_weekday[w]):
            share[w] += 1
    picked: List[date] = []
    for w in range(7):
        picked += _spaced(by_weekday[w], share[w])
    return sorted(picked)


@dataclass(frozen=True)
class Opportunity:
    """A suggestion, never a purchase or an expense: an amount of a line's
    remaining money on one of its occasions."""

    day: date
    line: str
    amount: Decimal
    source: str  # stated | proposed | history


@dataclass(frozen=True)
class LineSuggestions:
    line: str
    rhythm: str
    cadence: Cadence
    planned: Decimal
    spent: Decimal
    opportunities: Tuple[Opportunity, ...] = ()
    # what is left of the line with no date, and why
    held: Decimal = ZERO
    held_reason: Optional[str] = None
    # of ``held``: what the line's purchase dates that passed did not use
    not_used: Decimal = ZERO
    # what the cap left out because bills and savings need it first
    withheld: Decimal = ZERO

    @property
    def remaining(self) -> Decimal:
        return max(ZERO, self.planned - self.spent)

    @property
    def occasions_left(self) -> int:
        return len(self.opportunities)

    @property
    def per_occasion(self) -> Optional[Decimal]:
        if not self.opportunities:
            return None
        total = sum((o.amount for o in self.opportunities), ZERO)
        return (total / len(self.opportunities)).quantize(CENT, ROUND_HALF_UP)


@dataclass(frozen=True)
class MonthSuggestions:
    lines: Tuple[LineSuggestions, ...]
    limit: Optional[Decimal]  # what is safe to spend, when known
    capped: bool = False

    @property
    def total(self) -> Decimal:
        return sum((o.amount for line in self.lines for o in line.opportunities), ZERO)

    @property
    def held(self) -> Decimal:
        return sum((line.held for line in self.lines), ZERO)

    def on(self, day: date) -> Tuple[Opportunity, ...]:
        return tuple(
            o for line in self.lines for o in line.opportunities if o.day == day
        )

    @property
    def days(self) -> Dict[date, Tuple[Opportunity, ...]]:
        found: Dict[date, List[Opportunity]] = defaultdict(list)
        for line in self.lines:
            for o in line.opportunities:
                found[o.day].append(o)
        return {
            day: tuple(sorted(items, key=lambda o: (-o.amount, o.line)))
            for day, items in sorted(found.items())
        }


@dataclass(frozen=True)
class LineInput:
    """What the scheduler needs of one everyday line of a month."""

    line: str
    planned: Decimal  # the line's plan for the month (its stored rows)
    spent: Decimal  # recorded on it this month
    rhythm: str = UNKNOWN
    # a planned line's purchase dates (the reviewed plan), and whether the
    # user named them (False: MITA proposed them from a stated frequency)
    purchase_dates: Tuple[date, ...] = ()
    dates_stated: bool = True
    history: Cadence = NO_CADENCE
    spent_today: bool = False
    # a planned line's money on each of its dates as the plan holds it now
    # (the stored rows: the reviewed plan with the line's own settlement — an
    # overspend on one purchase comes out of the next): the suggestions
    # follow it, so a date never shows two figures for one purchase
    purchase_amounts: Tuple[Tuple[date, Decimal], ...] = ()
    # what each of those purchases still asks for: what it was planned at
    # less what was already paid of it. A date never gets more than that
    # (not given: what the plan holds on it now)
    purchase_asks: Tuple[Tuple[date, Decimal], ...] = ()
    # the day this month's plan began when after the 1st (first saved in
    # ChatGPT, ``queries/calendar.plan_start``), and what was recorded on the
    # line before it
    started: Optional[date] = None
    spent_before_start: Decimal = ZERO
    # the user's stated pattern gives no purchase date this month (every two
    # weeks from a date after it): its money is held with no date, never on
    # a habit's dates or in periods MITA proposes
    no_date_this_month: bool = False
    # the user answered for this line's periods this month (their own
    # periods, MITA's accepted, a limit with no dates, none): that answer
    # wins over a habit MITA infers from their records (independent review
    # 2026-12-21)
    user_decided: bool = False


def _before_start(item: LineInput) -> Decimal:
    """What a planned line's dates before the plan began hold, when nothing
    was recorded on the line before it (owner brief 2026-12-20, §3: "four
    times a month" saved on the 18th could mean the whole month or four
    more; MITA asks once, and never moves that money onto the dates ahead by
    itself). Zero otherwise."""
    if item.started is None or item.spent_before_start > ZERO:
        return ZERO
    dates = sorted(item.purchase_dates)
    before = [d for d in dates if d < item.started]
    if not before:
        return ZERO
    if item.purchase_amounts:
        stored = dict(item.purchase_amounts)
        return sum((stored.get(d, ZERO) for d in before), ZERO)
    shares = split_amount_exactly(item.planned, len(dates))
    return sum((share for d, share in zip(dates, shares) if d < item.started), ZERO)


def _ahead(dates: Iterable[date], today: date, spent_today: bool) -> List[date]:
    """The occasions still ahead: after today, and today's own when nothing
    was spent on the line today (as the calendar's next purchase)."""
    return sorted(d for d in dates if d > today or (d == today and not spent_today))


def _planned_shares(
    rest: Decimal, held_on: Sequence[Decimal], asked: Sequence[Decimal]
) -> Tuple[List[Decimal], Decimal]:
    """A planned line's money over its purchases ahead, and what is over.

    Each purchase has what the plan holds for it now (``held_on``). When the
    line has more, the money first brings a purchase MITA had taken from back
    to what it asks for (``asked``), the nearest first, and never raises one
    above it: the rest is the line's money with no date."""
    shares = [max(ZERO, min(h, a)) for h, a in zip(held_on, asked)]
    over = rest - sum(shares, ZERO)
    if over < ZERO:
        return _allocate_cents(rest, shares), ZERO
    for i, most in enumerate(asked):
        more = max(ZERO, min(over, most - shares[i]))
        shares[i] += more
        over -= more
    return shares, over


def line_suggestions(
    item: LineInput, year: int, month: int, today: date
) -> LineSuggestions:
    """One line's opportunities from today (or from the month's first day for
    a month ahead); nothing for a month that has ended."""
    first, last = date(year, month, 1), _month_days(year, month)[-1]
    remaining = max(ZERO, item.planned - item.spent)
    base = LineSuggestions(
        line=item.line,
        rhythm=item.rhythm,
        cadence=NO_CADENCE,
        planned=item.planned,
        spent=item.spent,
    )
    if item.purchase_dates:
        cadence = Cadence(
            STATED if item.dates_stated else PROPOSED,
            occasions_per_month=len(item.purchase_dates),
            weekdays=tuple(sorted({d.weekday() for d in item.purchase_dates})),
        )
        dates = list(item.purchase_dates)
    elif item.no_date_this_month:
        cadence = Cadence(STATED, occasions_per_month=0)
        dates = []
    elif item.history.source == HISTORY and not item.user_decided:
        cadence = item.history
        dates = history_dates(year, month, cadence)
    else:
        # none, with what history showed; or a habit the user's own answer
        # for the month overrides (their periods, or a limit with no dates)
        cadence = item.history
        dates = []
    base = replace(base, cadence=cadence)
    if last < today or remaining <= ZERO:
        return base  # an ended month, or nothing left of the line
    if today < first:
        ahead = sorted(dates)  # a month ahead: every occasion is ahead
    else:
        ahead = _ahead(dates, today, item.spent_today)
    if not dates:
        if item.no_date_this_month:
            reason = HELD_NO_OCCASION_LEFT
        else:
            reason = HELD_RESERVE if item.rhythm == RESERVE else HELD_NO_CADENCE
        return replace(base, held=remaining, held_reason=reason)
    if not ahead:
        return replace(
            base,
            held=remaining,
            held_reason=HELD_NO_OCCASION_LEFT,
            not_used=remaining if item.purchase_dates else ZERO,
        )
    before = (
        min(remaining, _before_start(item))
        if item.purchase_dates and today >= first
        else ZERO
    )
    rest = remaining - before
    if not (item.purchase_dates and item.purchase_amounts):
        shares, over = split_amount_exactly(rest, len(ahead)), ZERO
    else:
        held_on = dict(item.purchase_amounts)
        asks = dict(item.purchase_asks) or held_on
        shares, over = _planned_shares(
            rest,
            [held_on.get(d, ZERO) for d in ahead],
            [asks.get(d, ZERO) for d in ahead],
        )
    dated = _dated(item.line, ahead, shares, cadence.source)
    if before > ZERO:
        reason = HELD_BEFORE_START
    elif over > ZERO:
        # every purchase ahead was paid early: none is left to make
        reason = HELD_NOT_USED if dated else HELD_NO_OCCASION_LEFT
    else:
        reason = None
    return replace(
        base,
        opportunities=dated,
        held=before + over,
        held_reason=reason,
        not_used=over,
    )


def _dated(
    line: str, days: Sequence[date], shares: Sequence[Decimal], source: str
) -> Tuple[Opportunity, ...]:
    """Each day with its share; never a zero-cent suggestion."""
    return tuple(
        Opportunity(day, line, share.quantize(CENT), source)
        for day, share in zip(days, shares)
        if share > ZERO
    )


def cap(lines: Sequence[LineSuggestions], limit: Optional[Decimal]) -> MonthSuggestions:
    """Never present more than is safe to spend. A line's money is either
    suggested on dates or held with no date; when the lines' money adds up to
    more than ``limit`` (unpaid bills and savings held, spending beyond a
    line, money no line holds), each line keeps its share of the limit in
    proportion to its money — to the cent, ``available_money.share_out``, the
    one amount every surface shows — re-split over the same occasions or
    held; what is left out is ``withheld`` (independent review 2026-12-02:
    capping the suggestions alone let held money go past the limit).

    A capped line keeps the weight of each of its occasions: its dated money
    is re-split in proportion to what each date held before the cap, so a cap
    only ever lowers a date, never raises one (independent review 2026-12-21:
    an even re-split turned Fuel's $10 on Dec 12 — $40 over on Dec 5 taken
    out of it — into $30 once a $20 bill arrived, and $36.67 for a $0.01
    bill). Money the line's dates that passed did not use gives way before
    a purchase does."""
    lines = list(lines)
    money = [
        sum((o.amount for o in line.opportunities), ZERO) + line.held for line in lines
    ]
    kept = share_out(money, limit)
    if kept == money:
        return MonthSuggestions(tuple(lines), limit, False)
    out: List[LineSuggestions] = []
    for line, before, after in zip(lines, money, kept):
        if before == after:
            out.append(line)
            continue
        if line.opportunities:
            weights = [o.amount for o in line.opportunities]
            # money held for dates before the plan began keeps its share
            early = line.held - line.not_used
            rest, early = (
                _allocate_cents(after, [before - early, early])
                if early > ZERO
                else (after, ZERO)
            )
            dated = min(rest, sum(weights, ZERO))
            over = rest - dated
            if early > ZERO:
                reason = line.held_reason
            else:
                reason = HELD_NOT_USED if over > ZERO else HELD_OVER_SAFE
            out.append(
                replace(
                    line,
                    opportunities=_dated(
                        line.line,
                        [o.day for o in line.opportunities],
                        _allocate_cents(dated, weights),
                        line.opportunities[0].source,
                    ),
                    held=early + over,
                    not_used=over,
                    withheld=before - after,
                    held_reason=reason,
                )
            )
        else:
            out.append(
                replace(
                    line,
                    held=after,
                    not_used=min(line.not_used, after),
                    withheld=before - after,
                )
            )
    return MonthSuggestions(tuple(out), limit, True)


def month_suggestions(
    items: Sequence[LineInput],
    year: int,
    month: int,
    today: date,
    limit: Optional[Decimal] = None,
) -> MonthSuggestions:
    """Every everyday line's opportunities, capped by what is safe to spend."""
    return cap([line_suggestions(item, year, month, today) for item in items], limit)


def describe_weekdays(weekdays: Sequence[int]) -> str:
    names = ("Mondays", "Tuesdays", "Wednesdays", "Thursdays", "Fridays",
             "Saturdays", "Sundays")  # fmt: skip
    return ", ".join(names[d] for d in sorted(set(weekdays)))


def counts_by_line(
    days: Mapping[str, Iterable[date]], months: Sequence[Tuple[int, int]]
) -> Dict[str, Cadence]:
    """``history_cadence`` for every line: ``days`` maps a line to the local
    days it had spending on within ``months``."""
    return {line: history_cadence(found, months) for line, found in days.items()}


__all__ = [
    "Cadence",
    "LineInput",
    "LineSuggestions",
    "MonthSuggestions",
    "Opportunity",
    "RHYTHMS",
    "cap",
    "complete_months_before",
    "counts_by_line",
    "history_cadence",
    "history_dates",
    "line_suggestions",
    "month_suggestions",
    "rhythm_of",
]

"""What MITA says about today, in one place (owner brief 2026-12-20, §1).

``show_financial_calendar``'s text, ``get_calendar_month.today_summary`` and
``get_spending_now.say`` are the same sentences, built here from the same
calendar month (``queries/calendar.calendar_month``), so the three never
disagree: before this, the calendar's text read only the dated suggestions
and told a user with an open Fuel period "MITA suggests nothing for today"
and "No date yet for Fuel", while ``get_spending_now`` listed the period.

Rules the sentences keep:

* A period's amount is what is left in it until its last date: "MITA suggests
  $50.00 for Fuel through Dec 7. Your monthly Fuel limit is $200.00." Never
  an amount for today alone, never added to the monthly limit, never a
  budget divided by days. A "period" that is all the rest of the month is no
  split: those budgets are said together, once (2.14.0).
* One amount per budget: what can still be spent on it. What it lacks of its
  own rest is said once for the month, with its true cause: "Easel went €3.00
  over, so your other budgets have €3.00 less to spend."
* Each kind of line is said as what it is: MITA's proposal ("MITA
  suggests"), a period the user kept, the user's own period, money left from
  a period that ended (held, never assumed on hand; in the month's last period
  part of what is left, and asked about), a monthly limit with no
  dates (as the user chose), periods the user rejected, a reserve, and a
  purchase dated today (the days the user named, MITA's dates for how often
  they said, or their own records).
* A line with periods is never also "no date yet": its money is in its
  periods, once.
* No average a day: that is only for a user who asks for one.
* A month that asks for more than the income says so first, with the exact
  amount (owner decision 2026-12-23), and no line then says more is left on it
  than the whole month has.
"""

from __future__ import annotations

from calendar import monthrange
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, Iterable, List, Mapping, Optional, Tuple

from app.mcp.categories import label as category_label
from app.services.core.engine.available_money import (
    BILLS,
    INCOME,
    MOVED,
    NO_BUDGET,
    OVER_BUDGET,
    SAVINGS,
    Cause,
    MonthMoney,
)
from app.services.core.engine.income_fit import IncomeShortfall
from app.services.core.engine.spending_windows import (
    ACCEPTED,
    CLOSED,
    LIMIT_EARLIER_OVERSPEND,
    LIMIT_INCOME,
    LIMIT_SAFE,
    LIMIT_SPENDING,
    MITA_PROPOSAL,
)

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£"}

# Why a purchase is dated, in the user's terms.
DATED_BECAUSE = {
    "stated": "on a day you named",
    "proposed": "on a date MITA proposes",
    "history": "from your own records",
}


def say_money(value, currency: str) -> str:
    """ "$50.00" for USD (en-US), "€50.00", "£50.00"; other currencies by code."""
    amount = Decimal(value).quantize(CENT, ROUND_HALF_UP)
    sign = "-" if amount < 0 else ""
    body = f"{abs(amount):,.2f}"
    symbol = SYMBOLS.get(currency)
    return f"{sign}{symbol}{body}" if symbol else f"{sign}{body} {currency}"


def say_day(day: date) -> str:
    """en-US: "Dec 7" (owner override 2026-12-19)."""
    return f"{day:%b} {day.day}"


def say_month(year: int, month: int) -> str:
    return f"{date(year, month, 1):%B}"


def shortfall_sentence(x: IncomeShortfall, year: int, month: int, currency: str) -> str:
    """A plan that asks for more than the income is named with what is missing,
    and with who can find it: MITA only in what it suggested itself."""
    said = (
        f"The {say_month(year, month)} budget asks for "
        f"{say_money(x.asked, currency)} and the monthly income is "
        f"{say_money(x.income, currency)}: {say_money(x.missing, currency)} is "
        "missing. "
    )
    if x.for_user_to_decide <= ZERO:
        return said + (
            "A new preview can make it fit: MITA lowers only what it suggested itself."
        )
    if x.covered_by_new_plan > ZERO:
        return said + (
            f"A new preview can find {say_money(x.covered_by_new_plan, currency)} "
            "of it in what MITA suggested itself; the other "
            f"{say_money(x.for_user_to_decide, currency)} is your decision."
        )
    return said + (
        "MITA lowers no payment, savings target or limit of yours by itself: "
        "what changes is your decision."
    )


def shortfall_question(x: IncomeShortfall, year: int, month: int) -> str:
    name = say_month(year, month)
    if x.for_user_to_decide <= ZERO:
        return (
            f"Shall I prepare a new {name} budget that fits your income? Nothing "
            "changes until you confirm it."
        )
    return (
        f"What should change in the {name} budget: one of your limits, a payment, "
        "the savings target — or is the income on file no longer right?"
    )


def _shortfall_first(cal, currency: str) -> List[str]:
    found = cal.forecast.income_shortfall if cal.forecast is not None else None
    if found is None:
        return []
    return [shortfall_sentence(found, cal.year, cal.month, currency)]


def _names(keys: Iterable[str]) -> str:
    labels = [category_label(k) for k in keys]
    if len(labels) <= 2:
        return " and ".join(labels)
    return ", ".join(labels[:-1]) + " and " + labels[-1]


def _spoken(parts: List[str]) -> str:
    if len(parts) <= 2:
        return " and ".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def cause_words(
    cause: Cause, currency: str, payments: Optional[Mapping[str, str]] = None
) -> str:
    """One reason the budgets have less to spend: "Easel went €3.00 over".
    ``payments``: the user's names for their saved payments."""
    amount = say_money(abs(cause.amount), currency)
    named = [(category_label(line, payments), a) for line, a in cause.lines]
    one = named[0][0] if len(named) == 1 else None
    each = _spoken([f"{name} ({say_money(a, currency)})" for name, a in named])
    if cause.code == OVER_BUDGET:
        return f"{one} went {amount} over" if one else f"{each} went over"
    if cause.code == NO_BUDGET:
        return f"{each} {'was' if one else 'were'} in no budget"
    if cause.code == BILLS:
        if one:
            return f"{one} needs {amount} more than planned"
        return f"{each} need more than planned"
    if cause.code == MOVED:
        return f"MITA moved {amount} to {_spoken([name for name, _ in named])}"
    if cause.code == SAVINGS:
        return f"{amount} more went into savings than planned"
    if cause.code == INCOME:
        return f"your income doesn't cover {amount} of this plan"
    return f"{amount} went elsewhere"


def reason_sentence(money: Optional[MonthMoney], currency: str) -> Optional[str]:
    """Why the budgets have less to spend than their own amounts, said once for
    the month; None when they do not. The figures add up: the causes, less what
    bills and savings that needed less than planned cover of them, are what the
    budgets lack and what is missing."""
    if money is None or not money.causes:
        return None
    took = [c for c in money.causes if c.amount > ZERO]
    if not took:
        return None
    said = _spoken([cause_words(c, currency, money.names) for c in took])
    said = said[:1].upper() + said[1:]
    spare = [c for c in money.causes if c.amount < ZERO]
    covered = -sum((c.amount for c in spare), ZERO) - money.in_no_budget
    if covered > ZERO:
        where = _spoken(["payments" if c.code == BILLS else "savings" for c in spare])
        said += (
            f" ({where} that needed less than planned cover "
            f"{say_money(covered, currency)} of it)"
        )
    less, short = money.used_elsewhere, money.missing
    whose = (
        "your other budgets"
        if any(c.code == OVER_BUDGET for c in took)
        else "your budgets"
    )
    if short > ZERO:
        return (
            f"{said}, so nothing is left to spend and the month is "
            f"{say_money(short, currency)} short."
        )
    if less > ZERO:
        return f"{said}, so {whose} have {say_money(less, currency)} less to spend."
    return None


def income_sentence(cal, currency: str) -> Optional[str]:
    """Where the stated income is in this month's plan, and what of it is in
    none; None when the income is unknown or the plan asks for more."""
    income, rest = cal.stated_income, cal.income_not_in_plan
    if income is None or rest is None:
        return None
    parts = [
        f"{say_money(amount, currency)} {what}"
        for amount, what in (
            (cal.everyday_planned, "for everyday spending"),
            (cal.commitments_planned, "for bills"),
            (cal.set_aside_planned, "for savings"),
        )
        if amount > ZERO
    ]
    begun = (
        f" The plan began on {say_day(cal.plan_started)}."
        if cal.plan_started is not None
        else ""
    )
    said = (
        f"This plan uses {say_money(cal.total_planned, currency)} of the "
        f"{say_money(income, currency)} a month you told MITA: {_spoken(parts)}."
    )
    if rest <= ZERO:
        return said + begun
    return (
        f"{said} The other {say_money(rest, currency)} is in no budget: MITA never "
        "splits it by itself and can't see whether it is still in your account." + begun
    )


def period_kind(window) -> str:
    """proposed (MITA's, nothing confirmed) | kept (MITA's, accepted) |
    own (the user's own dates or amounts) | ended."""
    if window.status == CLOSED:
        return "ended"
    if window.source == MITA_PROPOSAL:
        return "kept" if window.status == ACCEPTED else "proposed"
    return "own"


WHY_NOTHING = {
    LIMIT_SAFE: "bills and savings need it",
    LIMIT_SPENDING: "other spending used it",
    LIMIT_INCOME: "the income does not cover it",
}


def is_rest_of_month(window, line_windows) -> bool:
    """A period that lasts to the month's end, with no other one open, is no
    split of the budget: it is all that is left of it, and there is nothing to
    accept or change."""
    return (
        window.status != CLOSED
        and window.end.day == monthrange(window.end.year, window.end.month)[1]
        and all(
            other.status == CLOSED or other.window_id == window.window_id
            for other in line_windows.windows
        )
    )


def period_sentence(window, line_windows, currency: str) -> str:
    """One open period, with its line's monthly limit — e.g. "MITA suggests
    $50.00 for Fuel through Dec 7. Your monthly Fuel limit is $200.00." """
    name = category_label(window.line)
    until = say_day(window.end)
    kind = period_kind(window)
    if window.available <= ZERO:
        head = f"Nothing is left for {name} through {until}"
        if window.over > ZERO:
            head += f" ({say_money(window.over, currency)} spent beyond its share)"
        elif window.limiting_factor in WHY_NOTHING:
            head += f" ({WHY_NOTHING[window.limiting_factor]})"
        elif window.limiting_factor == LIMIT_EARLIER_OVERSPEND:
            head += " (spending beyond an earlier period's share came out of it)"
    elif kind == "proposed":
        head = f"MITA suggests {say_money(window.available, currency)} for {name} through {until}"
    elif kind == "kept":
        head = (
            f"{say_money(window.available, currency)} left for {name} through "
            f"{until}, in MITA's period you kept"
        )
    else:
        head = (
            f"{say_money(window.available, currency)} left for {name} through "
            f"{until}, in your own period"
        )
    limit = f"Your monthly {name} limit is {say_money(line_windows.planned, currency)}"
    if line_windows.spent > ZERO:
        limit += f", {say_money(line_left(line_windows), currency)} left this month"
    return f"{head}. {limit}."


def line_left(line_windows) -> Decimal:
    """What can still be spent on a line with periods: without what the month
    does not have for it (``withheld``)."""
    return max(ZERO, line_windows.remaining - line_windows.withheld)


def say_days(days: List[date]) -> str:
    spoken = [say_day(d) for d in days]
    if len(spoken) <= 2:
        return " and ".join(spoken)
    return ", ".join(spoken[:-1]) + " and " + spoken[-1]


@dataclass(frozen=True)
class BeforeStart:
    """Money kept for a line's purchase dates from before its days began."""

    line: str
    held: Decimal
    start: date
    days: Tuple[date, ...]  # those dates
    count: int  # of all its dates in the month


def before_start(cal) -> List[BeforeStart]:
    """The planned lines that keep money for dates before their schedule
    began in this month, because nothing was recorded on them."""
    if cal.suggestions is None:
        return []
    by_key = {line.key: line for line in cal.lines}
    out: List[BeforeStart] = []
    for held in cal.suggestions.lines:
        start = cal.line_started(held.line)
        if (
            held.held_reason != "before_plan_start"
            or held.held <= held.not_used
            or start is None
        ):
            continue
        early = held.held - held.not_used
        line = by_key.get(held.line)
        purchases = line.purchases if line is not None else ()
        days = tuple(sorted(p.day for p in purchases if p.day < start))
        if days:
            out.append(BeforeStart(held.line, early, start, days, len(purchases)))
    return out


def before_start_questions(cal, currency: str) -> List[str]:
    """For a schedule begun mid-month — with the month's plan, or said later
    in a month that already had one: the planned lines whose purchase dates
    before it are held because nothing was recorded on them before it (owner
    briefs 2026-12-20, §3, and 2026-12-22, §2 — "four times a month" said on
    the 22nd could mean the whole month or four more, and MITA's own earlier
    dates are proposals, never purchases). One question per line, asked
    once."""
    out: List[str] = []
    for held in before_start(cal):
        one = len(held.days) == 1
        began = (
            f"this month's plan began on {say_day(held.start)}"
            if held.start == cal.plan_started
            else f"it got its purchase dates on {say_day(held.start)}"
        )
        out.append(
            f"{category_label(held.line)}: {began}, after {len(held.days)} of its "
            f"{held.count} purchase dates ({say_days(list(held.days))}). MITA "
            f"does not know whether {'that purchase was' if one else 'those purchases were'} "
            f"made, so {say_money(held.held, currency)} is held for "
            f"{'it' if one else 'them'} and never moved onto the dates ahead by "
            f"MITA. Ask once: if {'it was' if one else 'they were'} made, record "
            f"{'it' if one else 'them'}; if not, agree which days are still ahead "
            "and save them as the user's days."
        )
    return out


def _rest_of_month(windows, currency: str) -> List[str]:
    """The budgets with one amount for all the rest of the month, together:
    the largest first, and those with nothing left by name."""
    if not windows:
        return []
    left = sorted(
        (w for w in windows if w.available > ZERO),
        key=lambda w: (-w.available, category_label(w.line)),
    )
    out: List[str] = []
    if left:
        until = say_day(left[0].end)
        out.append(
            f"Left through {until}: "
            + ", ".join(
                f"{category_label(w.line)} {say_money(w.available, currency)}"
                for w in left
            )
            + (
                f" — {say_money(sum((w.available for w in left), ZERO), currency)} "
                "in all."
                if len(left) > 1
                else "."
            )
        )
    gone = [w.line for w in windows if w.available <= ZERO]
    if gone:
        out.append(f"Nothing is left for {_names(gone)} this month.")
    return out


def _line_left(cal) -> Dict[str, Decimal]:
    """What each everyday line has left to spend, never more together than the
    month has (``spending_rhythm.cap``)."""
    if cal.suggestions is None:
        return {}
    return {
        line.line: line.held + sum((o.amount for o in line.opportunities), ZERO)
        for line in cal.suggestions.lines
    }


def today_sentences(cal, currency: str) -> List[str]:
    """What MITA says about today for the current month with a saved plan;
    [] otherwise. Every amount is MITA's; nothing is computed here but sums
    of MITA's cents (money held from ended periods, a reserve's total)."""
    if not cal.plan_generated or cal.position != "current":
        return []
    today = cal.today
    windows = cal.windows
    found = cal.suggestions
    out: List[str] = _shortfall_first(cal, currency)
    cash = getattr(cal, "cash", None)
    if cash:
        if cash.available is not None:
            out.append(
                f"{cash.currency} {cash.available} available through {cash.available_through}. Bills, dated purchases and included savings are protected."
            )
        if cash.question:
            out.append(cash.question)
        return out
    line_windows = {lw.line: lw for lw in windows.lines} if windows else {}

    # 1. the periods open today, each with its line's monthly limit
    open_today = (
        sorted(
            (w for w in windows.on(today) if w.status != CLOSED),
            key=lambda w: category_label(w.line),
        )
        if windows
        else []
    )
    split = [w for w in open_today if not is_rest_of_month(w, line_windows[w.line])]
    for w in split:
        out.append(period_sentence(w, line_windows[w.line], currency))
    out.extend(_rest_of_month([w for w in open_today if w not in split], currency))
    reason = reason_sentence(cal.money, currency)
    if reason is not None:
        out.append(reason)

    # 2. purchases dated today (the user's days, MITA's dates for a stated
    #    frequency, or their own records)
    dated = list(found.on(today)) if found is not None else []
    if dated:
        out.append(
            "Dated today: "
            + ", ".join(
                f"{category_label(o.line)} {say_money(o.amount, currency)} "
                f"({DATED_BECAUSE.get(o.source, 'suggested')})"
                for o in dated
            )
            + "."
        )

    # 3. when nothing is dated: why, never a daily figure instead
    any_dated = bool(found is not None and found.days)
    if not dated:
        if line_windows and not any_dated:
            out.append(
                "No purchase has a date this month: no days were named for "
                "these budgets"
                + (", so MITA splits them into periods instead." if split else ".")
            )
        elif not open_today:
            out.append("Nothing is dated today and no period is open today.")

    left = _line_left(cal)
    # 4. money left from periods that ended: held, never assumed on hand
    ended = [lw for lw in line_windows.values() if lw.held > ZERO]
    if ended:
        total = sum((lw.held for lw in ended), ZERO)
        out.append(
            f"{say_money(total, currency)} left from periods that ended "
            f"({_names(lw.line for lw in ended)}) is held: MITA does not assume "
            "it is still on hand — ask whether it was spent."
        )
    carried = [lw for lw in line_windows.values() if lw.carried > ZERO]
    if carried:
        total = sum((lw.carried for lw in carried), ZERO)
        out.append(
            f"{say_money(total, currency)} of what is left was not spent in the "
            f"periods that ended ({_names(lw.line for lw in carried)}): ask whether "
            "any of it was spent without recording it."
        )

    # 4b. a plan begun mid-month: purchase dates before it, made or not
    out.extend(before_start_questions(cal, currency))

    # 5. the user's choices: a monthly limit with no dates; no periods
    if windows is not None:
        for key in windows.limit_only:
            out.append(
                f"{category_label(key)}: a monthly limit with no dates, as you "
                f"chose — {say_money(left.get(key, ZERO), currency)} left this month."
            )
        for key in windows.rejected:
            out.append(
                f"{category_label(key)}: no periods this month, as you chose — "
                f"{say_money(left.get(key, ZERO), currency)} left this month."
            )

    # 6. a legacy month's layout, reserves and budgets MITA has no date or
    #    period for
    laid_out = legacy_lines(cal)
    if laid_out:
        out.append(
            f"{_names(laid_out)}: this month was laid out before MITA asked how "
            "you spend, so its plan keeps an amount on every date for them. "
            "Saving the month again replaces that with what you say."
        )
    if found is not None:
        decided = set(line_windows) | set(laid_out)
        if windows is not None:
            decided |= set(windows.limit_only) | set(windows.rejected)
        reserves = [
            line
            for line in found.lines
            if line.held > ZERO
            and line.held_reason == "reserve"
            and line.line not in decided
        ]
        if reserves:
            total = sum((line.held for line in reserves), ZERO)
            out.append(
                f"{_names(line.line for line in reserves)}: kept as a reserve with "
                f"no date ({say_money(total, currency)})."
            )
        # the user's pattern gives no purchase date this month (every two
        # weeks from a date after it): kept with no date, asked once
        words = {line.key: line.pattern for line in cal.lines}
        for line in found.lines:
            if (
                line.held > ZERO
                and line.held_reason == "no_occasion_left"
                and line.cadence.occasions_per_month == 0
            ):
                said = words.get(line.line)
                out.append(
                    f"{category_label(line.line)}: no purchase date this month"
                    + (f" ({said})" if said else "")
                    + f" — {say_money(line.held, currency)} is kept with no "
                    "date; ask whether this month still needs it."
                )
        undated = [
            line.line
            for line in found.lines
            if line.held > ZERO
            and line.held_reason == "no_cadence"
            and line.line not in decided
        ]
        if undated:
            out.append(
                f"No date yet for {_names(undated)}: ask how often the user "
                "spends on them (each line's cadence.question in "
                "get_calendar_month)."
            )

    # 7. what changes next: the next periods to start, the next dated purchase
    if windows is not None:
        ahead = sorted(
            (w for w in windows.items if w.start > today and w.status != CLOSED),
            key=lambda w: (w.start, category_label(w.line)),
        )
        if ahead:
            first = ahead[0].start
            starting = [w for w in ahead if w.start == first]
            out.append(
                f"Next: from {say_day(first)}, "
                + "; ".join(
                    # what MITA holds in it now: bills and savings first
                    # (``withheld``) can leave less than its share
                    f"{category_label(w.line)} "
                    f"{say_money(w.available, currency)} until "
                    f"{say_day(w.end)}"
                    for w in starting
                )
                + "."
            )
    if found is not None:
        later = [o for day, items in found.days.items() if day > today for o in items][
            :3
        ]
        if later:
            out.append(
                "Next dated: "
                + "; ".join(
                    f"{say_day(o.day)} {category_label(o.line)} "
                    f"{say_money(o.amount, currency)}"
                    for o in later
                )
                + "."
            )
    return out


def month_sentences(cal, currency: str) -> List[str]:
    """For a month ahead with a saved plan: its periods and dated purchases,
    line by line; [] otherwise."""
    if not cal.plan_generated or cal.position != "future":
        return []
    out: List[str] = _shortfall_first(cal, currency)
    windows = cal.windows
    if windows is not None:
        by_line: Dict[str, list] = defaultdict(list)
        for w in windows.items:
            by_line[w.line].append(w)
        for lw in sorted(windows.lines, key=lambda x: category_label(x.line)):
            items = by_line.get(lw.line, [])
            if not items:
                continue
            who = (
                "MITA suggests these periods"
                if all(period_kind(w) == "proposed" for w in items)
                else "periods"
            )
            out.append(
                f"{category_label(lw.line)}: monthly limit "
                f"{say_money(lw.planned, currency)}, {who}: "
                + ", ".join(
                    f"{say_day(w.start)}–{say_day(w.end)} "
                    f"{say_money(w.original_allocation, currency)}"
                    for w in items
                )
                + "."
            )
    found = cal.suggestions
    if found is not None:
        first = [o for _day, items in found.days.items() for o in items][:3]
        if first:
            out.append(
                "Dated: "
                + "; ".join(
                    f"{say_day(o.day)} {category_label(o.line)} "
                    f"{say_money(o.amount, currency)}"
                    for o in first
                )
                + "."
            )
    return out


def legacy_lines(cal) -> List[str]:
    """The everyday lines of a legacy month (no line kinds: the app's
    onboarding, a rollover of such a month, a save before 2.7.0): their
    stored layout is on every date, never split into periods too."""
    return [
        line.key
        for line in cal.lines
        if line.spending_type == "legacy"
        and line.group == "everyday"
        and line.planned > ZERO
    ]


def held_lines_without_periods(cal) -> Optional[List[str]]:
    """The lines whose money is on no date and in no period (for a check)."""
    found = cal.suggestions
    if found is None:
        return None
    windowed = {lw.line for lw in cal.windows.lines} if cal.windows else set()
    return [
        line.line
        for line in found.lines
        if line.held > ZERO and line.line not in windowed
    ]

"""What the user's saved regular payments ask of one month, and on which dates.

One rule for every surface — the reviewed budget's obligations and its
day-by-day layout (``app/mcp/queries/budget_draft.py``), the month rollover
(``monthly_plan_service``), the calendar's commitments and bill dates, the
ledger rebuild that keeps a bill's money on its own line
(``expense_tracker.rebuild_month_plan``) and the forecast's reserve for bills
(``budget_forecast_engine``), in ChatGPT and in the mobile API alike:

* a payment starts on its first due date — the date it was scheduled for
  (``scheduled_date``) — and is never due before it, whoever saved it
  (owner decision 2026-11-29, MB-1: a bill first due in December never
  consumes November's budget and is never "overdue" in November because its
  day of the month has passed). From then on a monthly one is due once a
  month, on its day of the month (the month's last day when the month is
  shorter), a weekly one on every matching weekday;
* a one-time payment counts only in its own month, on its date;
* a payment scheduled in the mobile app (``origin = "app"``) is ONE
  occurrence — the legacy scheduled-expense processor records it as an
  expense on that date and schedules the next row — so the month whose
  occurrence the processor already recorded holds nothing for it. A payment
  saved in ChatGPT (``"chatgpt"``) is the obligation itself, never processed
  and never moved: its ``scheduled_date`` stays its first date, and its next
  date is derived (``next_due_on_or_after``, ME-3). A row of unknown origin
  (``"unknown"``: saved before 0045 and not proven to be ChatGPT's) is read
  the same way — PR #288 review P1.

No writer accepts a first date in the past (ChatGPT refuses ``first_date``
before today, the app ``scheduled_date`` before today), so a date before
today is held only when the user scheduled it before it passed: an
explicitly recorded obligation, still unpaid — never one inferred from a
day of the month.

``due_dates_in_month`` is that rule; ``due_in_month`` is its amount, so the
money a month holds for a payment and the dates it is laid out on can never
disagree.

Dependency-free (SQLAlchemy only): the MCP image and the API both import it.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ScheduledExpense

ZERO = Decimal("0.00")
MONTHLY = "monthly"
WEEKLY = "weekly"
ONE_TIME = (None, "once")
# Where a saved payment was made (scheduled_expenses.origin, migration 0045).
APP_ORIGIN = "app"  # the mobile app: one row per occurrence, processable
CHATGPT_ORIGIN = "chatgpt"  # ChatGPT: the row is the obligation itself
# No source recorded: rows saved before 0045 not proven to be ChatGPT's, and
# any writer that does not say. Never processed; due from its first date.
UNKNOWN_ORIGIN = "unknown"
ORIGINS = (APP_ORIGIN, CHATGPT_ORIGIN, UNKNOWN_ORIGIN)


def _first_of_month_after_next(year: int, month: int) -> date:
    index = year * 12 + (month - 1) + 2
    return date(index // 12, index % 12 + 1, 1)


def weekday_count(year: int, month: int, weekday: int) -> int:
    days = calendar.monthrange(year, month)[1]
    return sum(
        1 for day in range(1, days + 1) if date(year, month, day).weekday() == weekday
    )


def due_dates_in_month(
    next_date: date,
    recurrence: Optional[str],
    year: int,
    month: int,
    day_of_month: Optional[int] = None,
    origin: Optional[str] = None,
    ends_on: Optional[date] = None,
) -> List[date]:
    """The dates one saved payment is due in ``(year, month)``, in order;
    empty when it does not count there. ``next_date`` is the payment's stored
    next due date (``scheduled_date``); ``day_of_month`` the day the user
    asked for a monthly payment (``scheduled_expenses.day_of_month``), kept
    because ``next_date`` is clamped to its month — "the 31st" saved in
    November is due on 30 November and on 31 December, never on the 30th of
    every month. Without it (rows saved before migration 0045) the date's own
    day is used, as before: an original day is never guessed. No date before
    ``next_date`` — the payment's first date — is ever returned, for any
    ``origin`` (MB-1; ``origin`` no longer changes the dates and is kept for
    the callers). ``ends_on`` (0047): the user stopped paying it from that
    date — no date on or after it is ever returned, in any month."""
    dates = _due_dates(next_date, recurrence, year, month, day_of_month)
    if ends_on is not None:
        return [day for day in dates if day < ends_on]
    return dates


def _due_dates(
    next_date: date,
    recurrence: Optional[str],
    year: int,
    month: int,
    day_of_month: Optional[int],
) -> List[date]:
    last = calendar.monthrange(year, month)[1]
    if recurrence in (MONTHLY, WEEKLY):
        if next_date >= _first_of_month_after_next(year, month):
            return []  # not running yet
        if recurrence == MONTHLY:
            day = day_of_month if day_of_month is not None else next_date.day
            dates = [date(year, month, min(day, last))]
        else:
            first = date(year, month, 1)
            offset = (next_date.weekday() - first.weekday()) % 7
            dates = [first + timedelta(days=day) for day in range(offset, last, 7)]
        # Never before the first date (MB-1): a payment first due on
        # 5 December asks nothing of November.
        return [day for day in dates if day >= next_date]
    if recurrence in ONE_TIME:
        if date(year, month, 1) <= next_date <= date(year, month, last):
            return [next_date]
    return []


def next_due_on_or_after(
    next_date: date,
    recurrence: Optional[str],
    today: date,
    day_of_month: Optional[int] = None,
    origin: Optional[str] = None,
    ends_on: Optional[date] = None,
) -> Optional[date]:
    """The payment's next due date on or after ``today`` (ME-3): its first
    date while that is still ahead, then each of its later dates in turn —
    from its own rule and requested day (``due_dates_in_month``), so "the
    31st" first due on 30 November is next due on 31 December and on
    28 February. A one-time payment keeps its date. Nothing is stored: the
    row keeps its first date and its day. None when the user stopped paying
    it (``ends_on``) before any date on or after ``today``."""
    if recurrence not in (MONTHLY, WEEKLY):
        if ends_on is not None and next_date >= ends_on:
            return None
        return next_date
    if ends_on is not None and max(today, next_date) >= ends_on:
        return None
    start = max(today, next_date)
    year, month = start.year, start.month
    for _ in range(3):  # a monthly or weekly date falls within two months
        for day in due_dates_in_month(
            next_date, recurrence, year, month, day_of_month, origin, ends_on
        ):
            if day >= start:
                return day
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    if ends_on is not None:
        return None  # its last date was before ``today``
    return start  # not reached for a monthly or weekly rule


def due_in_month(
    amount: Decimal,
    next_date: date,
    recurrence: Optional[str],
    year: int,
    month: int,
    day_of_month: Optional[int] = None,
    origin: Optional[str] = None,
    ends_on: Optional[date] = None,
) -> Decimal:
    """What one saved payment asks of ``(year, month)``; 0 when it does not
    count there. ``next_date`` is the payment's stored next due date."""
    return amount * len(
        due_dates_in_month(
            next_date, recurrence, year, month, day_of_month, origin, ends_on
        )
    )


@dataclass(frozen=True)
class DueOccurrence:
    """One date a saved payment is due on in a month, for its full amount."""

    obligation_id: UUID  # the saved payment (scheduled_expenses.id)
    day: date
    category: str
    amount: Decimal
    merchant: Optional[str]
    recurrence: Optional[str]  # "monthly" | "weekly" | None (one-time)
    scheduled_from: date  # the payment's stored next due date
    day_of_month: Optional[int] = None  # the monthly day asked for (0045)


def _pending_payments(db: Session, user_id: UUID):
    return db.execute(
        select(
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
        .where(
            ScheduledExpense.user_id == user_id,
            ScheduledExpense.deleted_at.is_(None),
            ScheduledExpense.status == "pending",
        )
        .order_by(
            ScheduledExpense.scheduled_date,
            ScheduledExpense.category,
            ScheduledExpense.id,
        )
    ).all()


def dated_obligations(
    db: Session, user_id: UUID, year: int, month: int
) -> List[DueOccurrence]:
    """Every date the user's pending saved payments are due on in the month
    (cancelled and deleted ones never count), ordered by date. Summed per
    category it is exactly ``obligations_due``."""
    found: List[DueOccurrence] = []
    for (
        obligation_id,
        category,
        amount,
        merchant,
        next_date,
        recurrence,
        day_of_month,
        origin,
        ends_on,
    ) in _pending_payments(db, user_id):
        value = Decimal(str(amount))
        for day in due_dates_in_month(
            next_date, recurrence, year, month, day_of_month, origin, ends_on
        ):
            found.append(
                DueOccurrence(
                    obligation_id=obligation_id,
                    day=day,
                    category=category,
                    amount=value,
                    merchant=(merchant or "").strip() or None,
                    recurrence=(
                        recurrence if recurrence in (MONTHLY, WEEKLY) else None
                    ),
                    scheduled_from=next_date,
                    day_of_month=day_of_month,
                )
            )
    found.sort(key=lambda o: (o.day, o.category, -o.amount, str(o.obligation_id)))
    return found


def obligations_due(
    db: Session, user_id: UUID, year: int, month: int
) -> Dict[str, Decimal]:
    """``{category: amount}`` the user's pending saved payments ask of the
    month (cancelled and deleted ones never count)."""
    due: Dict[str, Decimal] = {}
    for occurrence in dated_obligations(db, user_id, year, month):
        if occurrence.amount > ZERO:
            due[occurrence.category] = (
                due.get(occurrence.category, ZERO) + occurrence.amount
            )
    return due

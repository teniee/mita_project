"""Recurring and scheduled expenses the user has declared.

Only user-confirmed items: scheduled expenses the user created, and
transactions the user marked ``is_recurring`` when recording them. MITA has
no subscription-detection engine, so nothing is inferred from merchant names.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy.orm import Session

from app.db.models import ScheduledExpense, Transaction
from app.mcp.queries.obligation_reviews import UNCONFIRMED, reliability_by_obligation
from app.mcp.queries.obligations import payments_by_due
from app.mcp.queries.periods import UserContext, utc_window
from app.services.core.engine.expense_tracker import local_day_of
from app.services.monthly_obligations import due_dates_in_month, next_due_on_or_after

MARKED_LOOKBACK_DAYS = 180
UPCOMING_ONE_TIME_DAYS = 60
# ScheduledExpenseIn accepts recurrence in {"once", "weekly", "monthly"} or
# null; "once" is a one-time expense, not a recurring one.
REPEATING = {"weekly", "monthly"}


@dataclass(frozen=True)
class DueThisMonth:
    """One due date of the user's current month and what is paid on it."""

    day: date
    amount: Decimal
    paid: Decimal  # by the expenses the user linked to it, only


@dataclass(frozen=True)
class ScheduledItem:
    category: str
    amount: Decimal
    merchant: Optional[str]
    next_date: date
    recurrence: Optional[str]
    obligation_id: Optional[UUID] = None
    due_this_month: Tuple[DueThisMonth, ...] = ()
    # 0047: where it was saved (origin) and what the user confirmed about it
    origin: Optional[str] = None
    reliability: str = "unconfirmed"
    ends_on: Optional[date] = None


@dataclass(frozen=True)
class MarkedRecurring:
    label: str  # merchant when recorded, otherwise the category
    category: str
    last_amount: Decimal
    last_date: date
    occurrences: int


@dataclass(frozen=True)
class RecurringView:
    scheduled_recurring: List[ScheduledItem]
    upcoming_one_time: List[ScheduledItem]
    marked_recurring: List[MarkedRecurring]
    lookback_start: date


def recurring_expenses(db: Session, ctx: UserContext) -> RecurringView:
    pending = (
        db.query(ScheduledExpense)
        .filter(
            ScheduledExpense.user_id == ctx.user_id,
            ScheduledExpense.deleted_at.is_(None),
            ScheduledExpense.status == "pending",
        )
        .order_by(ScheduledExpense.scheduled_date, ScheduledExpense.category)
        .all()
    )
    horizon = ctx.today + timedelta(days=UPCOMING_ONE_TIME_DAYS)
    year, month = ctx.today.year, ctx.today.month
    paid = payments_by_due(db, ctx, year, month)
    known = reliability_by_obligation(db, ctx.user_id, [r.id for r in pending])

    def item(row: ScheduledExpense) -> ScheduledItem:
        amount = Decimal(str(row.amount))
        return ScheduledItem(
            category=row.category,
            amount=amount,
            merchant=(row.merchant or "").strip() or None,
            # The next real date on or after today (ME-3): the stored first
            # date only while it is still ahead; the row is never rewritten.
            next_date=next_due_on_or_after(
                row.scheduled_date,
                row.recurrence,
                ctx.today,
                row.day_of_month,
                row.origin,
                row.ends_on,
            ),
            recurrence=row.recurrence,
            obligation_id=row.id,
            origin=row.origin,
            reliability=known.get(row.id, UNCONFIRMED),
            ends_on=row.ends_on,
            due_this_month=tuple(
                DueThisMonth(
                    day=day,
                    amount=amount,
                    paid=sum(
                        (p.amount for p in paid.get((row.id, day), ())), Decimal("0.00")
                    ),
                )
                for day in due_dates_in_month(
                    row.scheduled_date,
                    row.recurrence,
                    year,
                    month,
                    row.day_of_month,
                    row.origin,
                    row.ends_on,
                )
            ),
        )

    # A payment the user stopped paying (0047 ``ends_on``) before any date
    # from today on is no longer coming up: it is not listed.
    scheduled_recurring = [
        found
        for found in (item(r) for r in pending if r.recurrence in REPEATING)
        if found.next_date is not None
    ]
    upcoming_one_time = [
        item(r)
        for r in pending
        if r.recurrence not in REPEATING
        and ctx.today <= r.scheduled_date <= horizon
        and (r.ends_on is None or r.scheduled_date < r.ends_on)
    ]

    lookback_start = ctx.today - timedelta(days=MARKED_LOOKBACK_DAYS - 1)
    lower, upper = utc_window(lookback_start, ctx.today, ctx.timezone)
    rows = (
        db.query(
            Transaction.spent_at,
            Transaction.amount,
            Transaction.category,
            Transaction.merchant,
        )
        .filter(
            Transaction.user_id == ctx.user_id,
            Transaction.deleted_at.is_(None),
            Transaction.is_recurring.is_(True),
            Transaction.spent_at >= lower,
            Transaction.spent_at < upper,
        )
        .order_by(Transaction.spent_at.desc())
        .all()
    )
    grouped: dict = {}
    for spent_at, amount, category, merchant in rows:
        merchant_label = (merchant or "").strip()
        key = (merchant_label.casefold() or category, category)
        if key not in grouped:
            grouped[key] = {
                "label": merchant_label or category,
                "category": category,
                "last_amount": Decimal(str(amount)),
                "last_date": local_day_of(spent_at, ctx.timezone),
                "occurrences": 0,
            }
        grouped[key]["occurrences"] += 1
    marked = sorted(
        (MarkedRecurring(**values) for values in grouped.values()),
        key=lambda m: (m.last_date, m.label),
        reverse=True,
    )
    return RecurringView(
        scheduled_recurring=scheduled_recurring,
        upcoming_one_time=upcoming_one_time,
        marked_recurring=marked,
        lookback_start=lookback_start,
    )

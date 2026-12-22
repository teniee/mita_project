"""What the user said about their saved payments, and what a review would do.

Owner brief 2026-12-18 (§4): a saved payment the user never had ("a rent of
700 I do not pay") must be correctable — owner-bound, by its exact ref, with a
date, a version check, a preview of the effect, a confirmation, idempotency,
and an undo — for every saved payment, never by a special case for rent.

Two things are kept apart:

* **origin** — who wrote the row (``scheduled_expenses.origin``: the app,
  ChatGPT, or unknown — 0045, untouched here);
* **reliability** — what the user confirmed, derived from
  ``mcp_obligation_reviews`` (0047) on every read, never stored on the row:
  ``user_stated`` (saved from the user's words), ``user_confirmed`` (confirmed,
  corrected or changed in a review), ``rejected`` (not theirs), ``ended``
  (stopped from a date) — and ``unconfirmed`` when no review exists, which is
  every row saved before 2.12. Nothing is ever stamped in bulk.

Read-only: nothing here writes (the tools' read scope enforces it).
"""

from __future__ import annotations

import calendar
import hashlib
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    McpObligationReview,
    ObligationPayment,
    ScheduledExpense,
    Transaction,
)
from app.mcp.queries.periods import UserContext
from app.services.monthly_obligations import (
    MONTHLY,
    WEEKLY,
    due_dates_in_month,
    next_due_on_or_after,
)
from app.services.obligation_lines import bill_key

ZERO = Decimal("0.00")

# reliability, derived (never stored on the row)
UNCONFIRMED = "unconfirmed"
USER_STATED = "user_stated"
USER_CONFIRMED = "user_confirmed"
REJECTED = "rejected"
ENDED = "ended"

RELIABILITY_OF_ACTION = {
    "stated": USER_STATED,
    "confirmed": USER_CONFIRMED,
    "corrected": USER_CONFIRMED,
    "changed": USER_CONFIRMED,
    "not_mine": REJECTED,
    "stopped": ENDED,
}
# what an undo reverts: a decision, never the "stated" record of a save
UNDOABLE = ("confirmed", "corrected", "changed", "not_mine", "stopped")


@dataclass(frozen=True)
class Terms:
    """A saved payment's own columns — what a review shows and an undo
    restores."""

    amount: Decimal
    name: Optional[str]
    category: str
    recurrence: Optional[str]
    first_date: date
    day_of_month: Optional[int]
    ends_on: Optional[date]
    status: str

    def as_json(self) -> Dict[str, object]:
        return {
            "amount": str(self.amount),
            "name": self.name,
            "category": self.category,
            "recurrence": self.recurrence,
            "first_date": self.first_date.isoformat(),
            "day_of_month": self.day_of_month,
            "ends_on": self.ends_on.isoformat() if self.ends_on else None,
            "status": self.status,
        }

    @staticmethod
    def from_json(data: Dict[str, object]) -> "Terms":
        ends = data.get("ends_on")
        return Terms(
            amount=Decimal(str(data["amount"])),
            name=data.get("name"),  # type: ignore[arg-type]
            category=str(data["category"]),
            recurrence=data.get("recurrence"),  # type: ignore[arg-type]
            first_date=date.fromisoformat(str(data["first_date"])),
            day_of_month=data.get("day_of_month"),  # type: ignore[arg-type]
            ends_on=date.fromisoformat(str(ends)) if ends else None,
            status=str(data["status"]),
        )

    def dates_in(self, year: int, month: int) -> List[date]:
        if self.status != "pending":
            return []
        return due_dates_in_month(
            self.first_date,
            self.recurrence,
            year,
            month,
            self.day_of_month,
            None,
            self.ends_on,
        )


def terms_of(row: ScheduledExpense) -> Terms:
    return Terms(
        amount=Decimal(str(row.amount)).quantize(Decimal("0.01")),
        name=(row.merchant or "").strip() or None,
        category=row.category,
        recurrence=row.recurrence,
        first_date=row.scheduled_date,
        day_of_month=row.day_of_month,
        ends_on=row.ends_on,
        status=row.status,
    )


def row_version(row: ScheduledExpense) -> str:
    """A digest of everything a review reads: a review applies only to the
    row it showed the user (any change in between → review again)."""
    t = terms_of(row)
    text = "|".join(
        str(part)
        for part in (
            row.id,
            t.amount,
            t.name,
            t.category,
            t.recurrence,
            t.first_date,
            t.day_of_month,
            t.ends_on,
            t.status,
        )
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


def owned_any(
    db: Session, ctx: UserContext, obligation_id: Optional[UUID]
) -> Optional[ScheduledExpense]:
    """The user's own saved payment in any status (an undo may restore a
    cancelled one), never a deleted one, never another user's."""
    if obligation_id is None:
        return None
    return db.execute(
        select(ScheduledExpense).where(
            ScheduledExpense.id == obligation_id,
            ScheduledExpense.user_id == ctx.user_id,
            ScheduledExpense.deleted_at.is_(None),
        )
    ).scalar_one_or_none()


def reviews_of(
    db: Session, user_id: UUID, obligation_ids: Optional[Sequence[UUID]] = None
) -> List[McpObligationReview]:
    query = select(McpObligationReview).where(McpObligationReview.user_id == user_id)
    if obligation_ids is not None:
        query = query.where(
            McpObligationReview.scheduled_expense_id.in_(obligation_ids)
        )
    return list(
        db.execute(
            query.order_by(McpObligationReview.created_at, McpObligationReview.id)
        ).scalars()
    )


def reliability_by_obligation(
    db: Session, user_id: UUID, obligation_ids: Optional[Sequence[UUID]] = None
) -> Dict[UUID, str]:
    """The latest decision not undone, per saved payment; absent =
    ``unconfirmed``."""
    found: Dict[UUID, str] = {}
    for review in reviews_of(db, user_id, obligation_ids):
        if review.undone_at is not None or review.action == "undone":
            continue
        found[review.scheduled_expense_id] = RELIABILITY_OF_ACTION.get(
            review.action, UNCONFIRMED
        )
    return found


def latest_undoable(
    db: Session, user_id: UUID, obligation_id: UUID
) -> Optional[McpObligationReview]:
    latest = None
    for review in reviews_of(db, user_id, [obligation_id]):
        if review.undone_at is None and review.action in UNDOABLE:
            latest = review
    return latest


def unconfirmed_pending(db: Session, ctx: UserContext) -> List[ScheduledExpense]:
    """Saved payments still running that nobody confirmed (no review row) —
    the conflicts the setup asks about once (§4: "MITA has a saved rent
    payment of 700 €. Is it still current?")."""
    rows = list(
        db.execute(
            select(ScheduledExpense)
            .where(
                ScheduledExpense.user_id == ctx.user_id,
                ScheduledExpense.deleted_at.is_(None),
                ScheduledExpense.status == "pending",
            )
            .order_by(ScheduledExpense.scheduled_date, ScheduledExpense.id)
        ).scalars()
    )
    if not rows:
        return []
    known = reliability_by_obligation(db, ctx.user_id, [r.id for r in rows])
    found = []
    for row in rows:
        if row.id in known:
            continue
        upcoming = next_due_on_or_after(
            row.scheduled_date,
            row.recurrence,
            ctx.today,
            row.day_of_month,
            row.origin,
            row.ends_on,
        )
        # a one-time payment already past, or one that has ended, asks nothing
        if upcoming is None or (
            row.recurrence not in (MONTHLY, WEEKLY) and upcoming < ctx.today
        ):
            continue
        found.append(row)
    return found


def linked_payments(
    db: Session, user_id: UUID, obligation_id: UUID
) -> Tuple[int, Decimal, List[date]]:
    """``(count, total, due dates paid)`` of the non-deleted expenses linked
    to a saved payment (the rule ``obligation_lines.payments_for_due_dates``
    reads), whenever they were recorded."""
    rows = db.execute(
        select(ObligationPayment.due_date, Transaction.amount)
        .join(Transaction, Transaction.id == ObligationPayment.transaction_id)
        .where(
            ObligationPayment.user_id == user_id,
            ObligationPayment.scheduled_expense_id == obligation_id,
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
        )
    ).all()
    total = sum((Decimal(str(a)) for _d, a in rows), ZERO)
    return len(rows), total, sorted({d for d, _a in rows})


def first_on_or_after(
    recurrence: Optional[str], day_of_month: Optional[int], weekday: int, start: date
) -> date:
    """The first date on or after ``start`` that a payment with this rule is
    due on: a monthly one on its day (the month's last day when shorter), a
    weekly one on its weekday."""
    if recurrence == WEEKLY:
        return start + timedelta(days=(weekday - start.weekday()) % 7)
    if recurrence == MONTHLY and day_of_month is not None:
        year, month = start.year, start.month
        for _ in range(2):
            last = calendar.monthrange(year, month)[1]
            candidate = date(year, month, min(day_of_month, last))
            if candidate >= start:
                return candidate
            year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return start


def bill_line(obligation_id: UUID) -> str:
    return bill_key(obligation_id)


__all__ = [
    "ENDED",
    "REJECTED",
    "Terms",
    "UNCONFIRMED",
    "USER_CONFIRMED",
    "USER_STATED",
    "bill_line",
    "first_on_or_after",
    "latest_undoable",
    "linked_payments",
    "owned_any",
    "reliability_by_obligation",
    "row_version",
    "terms_of",
    "unconfirmed_pending",
]

"""Correcting a saved payment: confirm, correct, change from a date, not mine,
stop from a date — and undo (owner brief 2026-12-18, §4).

Two steps, like the budget: ``review_recurring_expense`` shows exactly what
will change and seals it in a token (``plan_review``, read-only); the user
confirms; ``apply_recurring_expense_review`` applies it (``apply``) under the
user's ledger lock, only if the row is still the one the review showed
(``row_version``), once per idempotency key.

What a review never does:

* touch another user's row (refs are sealed to the user; ``owned_any``);
* delete a saved payment, an expense or a link — "not mine" cancels the row
  (it stays, so an undo can restore it) and a denial is never a payment;
* free money by itself — a payment reviewed away keeps the money the month's
  saved plan set aside for it until the user saves a corrected plan
  (``obligation_lines.commitments_for(reviewed_away=…)``);
* leave a linked expense pointing at a date the payment no longer has — a
  change that would is refused, and ChatGPT asks to unlink first;
* write ``origin = 'app'`` — a successor is ChatGPT's (``chatgpt``), so the
  legacy processor never fires it.

"Wrong from the start" (``correct``, ``not_mine``) and "changed or stopped
from a date" (``change_from``, ``stop_from``) are different actions: the
first rewrites the payment's own terms, the second ends it on that date
(``ends_on``) and, for a change, starts a successor on its first due date
from then.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from typing import Dict, List, Optional
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.db.models import McpObligationReview, ScheduledExpense
from app.mcp.errors import ValidationError
from app.mcp.queries import obligation_reviews as reviews
from app.mcp.queries.obligation_reviews import Terms
from app.mcp.queries.periods import UserContext
from app.services.core.engine.expense_tracker import lock_user_ledger
from app.services.monthly_obligations import CHATGPT_ORIGIN, MONTHLY, WEEKLY

ACTIONS = ("confirm", "correct", "change_from", "not_mine", "stop_from", "undo")
RECORDED_ACTION = {
    "confirm": "confirmed",
    "correct": "corrected",
    "change_from": "changed",
    "not_mine": "not_mine",
    "stop_from": "stopped",
    "undo": "undone",
}
SOURCE = "chatgpt_review"

NOT_FOUND = (
    "No saved payment of this user matches this obligation_ref. Use "
    "get_recurring_expenses to find it."
)
CHANGED = (
    "This saved payment changed after the review was shown. Review it again "
    "with review_recurring_expense and show the user the new effect."
)


@dataclass(frozen=True)
class ReviewPlan:
    """What one review will do, computed from the row and the request only."""

    action: str
    obligation_id: UUID
    version: str
    before: Terms
    after: Terms
    successor: Optional[Terms] = None
    effective_from: Optional[date] = None
    undo_review_id: Optional[UUID] = None
    undo_successor_id: Optional[UUID] = None

    def args(self) -> Dict[str, object]:
        """The request as the token carries it (no figures but the user's)."""
        return {
            "after": self.after.as_json(),
            "successor": self.successor.as_json() if self.successor else None,
            "effective_from": (
                self.effective_from.isoformat() if self.effective_from else None
            ),
            "undo": str(self.undo_review_id) if self.undo_review_id else None,
        }


def _clean_name(name: Optional[str]) -> Optional[str]:
    if name is None:
        return None
    text = " ".join(name.split())
    return text[:200] or None


def _links_on_dates_not_kept(
    db: Session, ctx: UserContext, row: ScheduledExpense, after: Terms
) -> List[date]:
    """Due dates with a linked expense that the new terms would no longer
    have: refused, so no link ever points at a date the payment lacks."""
    _count, _total, paid_dates = reviews.linked_payments(db, ctx.user_id, row.id)
    lost = []
    for due in paid_dates:
        if due not in after.dates_in(due.year, due.month):
            lost.append(due)
    return lost


def plan_review(
    db: Session,
    ctx: UserContext,
    row: ScheduledExpense,
    action: str,
    *,
    amount: Optional[Decimal] = None,
    name: Optional[str] = None,
    day_of_month: Optional[int] = None,
    effective_from: Optional[date] = None,
) -> ReviewPlan:
    if action not in ACTIONS:
        raise ValidationError("action must be one of: " + ", ".join(ACTIONS) + ".")
    before = reviews.terms_of(row)
    version = reviews.row_version(row)
    new_name = _clean_name(name)
    if action != "undo" and row.status != "pending":
        raise ValidationError(
            "This saved payment is no longer active (it was cancelled). To bring "
            "it back, review it with action 'undo'."
        )
    if action in ("confirm", "not_mine", "undo") and (
        amount is not None or new_name is not None or day_of_month is not None
    ):
        raise ValidationError(
            f"'{action}' takes no new amount, name or day: to change the payment "
            "use 'correct' (wrong from the start) or 'change_from' (from a date)."
        )
    if day_of_month is not None and before.recurrence != MONTHLY:
        raise ValidationError("day_of_month applies only to a monthly payment.")

    if action == "confirm":
        return ReviewPlan(action, row.id, version, before, before)

    if action == "not_mine":
        return ReviewPlan(
            action, row.id, version, before, replace(before, status="cancelled")
        )

    if action == "correct":
        if amount is None and new_name is None and day_of_month is None:
            raise ValidationError(
                "Say what was wrong from the start: the amount, the name or (for a "
                "monthly payment) the day of the month."
            )
        first = before.first_date
        new_day = before.day_of_month
        if day_of_month is not None:
            last = calendar.monthrange(first.year, first.month)[1]
            first = date(first.year, first.month, min(day_of_month, last))
            new_day = day_of_month
        after = replace(
            before,
            amount=amount if amount is not None else before.amount,
            name=new_name if new_name is not None else before.name,
            first_date=first,
            day_of_month=new_day,
        )
        if after == before:
            raise ValidationError("Nothing would change: these are its saved terms.")
        lost = _links_on_dates_not_kept(db, ctx, row, after)
        if lost:
            raise ValidationError(
                "Expenses are linked to due date(s) "
                + ", ".join(d.isoformat() for d in lost)
                + " that the corrected payment would not have. Unlink them first "
                '(update_transaction with obligation_ref "") or keep the day.'
            )
        return ReviewPlan(action, row.id, version, before, after)

    if action == "stop_from":
        start = effective_from or ctx.today
        if before.ends_on is not None and start >= before.ends_on:
            raise ValidationError(
                f"It already ends on {before.ends_on.isoformat()} (nothing is due "
                "from then)."
            )
        after = replace(before, ends_on=start)
        lost = _links_on_dates_not_kept(db, ctx, row, after)
        if lost:
            raise ValidationError(
                "Expenses are linked to due date(s) "
                + ", ".join(d.isoformat() for d in lost)
                + " on or after that date. Choose a later date, or unlink them "
                "first if they did not pay it."
            )
        return ReviewPlan(action, row.id, version, before, after, effective_from=start)

    if action == "change_from":
        if before.recurrence not in (MONTHLY, WEEKLY):
            raise ValidationError(
                "A one-time payment has one date: use 'correct' to change it."
            )
        if amount is None and new_name is None and day_of_month is None:
            raise ValidationError(
                "Say what changes from that date: the amount, the name or the day."
            )
        start = effective_from or ctx.today
        if start <= before.first_date:
            raise ValidationError(
                f"From its first date ({before.first_date.isoformat()}) on, the change "
                "covers the whole payment: use 'correct' (wrong from the start)."
            )
        if before.ends_on is not None and start >= before.ends_on:
            raise ValidationError(
                f"It ends on {before.ends_on.isoformat()}: nothing is due from then."
            )
        day = (
            day_of_month
            if day_of_month is not None
            else (before.day_of_month or before.first_date.day)
        )
        successor = Terms(
            amount=amount if amount is not None else before.amount,
            name=new_name if new_name is not None else before.name,
            category=before.category,
            recurrence=before.recurrence,
            first_date=reviews.first_on_or_after(
                before.recurrence,
                day if before.recurrence == MONTHLY else None,
                before.first_date.weekday(),
                start,
            ),
            day_of_month=day if before.recurrence == MONTHLY else None,
            ends_on=None,
            status="pending",
        )
        if (successor.amount, successor.name, successor.day_of_month) == (
            before.amount,
            before.name,
            before.day_of_month
            or (before.first_date.day if before.recurrence == MONTHLY else None),
        ):
            raise ValidationError("Nothing would change from that date.")
        after = replace(before, ends_on=start)
        lost = _links_on_dates_not_kept(db, ctx, row, after)
        if lost:
            raise ValidationError(
                "Expenses are linked to due date(s) "
                + ", ".join(d.isoformat() for d in lost)
                + " on or after that date. Choose a later date, or unlink them "
                "first if they did not pay it."
            )
        return ReviewPlan(
            action,
            row.id,
            version,
            before,
            after,
            successor=successor,
            effective_from=start,
        )

    # undo: restore what the latest decision found
    review = reviews.latest_undoable(db, ctx.user_id, row.id)
    if review is None or review.before is None:
        raise ValidationError(
            "There is no review of this saved payment to undo (a payment saved "
            "from the user's words is not a review)."
        )
    restored = Terms.from_json(review.before)
    if review.successor_id is not None:
        count, _total, _dates = reviews.linked_payments(
            db, ctx.user_id, review.successor_id
        )
        if count:
            raise ValidationError(
                "Expenses are linked to the payment that replaced it from "
                f"{review.effective_from.isoformat() if review.effective_from else 'then'}"
                ": unlink them first if the change should be undone."
            )
    return ReviewPlan(
        action,
        row.id,
        version,
        before,
        restored,
        undo_review_id=review.id,
        undo_successor_id=review.successor_id,
    )


@dataclass(frozen=True)
class Applied:
    action: str
    row: ScheduledExpense
    after: Terms
    successor_id: Optional[UUID]
    review_id: UUID


def _write_terms(row: ScheduledExpense, terms: Terms) -> None:
    row.amount = terms.amount
    row.merchant = terms.name
    row.scheduled_date = terms.first_date
    row.day_of_month = terms.day_of_month
    row.ends_on = terms.ends_on
    row.status = terms.status


def apply(
    db: Session,
    ctx: UserContext,
    row: ScheduledExpense,
    plan: ReviewPlan,
    now: datetime,
) -> Applied:
    """Apply a plan computed under the ledger lock from the same row version.
    The caller holds the lock, checked the version and commits."""
    review_id = uuid4()
    successor_id: Optional[UUID] = None
    if plan.action == "confirm":
        pass
    elif plan.action == "undo":
        _write_terms(row, plan.after)
        if plan.undo_successor_id is not None:
            successor = db.get(ScheduledExpense, plan.undo_successor_id)
            if successor is not None and successor.user_id == ctx.user_id:
                successor.status = "cancelled"
        undone = db.get(McpObligationReview, plan.undo_review_id)
        if undone is not None and undone.user_id == ctx.user_id:
            undone.undone_at = now
    else:
        _write_terms(row, plan.after)
        if plan.successor is not None:
            s = plan.successor
            successor = ScheduledExpense(
                user_id=ctx.user_id,
                category=s.category,
                amount=s.amount,
                scheduled_date=s.first_date,
                merchant=s.name,
                recurrence=s.recurrence,
                day_of_month=s.day_of_month,
                origin=CHATGPT_ORIGIN,
                status="pending",
            )
            db.add(successor)
            db.flush()
            successor_id = successor.id
    db.add(
        McpObligationReview(
            id=review_id,
            user_id=ctx.user_id,
            scheduled_expense_id=row.id,
            action=RECORDED_ACTION[plan.action],
            source=SOURCE,
            effective_from=plan.effective_from,
            before=plan.before.as_json(),
            after=plan.after.as_json(),
            successor_id=successor_id,
            undoes_id=plan.undo_review_id,
            created_at=now,
        )
    )
    if successor_id is not None:
        # the user confirmed the new terms in this review
        db.add(
            McpObligationReview(
                user_id=ctx.user_id,
                scheduled_expense_id=successor_id,
                action="confirmed",
                source=SOURCE,
                effective_from=plan.effective_from,
                before=None,
                after=plan.successor.as_json() if plan.successor else None,
                created_at=now,
            )
        )
    db.flush()
    return Applied(plan.action, row, plan.after, successor_id, review_id)


def record_stated(db: Session, ctx: UserContext, row: ScheduledExpense, now) -> None:
    """A payment saved from the user's own words (``add_recurring_expense``):
    its provenance, without the conversation."""
    db.add(
        McpObligationReview(
            user_id=ctx.user_id,
            scheduled_expense_id=row.id,
            action="stated",
            source="chatgpt_add_recurring_expense",
            before=None,
            after=reviews.terms_of(row).as_json(),
            created_at=now,
        )
    )


def lock_and_check(
    db: Session, ctx: UserContext, obligation_id: UUID, version: str
) -> ScheduledExpense:
    lock_user_ledger(db, ctx.user_id)
    row = reviews.owned_any(db, ctx, obligation_id)
    if row is None:
        raise ValidationError(NOT_FOUND)
    db.refresh(row)
    if reviews.row_version(row) != version:
        raise ValidationError(CHANGED)
    return row


__all__ = [
    "ACTIONS",
    "Applied",
    "CHANGED",
    "NOT_FOUND",
    "ReviewPlan",
    "apply",
    "lock_and_check",
    "plan_review",
    "record_stated",
]

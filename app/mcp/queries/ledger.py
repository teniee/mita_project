"""The ledger: non-deleted transactions, bucketed by the user's local day.

This is the only place the MCP service reads spend from. It mirrors the
filter and bucketing ``rebuild_month_plan`` uses to accrue
``daily_plan.spent_amount`` (``deleted_at IS NULL``, ``local_day_of``), so
budget figures here equal what the app shows once its plan cache is current —
and stay correct when that cache lags.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Dict, List, Optional, Set, Tuple
from uuid import UUID

from sqlalchemy import Date, and_, cast, func, or_
from sqlalchemy.orm import Session

from app.db.models import ObligationPayment, Transaction
from app.mcp.queries.budget_lines import AskedCategory, shown_on_own_line
from app.mcp.queries.periods import UserContext, utc_window
from app.services.core.engine.expense_tracker import _safe_zone, local_day_of
from app.services.expense_lines import LineMap
from app.services.obligation_lines import PaymentLink, plan_line_of

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class LedgerEntry:
    day: date  # user-local calendar day
    amount: Decimal
    currency: str
    category: str
    merchant: Optional[str]
    # For opaque references and keyset paging only; never serialized as-is.
    transaction_id: Optional[UUID] = None
    spent_at: Optional[datetime] = None
    one_off: Optional[bool] = None
    included_in_balance: Optional[bool] = None


@dataclass(frozen=True)
class LedgerPage:
    entries: List[LedgerEntry]
    has_more: bool
    matching_count: int
    matching_total: Decimal
    other_currencies: Tuple[str, ...]  # recorded currencies other than the user's


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _base_query(db: Session, ctx: UserContext, start: date, end: date):
    lower, upper = utc_window(start, end, ctx.timezone)
    return db.query(Transaction).filter(
        Transaction.user_id == ctx.user_id,
        Transaction.deleted_at.is_(None),
        Transaction.spent_at >= lower,
        Transaction.spent_at < upper,
    )


def list_entries(
    db: Session,
    ctx: UserContext,
    start: date,
    end: date,
    *,
    category: Optional[AskedCategory] = None,
    merchant: Optional[str] = None,
    limit: int = 50,
    after: Optional[Tuple[datetime, UUID]] = None,
) -> LedgerPage:
    """Newest first, ordered by (spent_at, id) — a total order, so paging with
    ``after`` (the last row of the previous page) never skips or repeats a
    row. Count and total always cover ALL matching rows, not the page."""
    query = _base_query(db, ctx, start, end)
    if category is not None:
        query = query.filter(category.condition())
    if merchant:
        query = query.filter(
            Transaction.merchant.ilike(f"%{_escape_like(merchant)}%", escape="\\")
        )

    count, total = query.with_entities(
        func.count(Transaction.id), func.coalesce(func.sum(Transaction.amount), 0)
    ).one()

    page_query = query
    if after is not None:
        after_at, after_id = after
        page_query = page_query.filter(
            or_(
                Transaction.spent_at < after_at,
                and_(Transaction.spent_at == after_at, Transaction.id < after_id),
            )
        )
    rows = (
        page_query.with_entities(
            Transaction.spent_at,
            Transaction.amount,
            Transaction.currency,
            Transaction.category,
            Transaction.merchant,
            Transaction.id,
            Transaction.one_off,
            Transaction.included_in_balance,
        )
        .order_by(Transaction.spent_at.desc(), Transaction.id.desc())
        .limit(limit + 1)
        .all()
    )
    entries = [
        LedgerEntry(
            day=local_day_of(spent_at, ctx.timezone),
            amount=Decimal(str(amount)),
            currency=(currency or ctx.currency).upper(),
            category=category_name,
            merchant=(merchant_name or "").strip() or None,
            transaction_id=txn_id,
            spent_at=spent_at,
            one_off=one_off,
            included_in_balance=included,
        )
        for spent_at, amount, currency, category_name, merchant_name, txn_id, one_off, included in rows[
            :limit
        ]
    ]
    return LedgerPage(
        entries=entries,
        has_more=len(rows) > limit,
        matching_count=int(count),
        matching_total=Decimal(str(total)),
        other_currencies=_other_currencies(query, ctx),
    )


@dataclass(frozen=True)
class CategoryTotal:
    category: str
    total: Decimal
    count: int


def totals_by_category(
    db: Session,
    ctx: UserContext,
    start: date,
    end: date,
    *,
    own_currency_only: bool = False,
) -> List[CategoryTotal]:
    """``own_currency_only``: only expenses in the user's currency (or with
    none: the ledger's default) — for an average MITA compares with a plan,
    since it converts nothing."""
    query = _base_query(db, ctx, start, end)
    if own_currency_only:
        query = query.filter(
            or_(
                Transaction.currency.is_(None),
                func.upper(Transaction.currency) == ctx.currency,
            )
        )
    rows = (
        query.with_entities(
            Transaction.category,
            func.coalesce(func.sum(Transaction.amount), 0),
            func.count(Transaction.id),
        )
        .group_by(Transaction.category)
        .all()
    )
    totals = [
        CategoryTotal(category=c, total=Decimal(str(t)), count=int(n))
        for c, t, n in rows
    ]
    return sorted(totals, key=lambda item: (-item.total, item.category))


def on_one_line(
    db: Session, ctx: UserContext, totals: List[CategoryTotal]
) -> List[CategoryTotal]:
    """The totals as a person reads them: MITA's category and the user's own
    line that takes its place are one row (``budget_lines.shown_on_own_line``)."""
    own_line = shown_on_own_line(db, ctx, {t.category for t in totals})
    if not own_line:
        return totals
    rows: Dict[str, CategoryTotal] = {}
    for t in totals:
        name = own_line.get(t.category, t.category)
        so_far = rows.get(name, CategoryTotal(name, ZERO, 0))
        rows[name] = CategoryTotal(name, so_far.total + t.total, so_far.count + t.count)
    return sorted(rows.values(), key=lambda item: (-item.total, item.category))


class SpendByLine(dict):
    """``{(local day, line): amount}`` plus, per line, the expense categories
    counted on it (``sources``: Fuel ← ``gas``) — what ``category_codes``
    names, since the spending is keyed by its line (``expense_lines``)."""

    def __init__(self) -> None:
        super().__init__()
        self.sources: Dict[str, Set[str]] = defaultdict(set)


def spend_by_day_and_category(
    db: Session,
    ctx: UserContext,
    start: date,
    end: date,
    *,
    keyed: bool = False,
    lines: Optional[LineMap] = None,
) -> Dict[Tuple[date, str], Decimal]:
    """Ledger spend keyed exactly as ``rebuild_month_plan`` keys plan rows
    (``obligation_lines.plan_line_of``): an expense the user linked to a
    saved payment counts on that payment's own line when the month keeps
    one (``keyed``), every other expense on the month's line for its
    category (``lines``: ``expense_lines.LineMap`` — fuel recorded as
    ``gas`` on the Fuel line), else its category."""
    rows = (
        _base_query(db, ctx, start, end)
        .outerjoin(
            ObligationPayment,
            and_(
                ObligationPayment.transaction_id == Transaction.id,
                ObligationPayment.user_id == ctx.user_id,
            ),
        )
        .with_entities(
            Transaction.spent_at,
            Transaction.category,
            Transaction.amount,
            ObligationPayment.scheduled_expense_id,
            ObligationPayment.due_date,
        )
        .all()
    )
    totals = SpendByLine()
    for spent_at, category, amount, obligation_id, due in rows:
        if category:
            link = PaymentLink(obligation_id, due) if obligation_id else None
            line = plan_line_of(category, link, keyed, lines)
            key = (local_day_of(spent_at, ctx.timezone), line)
            totals[key] = totals.get(key, ZERO) + Decimal(str(amount or 0))
            totals.sources[line].add(category)
    return totals


def unlinked_daily_totals(
    db: Session, ctx: UserContext, start: date, end: date
) -> Dict[Tuple[date, str], Decimal]:
    """Per local day and category, what the user spent on everyday things —
    every non-deleted expense NOT linked to a saved payment (a bill payment is
    never everyday spending) and recorded in the user's own currency (or with
    none: the ledger's default) — summed in SQL by local day, as ``history``
    aggregates by local month (2.11 history and cadence). An expense in
    another currency is never added in: MITA converts nothing, and this sum
    can become a line's amount (independent review 2026-12-02)."""
    zone = _safe_zone(ctx.timezone).key
    local_day = cast(func.timezone(zone, Transaction.spent_at), Date).label("day")
    rows = (
        _base_query(db, ctx, start, end)
        .outerjoin(
            ObligationPayment,
            and_(
                ObligationPayment.transaction_id == Transaction.id,
                ObligationPayment.user_id == ctx.user_id,
            ),
        )
        .filter(
            ObligationPayment.transaction_id.is_(None),
            or_(
                Transaction.currency.is_(None),
                func.upper(Transaction.currency) == ctx.currency,
            ),
        )
        .with_entities(local_day, Transaction.category, func.sum(Transaction.amount))
        .group_by(local_day, Transaction.category)
        .all()
    )
    return {
        (day, category): Decimal(str(total))
        for day, category, total in rows
        if category and total is not None
    }


def other_currencies_in_range(
    db: Session, ctx: UserContext, start: date, end: date
) -> Tuple[str, ...]:
    return _other_currencies(_base_query(db, ctx, start, end), ctx)


def _other_currencies(query, ctx: UserContext) -> Tuple[str, ...]:
    """Recorded transaction currencies that differ from the user's currency.

    MITA aggregates every amount in the user's currency without conversion;
    a different recorded code is surfaced so ChatGPT can say so instead of
    silently presenting a mixed sum.
    """
    rows = (
        query.with_entities(func.upper(Transaction.currency))
        .filter(
            Transaction.currency.isnot(None),
            func.upper(Transaction.currency) != ctx.currency,
        )
        .distinct()
        .all()
    )
    return tuple(sorted(c for (c,) in rows if c))


def first_expense_day(db: Session, ctx: UserContext) -> Optional[date]:
    """Local day of the user's earliest recorded (non-deleted) expense — where
    their MITA history starts. None when nothing is recorded."""
    earliest = (
        db.query(func.min(Transaction.spent_at))
        .filter(Transaction.user_id == ctx.user_id, Transaction.deleted_at.is_(None))
        .scalar()
    )
    return local_day_of(earliest, ctx.timezone) if earliest is not None else None

"""Reconstruct what is on hand without editing the budget or creating ledger rows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy import select

from app.db.models import Checkpoint, McpUserProfile, Receipt, Transaction
from app.mcp.errors import ValidationError
from app.mcp.queries.periods import month_days
from app.services.core.engine.expense_tracker import local_day_of, local_day_start_utc
from app.services.financial_features import enabled
from app.services.monthly_obligations import dated_obligations
from app.services.monthly_plan_service import month_plan_rows
from app.services.obligation_lines import (
    occurrence_line,
    paid_by_occurrence,
    payments_for_due_dates,
)

ZERO = Decimal("0.00")


def value(x):
    return None if x is None else format(x, ".2f")


def require_pilot(ctx):
    if not enabled("MONEY_ON_HAND", ctx):
        raise ValidationError(
            "Balance and receipt entry is limited to the synthetic pilot. Nothing saved."
        )
    if not ctx.currency_confirmed or not ctx.timezone_confirmed:
        raise ValidationError(
            "Confirm the currency and timezone in the financial profile first."
        )


def boundary(db, ctx, day, answer, instant=None):
    """No clock is inferred for an expense entered today or backdated."""
    if not enabled("MONEY_ON_HAND", ctx):
        if answer is not None:
            require_pilot(ctx)
        return None, None
    checks = db.scalars(
        select(Checkpoint)
        .where(
            Checkpoint.user_id == ctx.user_id,
            Checkpoint.complete.is_(True),
            Checkpoint.cancelled_at.is_(None),
            Checkpoint.day == day,
            Checkpoint.currency == ctx.currency,
            Checkpoint.zone == ctx.timezone,
        )
        .order_by(Checkpoint.checked_at.desc(), Checkpoint.recorded_at.desc())
    ).all()
    if not checks:
        if answer is not None:
            raise ValidationError(
                "There is no full balance check on that date. Omit included_in_balance."
            )
        return None, None
    if instant is not None:
        included = instant <= checks[0].checked_at
        if answer is not None and answer != included:
            raise ValidationError(
                "The time and balance answer disagree. Confirm the time."
            )
        return checks[0].id, included
    if answer is None:
        raise ValidationError(
            "Was this already included in the balance you reported on "
            + day.isoformat()
            + "? Send included_in_balance. Nothing was saved."
        )
    return checks[0].id, answer


@dataclass(frozen=True)
class Movement:
    day: date
    amount: Decimal
    currency: str
    boundary: object
    included: Optional[bool]
    instant: object = None


def after(row, check, order):
    if row.day != check.day:
        return row.day > check.day
    if row.instant is not None:
        return row.instant > check.checked_at
    if row.boundary is None:
        # The check was reported after this record already existed.
        return False
    if row.boundary == check.id:
        return not row.included
    if row.boundary not in order:
        return None
    if order[row.boundary] < order[check.id]:
        return False
    if row.included:
        # No evidence which of two earlier checks already covered it.
        return None
    return True


def reconcile(checks, rows):
    """Recalculate even the preceding interval on every read. No adjustment entry."""
    current = checks[-1]
    prior = checks[-2] if len(checks) > 1 else None
    order = {c.id: i for i, c in enumerate(checks)}
    balance = current.amount
    expected = prior.amount if prior else None
    for movement in rows:
        subsequent = after(movement, current, order)
        if subsequent is None or (subsequent and movement.currency != current.currency):
            return None, None
        if subsequent:
            balance += movement.amount
        elif prior and expected is not None:
            between = after(movement, prior, order)
            if between is None or (between and movement.currency != prior.currency):
                expected = None
            elif between:
                expected += movement.amount
    return balance, current.amount - expected if expected is not None else None


def movements(db, ctx, start):
    for t in db.scalars(
        select(Transaction).where(
            Transaction.user_id == ctx.user_id,
            Transaction.deleted_at.is_(None),
            Transaction.spent_at >= local_day_start_utc(start, ctx.timezone),
            Transaction.spent_at
            < local_day_start_utc(ctx.today + timedelta(days=1), ctx.timezone),
        )
    ):
        yield Movement(
            local_day_of(t.spent_at, ctx.timezone),
            -t.amount,
            (t.currency or ctx.currency).upper(),
            t.balance_boundary_id,
            t.included_in_balance,
        )
    for r in db.scalars(
        select(Receipt).where(
            Receipt.user_id == ctx.user_id,
            Receipt.cancelled_at.is_(None),
            Receipt.day >= start,
            Receipt.day <= ctx.today,
        )
    ):
        yield Movement(
            r.day, r.amount, r.currency, r.boundary_id, r.included, r.received_at
        )


def limits(balance, savings, bills, purchases, plan):
    free = balance - savings - bills - purchases
    return free, max(ZERO, -free), None if plan is None else max(ZERO, min(free, plan))


def obligations(db, ctx, first, through, forecast, keyed):
    """Sum by occurrence. The residual on a legacy bill with no due day stays held."""
    _, end = month_days(first.year, first.month)
    paid = paid_by_occurrence(payments_for_due_dates(db, ctx.user_id, first, end))
    held = ZERO
    known = {}
    for bill in dated_obligations(db, ctx.user_id, first.year, first.month):
        due = max(ZERO, bill.amount - paid.get((bill.obligation_id, bill.day), ZERO))
        key = occurrence_line(bill, keyed)
        known[key] = known.get(key, ZERO) + due
        if bill.day <= through:
            held += due
    if forecast:
        for key, amount in forecast.held_by_bill.items():
            held += max(ZERO, amount - known.get(key, ZERO))
    return held


def summary(db, ctx, forecast, view):
    from app.mcp.queries import plan
    from app.mcp.schemas import CashOut
    from app.services.forecast_evidence import evidence

    today = ctx.today
    profile = db.get(McpUserProfile, ctx.user_id)
    payday = profile.next_income_date if profile else None
    valid = payday and payday >= today
    through = payday if valid else today + timedelta(days=29)
    through = min(through, today + timedelta(days=365))
    start, end = month_days(today.year, today.month)
    cursor = start
    bills = purchases = month_orders = ZERO
    gap = ZERO
    breakdown = []
    covered = end if forecast else None
    missing = not forecast
    while cursor <= through:
        y, m = cursor.year, cursor.month
        last = month_days(y, m)[1]
        forecast_here = forecast
        local = view
        if cursor != start:
            local = plan.month_plan(db, ctx, y, m)
            forecast_here = None
            if local.generated:
                forecast_here = plan.plan_forecast(
                    ctx,
                    y,
                    m,
                    local,
                    plan.month_spent(db, ctx, y, m, local),
                    plan.commitments_from(db, ctx, y, m, local),
                )
                if not missing:
                    covered = last
            else:
                missing = True
        bills += obligations(db, ctx, cursor, through, forecast_here, local.keyed)
        if local.generated and ("planned" in local.kinds.values() or local.once):
            ev = local.evidence or evidence(
                db,
                ctx.user_id,
                y,
                m,
                today,
                month_plan_rows(db, ctx.user_id, y, m),
                zone=ctx.timezone,
                currency=ctx.currency,
            )
            available_by_line = {}
            if cursor == start:
                figures = plan.line_figures(
                    local,
                    plan.month_spent(db, ctx, y, m, local),
                    plan.commitments_from(db, ctx, y, m, local),
                )
                costs = plan.month_money_of(figures, forecast)
                available_by_line = {k: v.available for k, v in costs.lines.items()}
            for p in ev.purchases:
                if cursor == start:
                    month_orders += p.outstanding
                if p.day <= through:
                    from app.mcp.categories import label

                    purchases += p.outstanding
                    room = p.funded
                    if cursor == start:
                        room = min(room, available_by_line.get(p.line, ZERO))
                        available_by_line[p.line] = (
                            available_by_line.get(p.line, ZERO) - room
                        )
                    gap += max(ZERO, p.outstanding - room)
                    breakdown.append(
                        dict(
                            day=p.day,
                            budget=label(p.line),
                            price=value(p.price),
                            remaining=value(p.outstanding),
                            funded=value(room),
                            shortfall=value(max(ZERO, p.outstanding - room)),
                        )
                    )
        cursor = last + timedelta(days=1)
    left = forecast.left_to_spend if forecast else None
    plan_cap = None if left is None else max(ZERO, left - month_orders)
    data = dict(
        currency=ctx.currency,
        as_of=today,
        month_remaining=value(left),
        plan_limit=value(plan_cap),
        next_income_date=payday,
        reserved_through=through,
        bills_due=value(bills),
        purchases_due=value(purchases),
        purchase_funding_gap=value(gap),
        reserved_purchases=breakdown,
        covered_through=min(covered, through) if covered else None,
        uncovered_from=(
            (max(today, covered + timedelta(days=1)) if covered else today)
            if missing
            else None
        ),
    )
    checks = db.scalars(
        select(Checkpoint)
        .where(Checkpoint.user_id == ctx.user_id, Checkpoint.cancelled_at.is_(None))
        .order_by(Checkpoint.checked_at.desc(), Checkpoint.recorded_at.desc())
    ).all()
    if not checks:
        return CashOut(
            **data,
            question="How much do you have across all the money you can use, including any savings held there?",
        )
    latest = checks[0]
    data.update(
        confirmed_amount=value(latest.amount),
        confirmed_at=latest.checked_at,
        confirmed_day=latest.day,
        confirmed_currency=latest.currency,
        complete=latest.complete,
        included_savings=value(latest.included_savings),
    )
    if not latest.complete:
        return CashOut(
            **data,
            question="What is the total across all the money you can use, including cash?",
        )
    if latest.currency != ctx.currency or latest.zone != ctx.timezone:
        return CashOut(
            **data,
            question="What is your current total in the currency and time zone now on your profile?",
        )
    comparable = []
    for c in checks:
        if c.currency != latest.currency or c.zone != latest.zone:
            break
        if c.complete:
            comparable.append(c)
    comparable.reverse()
    balance, discrepancy = reconcile(
        comparable,
        movements(db, ctx, comparable[-2 if len(comparable) > 1 else -1].day),
    )
    if balance is None:
        return CashOut(
            **data,
            question="A currency or same-day order is unclear. Can you confirm a new full balance?",
        )
    age = (today - latest.day).days
    data.update(
        calculated_balance=value(balance),
        difference=value(discrepancy),
        refresh_suggested=age >= 7,
    )
    if age >= 14 or age < 0:
        return CashOut(
            **data,
            question="Can you confirm today's balance before I suggest an amount?",
        )
    free, shortfall, cap = limits(
        balance, latest.included_savings, bills, purchases, plan_cap
    )
    data.update(
        balance_known=True, free_cash=value(free), cash_shortfall=value(shortfall)
    )
    if not valid:
        return CashOut(**data, question="When do you next expect to receive income?")
    if payday == today:
        return CashOut(
            **data,
            question="Did the expected income arrive yet? Bills due today are still protected.",
        )
    if missing or through != payday:
        return CashOut(
            **data,
            question="Can we confirm the missing budget period before calculating through payday?",
        )
    if age >= 7:
        data["question"] = (
            "Has the last confirmed balance changed beyond the recorded entries?"
        )
    return CashOut(
        **data,
        available=value(cap),
        available_through=min(end, payday - timedelta(days=1)),
    )

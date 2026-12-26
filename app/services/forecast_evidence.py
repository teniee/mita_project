"""Build the same ledger inputs for both forecast entry points."""

from datetime import date
from decimal import Decimal

from sqlalchemy import select

from app.core.category_priority import is_set_aside
from app.db.models import Transaction
from app.services.core.engine.budget_forecast_engine import is_bill_line
from app.services.core.engine.expense_tracker import (
    _next_month_start,
    local_day_of,
    local_day_start_utc,
    user_timezone_of,
)
from app.services.core.engine.forward_spend import (
    Evidence,
    Outflow,
    outstanding_purchases,
)
from app.services.core.engine.spending_schedule import (
    dates_are_stated,
    line_kinds_of,
    only_this_month_of,
    plan_saved_on,
    purchase_dates,
)
from app.services.expense_lines import month_line_map
from app.services.monthly_plan_service import base_planned_amount, budget_rows
from app.services.obligation_lines import (
    links_for_transactions,
    month_is_keyed,
    plan_line_of,
)
from app.services.spending_patterns import stored_patterns


def evidence(db, user_id, year, month, today, rows, *, zone=None, currency=None):
    zone = zone or user_timezone_of(db, user_id)
    first = date(year, month, 1)
    real = budget_rows(rows)
    base = {}
    for row in real:
        day = row.date.date() if hasattr(row.date, "date") else row.date
        key = (day, row.category or "")
        base[key] = base.get(key, Decimal(0)) + base_planned_amount(row)
    lines = month_line_map(db, user_id, {c for _, c in base}, first)
    keyed = month_is_keyed(r.category for r in rows)
    facts = db.execute(
        select(
            Transaction.id,
            Transaction.spent_at,
            Transaction.category,
            Transaction.amount,
            Transaction.one_off,
            Transaction.is_recurring,
            Transaction.currency,
        ).where(
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
            Transaction.spent_at >= local_day_start_utc(first, zone),
            Transaction.spent_at < local_day_start_utc(_next_month_start(first), zone),
        )
    ).all()
    links = links_for_transactions(db, user_id, [x.id for x in facts])
    expenses = []
    currencies = set()
    for x in facts:
        if x.currency:
            currencies.add(x.currency.upper())
        link = links.get(x.id)
        line = plan_line_of(x.category or "", link, keyed, lines)
        frequency = (
            x.one_off if x.one_off is not None else (False if x.is_recurring else None)
        )
        expenses.append(
            Outflow(
                local_day_of(x.spent_at, zone),
                line,
                Decimal(x.amount),
                frequency,
                bool(
                    link
                    or is_set_aside(line)
                    or is_bill_line(line)
                    or line.startswith("bill:")
                ),
            )
        )
    kinds = line_kinds_of(real)
    once = only_this_month_of(real)
    scheduled = {k for k, v in kinds.items() if v == "planned"}
    patterns = stored_patterns(db, user_id) if scheduled else {}
    orders = []
    for line in scheduled:
        dates = sorted(d for (d, c), a in base.items() if c == line and a > 0)
        pattern = once.get(line) or patterns.get(line)
        price = None
        if pattern and not dates_are_stated(pattern):
            # Spaced placeholders are not commitments on the chosen dates.
            continue
        if pattern and list(purchase_dates(pattern, year, month)) == dates:
            price = pattern.typical_amount
        for d in dates:
            held = base[d, line]
            orders.append((d, line, price or held, held, line in once))
    start = max(first, plan_saved_on(real) or first)
    return Evidence(
        start,
        today,
        tuple(expenses),
        outstanding_purchases(orders, expenses, today),
        frozenset(scheduled | set(once)),
        len(currencies | ({currency} if currency else set())) > 1,
    )

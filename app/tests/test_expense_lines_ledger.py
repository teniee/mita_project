"""F-2 in the shared ledger: an expense counts on the plan line it belongs to.

The mobile app's months (laid out by MITA's engine, no line kinds — "legacy")
go through the same ``rebuild_month_plan`` as ChatGPT's. Before
``app/services/expense_lines.py`` a fuel expense (category ``gas``) was
accrued on a ``gas`` row with no plan behind it, so the whole amount was
"overspending" the rebalancer covered from other lines, while the
``transport gas`` row of that day showed nothing spent. The app's forecast
(``GET /api/budget/forecast``) reads these rows' ``spent_amount``.

A legacy month keeps its per-date rule (owner decision 2026-11-03: months
laid out since 2.7.0 settle within the line; legacy months unchanged until
saved again): spending beyond the DATE's allocation of the line is covered
from other lines. The engine puts this profile's fuel on the 1st, 9th, 22nd
and 23rd (22.50 each).
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.db.models import DailyPlan, McpBudgetLine, Transaction, User
from app.services.core.engine.expense_tracker import rebuild_month_plan
from app.services.core.engine.realtime_rebalancer import REALTIME_ADJUSTMENT_KEY
from app.services.monthly_plan_service import (
    allocations_from_profile,
    month_bounds,
    month_calendar,
    replace_month_plan,
)

D = Decimal
AUG = (2026, 8)
FUEL_DAY = date(2026, 8, 9)  # 22.50 of fuel planned
NO_FUEL_DAY = date(2026, 8, 3)  # none planned


@pytest.fixture
def db_session():
    import app.core.session as session_module

    gen = session_module.get_db()
    db = next(gen)
    try:
        yield db
    finally:
        gen.close()


@pytest.fixture
def user(db_session):
    u = User(
        id=uuid4(),
        email=f"f2_{uuid4().hex[:10]}@mita.app",
        password_hash="hashed_password_123",
        has_onboarded=True,
        timezone="UTC",
        country="US",
        region="US",
        monthly_income=D("2000.00"),
    )
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    yield u
    db_session.rollback()
    db_session.query(Transaction).filter_by(user_id=u.id).delete()
    db_session.query(DailyPlan).filter_by(user_id=u.id).delete()
    db_session.query(McpBudgetLine).filter_by(user_id=u.id).delete()
    db_session.query(User).filter_by(id=u.id).delete()
    db_session.commit()


def _seed(db_session, user, lines=None, replaced=()):
    allocation = allocations_from_profile(
        monthly_income=D("2000"),
        savings_goal=D("500"),
        region="US",
        fixed_expenses={"rent": D("340")},
        manual_allocations=lines or {},
        replaced_buckets=replaced,
    )
    replace_month_plan(
        db_session,
        user.id,
        *AUG,
        month_calendar(*AUG, allocation.allocations),
    )
    db_session.commit()


def _rows(db_session, user):
    db_session.expire_all()
    start, end = month_bounds(*AUG)
    return (
        db_session.query(DailyPlan)
        .filter(
            DailyPlan.user_id == user.id,
            DailyPlan.date >= start,
            DailyPlan.date < end,
        )
        .all()
    )


def _day(row):
    return row.date.date() if hasattr(row.date, "date") else row.date


def _spend(db_session, user, category, amount, day=FUEL_DAY):
    db_session.add(
        Transaction(
            user_id=user.id,
            category=category,
            amount=D(amount),
            spent_at=datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc),
        )
    )
    db_session.commit()
    rebuild_month_plan(db_session, user.id, day)


def _moved(rows):
    return {
        r.category
        for r in rows
        if (r.plan_json or {}).get(REALTIME_ADJUSTMENT_KEY)
        and D(str((r.plan_json or {})[REALTIME_ADJUSTMENT_KEY])) < 0
    }


def _plan(rows):
    return {(_day(r), r.category): D(str(r.planned_amount)) for r in rows}


def _taken(rows):
    """What the rebalancer took from other lines (a negative sum)."""
    return sum(
        (
            D(str((r.plan_json or {})[REALTIME_ADJUSTMENT_KEY]))
            for r in rows
            if r.category != "transport gas"
            and (r.plan_json or {}).get(REALTIME_ADJUSTMENT_KEY)
        ),
        D("0"),
    )


def test_fuel_spending_is_accrued_on_the_fuel_line(db_session, user):
    _seed(db_session, user)
    before = _plan(_rows(db_session, user))
    assert before[(FUEL_DAY, "transport gas")] == D("22.50")
    # within the date's fuel allocation: nothing is covered by other lines
    # (before: all 22.50 was "unplanned gas" taken from them)
    _spend(db_session, user, "gas", "22.50")
    rows = _rows(db_session, user)
    assert not [r for r in rows if r.category == "gas"]
    today = {r.category: r for r in rows if _day(r) == FUEL_DAY}
    assert D(str(today["transport gas"].spent_amount)) == D("22.50")
    assert not _moved(rows)
    assert _plan(rows) == before


def test_only_spending_beyond_the_dates_fuel_is_covered_by_other_lines(
    db_session, user
):
    """55.00 of fuel on a date with 22.50 of it planned: 32.50 is beyond the
    date's fuel (before the rule: all 55.00 was)."""
    _seed(db_session, user)
    _spend(db_session, user, "gas", "55.00")
    rows = _rows(db_session, user)
    assert not [r for r in rows if r.category == "gas"]
    assert _taken(rows) == D("-32.50")


def test_a_legacy_month_keeps_its_per_date_rule(db_session, user):
    """Known limit, stated (docs/chatgpt-app/backend-findings.md F-2): on a
    date with no fuel planned, a legacy month covers the purchase from other
    lines — now on the Fuel line's own row, never a 'gas' row."""
    _seed(db_session, user)
    _spend(db_session, user, "gas", "55.00", NO_FUEL_DAY)
    rows = _rows(db_session, user)
    assert not [r for r in rows if r.category == "gas"]
    generated = [
        r for r in rows if _day(r) == NO_FUEL_DAY and r.category == "transport gas"
    ]
    assert [D(str(r.spent_amount)) for r in generated] == [D("55.00")]
    assert _taken(rows) == D("-55.00")


def test_fuel_counts_on_the_users_own_fuel_line(db_session, user):
    _seed(db_session, user, {"my:Fuel": D("200")}, ["transport gas"])
    db_session.add(
        McpBudgetLine(user_id=user.id, line_key="my:Fuel", replaces=["transport gas"])
    )
    db_session.commit()
    _spend(db_session, user, "gas", "70.00")
    rows = _rows(db_session, user)
    assert not [r for r in rows if r.category in ("gas", "transport gas")]
    fuel = [r for r in rows if r.category == "my:Fuel"]
    assert sum((D(str(r.planned_amount)) for r in fuel), D("0")) == D("200.00")
    assert sum((D(str(r.spent_amount)) for r in fuel), D("0")) == D("70.00")
    assert not _moved(rows)  # a user line is never covered by other lines


def test_without_a_stated_replacement_fuel_stays_on_its_own_category(db_session, user):
    """MITA never guesses which of the user's lines an expense was for."""
    _seed(db_session, user, {"my:Fuel": D("200")}, ["transport gas"])
    _spend(db_session, user, "gas", "70.00")
    rows = _rows(db_session, user)
    gas = [r for r in rows if r.category == "gas"]
    assert sum((D(str(r.spent_amount)) for r in gas), D("0")) == D("70.00")

"""A savings goal is never lowered to fit (independent review 2026-12-21).

``generate_budget_from_answers`` returned savings 200 for a 500 goal when
5,200 of income met 5,000 of fixed payments; the app's month built from the
profile alone zeroed a goal at or above the income; ``POST /budget/monthly``
masked any engine error with an invented 10 % savings figure. Now the plan is
refused with its parts (``PlanDoesNotFit``), a month is not generated from a
profile whose goal exceeds the income, and the route says why (400).
"""

import asyncio
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services.core.engine.budget_logic import generate_budget_from_answers
from app.services.core.engine.user_budget_lines import PlanDoesNotFit


def answers(savings):
    return {
        "region": "US",
        "monthly_income": 5200,
        "income": {"monthly_income": 5200},
        "fixed_expenses": {"rent": 5000},
        "goals": {"savings_goal_amount_per_month": savings},
    }


def test_the_engine_refuses_instead_of_lowering_the_goal():
    with pytest.raises(PlanDoesNotFit) as refused:
        generate_budget_from_answers(answers(500))
    assert refused.value.conflict.details()["exceeds_income_by"] == "300.00"
    assert generate_budget_from_answers(answers(200))["savings_goal"] == 200.0


def test_the_profile_month_is_not_built_on_a_lowered_goal():
    from app.services.monthly_plan_service import (
        SAVINGS_GOAL_CATEGORY,
        _profile_allocations,
    )

    with pytest.raises(PlanDoesNotFit):
        _profile_allocations(
            SimpleNamespace(
                monthly_income=Decimal("3000"),
                savings_goal=Decimal("3500"),
                region="US",
                country="US",
            )
        )
    kept = _profile_allocations(
        SimpleNamespace(
            monthly_income=Decimal("3000"),
            savings_goal=Decimal("3000"),
            region="US",
            country="US",
        )
    )
    assert kept[SAVINGS_GOAL_CATEGORY] == Decimal("3000.00")


def test_the_monthly_route_says_the_plan_does_not_fit():
    from app.api.budget.routes import get_monthly_budget

    user = SimpleNamespace(monthly_income=Decimal("5200"))
    with pytest.raises(HTTPException) as refused:
        asyncio.run(
            get_monthly_budget(
                data={"year": 2026, "month": 12, "userAnswers": answers(500)},
                user=user,
                db=None,
            )
        )
    assert refused.value.status_code == 400
    assert refused.value.detail["code"] == "PLAN_DOES_NOT_FIT"
    assert refused.value.detail["savings_target"] == "500.00"
    assert refused.value.detail["exceeds_income_by"] == "300.00"


def test_onboarding_refuses_and_writes_no_plan():
    """The app's onboarding with the same answers: refused (400), no plan
    row written, the user not onboarded. Before 2026-12-21 the engine
    lowered the goal and the calendar step refused afterwards
    ("Fixed expenses + goal exceed income"); now the budget step refuses
    first, with the amount over."""
    from uuid import uuid4

    from fastapi.testclient import TestClient

    import app.core.session as session_module
    from app.api.dependencies import get_current_user
    from app.db.models import DailyPlan, User
    from app.main import app

    gen = session_module.get_db()
    db = next(gen)
    user = User(
        id=uuid4(),
        email=f"savings_{uuid4().hex[:10]}@mita.app",
        password_hash="hashed_password_123",
        has_onboarded=False,
        timezone="UTC",
        monthly_income=Decimal("0.00"),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    app.dependency_overrides[get_current_user] = lambda: user
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.post(
                "/api/onboarding/submit",
                json={
                    "income": {"monthly_income": 5200.0, "additional_income": 0.0},
                    "fixed_expenses": {"rent": 5000.0},
                    "spending_habits": {"dining_out_per_month": 4},
                    "goals": {"savings_goal_amount_per_month": 500.0},
                    "region": "US-CA",
                },
            )
        assert response.status_code == 400
        db.expire_all()
        assert db.query(DailyPlan).filter_by(user_id=user.id).count() == 0
        assert db.query(User).filter_by(id=user.id).one().has_onboarded is False
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        db.rollback()
        db.query(DailyPlan).filter_by(user_id=user.id).delete()
        db.query(User).filter_by(id=user.id).delete()
        db.commit()
        gen.close()

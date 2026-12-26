"""What the user described is budgeted on every one of MITA's lines (2.13.2).

Coffee at $5 every working day - 21 purchases, $105.00 in January 2027 - was
missing from the reviewed budget without a word. The engine took an amount from
evidence only for a line its own answers had already given a share, and coffee
and flights have one only with the app's onboarding answers
(``coffee_per_week``, ``travel_per_year``), which the reviewed budget never
sends. The amount was dropped before ``requested`` was built, so no later step
could name the loss.

The app's own onboarding sends no evidence: its results are pinned here to the
figures of the version before the fix.
"""

import random
from decimal import Decimal

import pytest

from app.services.core.engine.budget_logic import generate_budget_from_answers
from app.services.core.engine.user_budget_lines import (
    ENGINE_BUCKETS,
    LINES_WITHOUT_SHARE,
)
from app.services.monthly_plan_service import allocations_from_profile

D = Decimal
# MITA's own shares for 3,600 a month with 1,250 of rent and 400 of savings.
OWN_SHARES = {
    "groceries": 280.8,
    "dining out": 187.2,
    "transport public": 378.0,
    "transport gas": 162.0,
    "entertainment events": 216.0,
    "clothing": 172.8,
    "hobbies": 115.2,
    "insurance medical": 151.2,
    "out of pocket medical": 100.8,
}


def answers(rent=1250, savings=400, **habits):
    return {
        "region": "US",
        "income": {"monthly_income": 3600},
        "fixed_expenses": {"rent": rent},
        "spending_habits": habits,
        "goals": {"savings_goal_amount_per_month": savings},
    }


def evidence(rank=1, **amounts):
    lines = {name.replace("_", " "): amount for name, amount in amounts.items()}
    return {
        "income_tier": None,
        "line_amounts": lines,
        "line_ranks": {line: rank for line in lines},
    }


@pytest.mark.parametrize("region", ["US", "GB", "ZZ"])
@pytest.mark.parametrize("income", [900, 2500, 3600, 7000, 15000])
def test_the_lines_mita_has_no_share_of_its_own_for(region, income):
    """Those the user is asked about when they give no price."""
    plan = generate_budget_from_answers(
        {
            **answers(rent=0, savings=0),
            "region": region,
            "income": {"monthly_income": income},
        }
    )
    has = {line for line, v in plan["discretionary_breakdown"].items() if v > 0}
    assert ENGINE_BUCKETS - has == LINES_WITHOUT_SHARE


@pytest.mark.parametrize("line", sorted(ENGINE_BUCKETS))
def test_a_described_amount_is_budgeted_on_every_line(line):
    said = {"line_amounts": {line: "105.00"}, "line_ranks": {line: 1}}
    plan = generate_budget_from_answers(answers(), evidence=said)
    assert plan["discretionary_breakdown"][line] == 105.0
    assert plan["discretionary_requested"][line] == "105.00"
    # the other lines are what they were: nothing is taken out of dining out
    # for a coffee amount the user gave
    others = {k: v for k, v in OWN_SHARES.items() if k != line}
    assert {
        k: v for k, v in plan["discretionary_breakdown"].items() if k != line
    } == others


def test_all_lines_described_at_once():
    said = {
        line: f"{10 + i}.0{i % 10}" for i, line in enumerate(sorted(ENGINE_BUCKETS))
    }
    plan = generate_budget_from_answers(
        answers(),
        evidence={"line_amounts": said, "line_ranks": {line: 1 for line in said}},
    )
    assert plan["discretionary_breakdown"] == {k: float(v) for k, v in said.items()}


def test_too_little_money_takes_from_mitas_own_shares_first():
    # 3,600 - 3,000 - 400 leaves 200.00: coffee keeps what the user said and
    # MITA's nine shares get the other 95.00 between them
    plan = generate_budget_from_answers(
        answers(rent=3000), evidence=evidence(coffee="105.00")
    )
    assert plan["discretionary_breakdown"]["coffee"] == 105.0
    assert sum(
        (D(str(v)) for v in plan["discretionary_breakdown"].values()), D(0)
    ) == D("200.00")


def test_what_no_money_is_left_for_is_still_named():
    # 100.00 for two described lines, then none at all
    short = generate_budget_from_answers(
        answers(rent=3100), evidence=evidence(coffee="105.00", flights="180.00")
    )
    assert short["discretionary_breakdown"] == {"coffee": 36.84, "flights": 63.16}
    none = generate_budget_from_answers(
        answers(rent=3200), evidence=evidence(coffee="105.00", flights="180.00")
    )
    assert none["discretionary_breakdown"] == {}
    for plan in (short, none):
        assert plan["discretionary_requested"]["coffee"] == "105.00"
        assert plan["discretionary_requested"]["flights"] == "180.00"


def test_a_line_that_is_not_mitas_is_never_added():
    said = evidence(coffee="105.00", yachts="900.00")
    said["line_amounts"]["my:Boat"] = "50.00"
    plan = generate_budget_from_answers(answers(), evidence=said)
    assert set(plan["discretionary_breakdown"]) == ENGINE_BUCKETS - {"flights"}


def test_a_line_of_the_users_own_still_takes_the_place_of_mitas():
    replaced = dict(answers(), replaced_buckets=["coffee", "flights"])
    replaced["manual_allocations"] = {"my:Coffee": "60.00"}
    plan = generate_budget_from_answers(
        replaced, evidence=evidence(coffee="105.00", flights="180.00")
    )
    assert plan["discretionary_breakdown"] == OWN_SHARES
    assert "coffee" not in plan["discretionary_requested"]


@pytest.mark.parametrize(
    "habits, changed",
    [
        ({}, {}),
        ({"coffee_per_week": 5}, {"coffee": 70.2, "dining out": 117.0}),
        ({"travel_per_year": 2}, {"flights": 64.8}),
        (
            {"coffee_per_week": 5, "travel_per_year": 2, "dining_out_per_month": 8},
            {"coffee": 70.2, "dining out": 195.0, "groceries": 202.8, "flights": 64.8},
        ),
    ],
)
def test_the_apps_onboarding_is_what_it_was(habits, changed):
    plan = generate_budget_from_answers(answers(**habits))
    assert plan["discretionary_breakdown"] == {**OWN_SHARES, **changed}
    assert "discretionary_requested" not in plan


def test_every_cent_is_accounted_for_whatever_was_described():
    """Bills + savings + own lines + MITA's lines + unallocated = income, and
    every described line is in the plan or among what was asked for."""
    rng = random.Random(20270101)
    for _ in range(400):
        income = D(rng.randint(80_000, 900_000)) / 100
        rent = (income * rng.randint(0, 80) / 100).quantize(D("0.01"))
        savings = ((income - rent) * rng.randint(0, 100) / 100).quantize(D("0.01"))
        lines = rng.sample(sorted(ENGINE_BUCKETS), rng.randint(1, 11))
        said = {line: D(rng.randint(1, 60_000)) / 100 for line in lines}
        got = allocations_from_profile(
            monthly_income=income,
            savings_goal=savings,
            region="US",
            fixed_expenses={"rent": rent},
            income_tier=None,
            line_amounts=said,
            line_ranks={line: rng.choice((1, 2, 3)) for line in lines},
        )
        assert sum(got.allocations.values(), D(0)) + got.unallocated == income
        for line, amount in said.items():
            assert got.requested[line] == amount
            assert got.discretionary.get(line, D(0)) <= amount
        if sum(got.requested.values(), D(0)) <= income - rent - savings:
            assert {line: got.discretionary[line] for line in lines} == said

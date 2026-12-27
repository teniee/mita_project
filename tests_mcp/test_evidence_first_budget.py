"""Launch budgets through the signed MCP preview, save and calendar, all synthetic."""

from decimal import ROUND_HALF_UP
from decimal import Decimal as D

import pytest

from tests_mcp.test_economic_personalization import (
    bases,
    grocery_history,
    records_begin,
)
from tests_mcp.test_personalized_onboarding import recurring
from tests_mcp.test_us_income_position import amounts, call, household, refused


@pytest.fixture(autouse=True)
def rollout(monkeypatch):
    monkeypatch.setenv("MITA_EVIDENCE_FIRST", "1")


# State, net, annual gross, people, children, savings. Cross each with
# five spending situations, including both ends of the income distribution.
HOUSEHOLDS = [
    ("NY", 55000, 1200000, 1, 0, 25000),
    ("MS", 1240, 17000, 1, 0, 25),
    ("CA", 5100, 78000, 2, 0, 620),
    ("TX", 7200, 110000, 4, 2, 850),
    ("FL", 2900, 44000, 3, 2, 70),
    ("IL", 12500, 230000, 5, 1, 3500),
]


@pytest.mark.parametrize("state,net,gross,size,kids,savings", HOUSEHOLDS)
@pytest.mark.parametrize("case", ["first", "driver", "transit", "freelancer", "loan"])
async def test_launch_month(mcp, seed, state, net, gross, size, kids, savings, case):
    options = {}
    if case == "freelancer":
        options = dict(income_regularity="variable", minimum_monthly_income=net // 2)
    _, m, token, _ = await household(
        mcp,
        seed,
        net=net,
        us_state="US-" + state,
        timezone="America/New_York",
        household_size=size,
        children_under_14=kids,
        household_gross_annual_income=gross,
        monthly_savings_target=savings,
        **options
    )
    args = {}
    bill = 0
    if case == "driver":
        args["spending_patterns"] = [{"line": "transport gas", "kind": "flexible"}]
    if case == "transit":
        args["budget_lines"] = [
            {"label": "Metro", "amount": "99.99", "replaces": ["transport public"]}
        ]
    if case == "loan":
        bill = net - savings - 90
        await recurring(m, token, "Car loan", bill, "transportation", 23)
    draft = await call(m, token, "preview_monthly_budget", args)
    lines = amounts(draft)
    assert "mita_default" not in bases(draft).values()
    assert "free to spend" not in " ".join(draft["assumptions"])
    assert "transport public" not in lines
    assert ("transport gas" in lines) == (case == "driver")
    if case == "transit":
        assert lines["my:Metro"] == "99.99"
    if case == "freelancer":
        assert draft["variable_income"] is not None
    if case == "loan":
        assert draft["unallocated"] == "0.00"
        assert D(draft["fixed_obligations_total"]) == bill
    if state == "NY" and case == "first":
        assert lines == {
            "groceries": "519.00",
            "dining out": "398.00",
            "clothing": "215.00",
        }
        assert draft["unallocated"] == "28868.00"
    total = sum(map(D, lines.values()))
    assert D(draft["user_set_total"]) + D(draft["flexible_total"]) == total
    assert D(draft["daily_flexible_average"]) == (total / 31).quantize(
        D(".01"), ROUND_HALF_UP
    )
    assert D(draft["plan_total"]) == total + savings + bill
    assert D(draft["unallocated"]) + D(draft["plan_total"]) == net
    save = await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    cal = (await call(m, token, "get_calendar_month"))["summary"]
    assert save["plan_total"] == cal["total_planned"] == draft["plan_total"]
    assert cal["income_not_in_plan"] == draft["unallocated"]
    assert D(cal["left_to_spend"]) == total
    again = await call(m, token, "preview_monthly_budget")
    assert amounts(again) == lines


async def test_history_then_stated_purchases_then_own_limit(mcp, seed):
    user, m, token, _ = await household(
        mcp, seed, us_state="US-NY", household_gross_annual_income=99000
    )
    await records_begin(seed, user)
    await grocery_history(seed, user)
    hist = await call(m, token, "preview_monthly_budget")
    assert bases(hist)["groceries"] == "history"
    assert amounts(hist)["groceries"] == "216.67"
    freq = {
        "line": "groceries",
        "kind": "planned",
        "frequency": "weekly",
        "weekdays": ["saturday"],
        "typical_amount": "51.25",
    }
    pattern = await call(
        m, token, "preview_monthly_budget", {"spending_patterns": [freq]}
    )
    assert amounts(pattern)["groceries"] == "205.00"
    assert bases(pattern)["groceries"] == "planned_pattern"
    own = await call(
        m,
        token,
        "preview_monthly_budget",
        {
            "budget_lines": [
                {"label": "Market", "amount": "237.42", "replaces": ["groceries"]}
            ]
        },
    )
    assert amounts(own)["my:Market"] == "237.42"
    assert "groceries" not in amounts(own)


async def test_missing_cost_and_empty_budget_are_not_invented(mcp, seed):
    _, m, token, _ = await household(mcp, seed, monthly_savings_target=0)
    draft = await call(
        m,
        token,
        "preview_monthly_budget",
        {"spending_patterns": [{"line": "hobbies", "kind": "flexible"}]},
    )
    assert not amounts(draft)
    assert draft["unallocated"] == draft["stated_monthly_income"]
    assert draft["daily_flexible_average"] == "0.00"
    assert draft["described_not_budgeted"][0]["question"]
    assert "nothing to save" in await refused(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )


async def test_deficit_does_not_shrink_own_limit(mcp, seed):
    _, m, token, _ = await household(mcp, seed, net=1500, monthly_savings_target=400)
    result = await m.call(
        token,
        "preview_monthly_budget",
        {"budget_lines": [{"label": "Child care", "amount": "1100.01"}]},
    )
    assert result.is_error
    details = result.structured_content["error"]["details"]
    assert details["reason"] == "plan_exceeds_income"
    assert details["amounts_set_by_user"] == "1100.01"
    assert details["exceeds_income_by"] == "0.01"


async def test_setup_follows_answers(mcp, seed):
    _, m, token, _ = await household(
        mcp, seed, us_state="US-NY", monthly_savings_target=0
    )
    before = (await call(m, token, "get_setup_status"))["state"]["questions"]
    questions = {q["topic"]: q["question"] for q in before}
    assert "mortgage" in questions["regular_payments"]
    assert "set aside" not in questions["regular_payments"]
    assert "public transport" in questions["everyday_spending"]
    assert "cooking" in questions["everyday_spending"]
    await call(
        m,
        token,
        "update_financial_profile",
        {
            "setup_answers": [
                {"topic": "regular_payments", "answer": "none"},
                {"topic": "everyday_spending", "answer": "skipped"},
            ]
        },
    )
    after = (await call(m, token, "get_setup_status"))["state"]["questions"]
    assert not {"everyday_spending", "regular_payments"} & {q["topic"] for q in after}


async def test_rollout_leaves_legacy_month_intact(mcp, seed, monkeypatch):
    _, m, token, _ = await household(
        mcp, seed, us_state="US-NY", household_gross_annual_income=120000
    )
    monkeypatch.delenv("MITA_EVIDENCE_FIRST")
    original = await call(m, token, "preview_monthly_budget")
    assert "mita_default" in bases(original).values()
    await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": original["draft_token"], "preliminary_confirmed": True},
    )
    monkeypatch.setenv("MITA_EVIDENCE_FIRST", "1")
    assert amounts(await call(m, token, "preview_monthly_budget")) == amounts(original)
    future = await call(m, token, "preview_monthly_budget", {"month": "2027-01"})
    assert "mita_default" not in bases(future).values()

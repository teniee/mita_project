"""Minimal reproductions of the defects in the owner's brief of 2026-12-18
(§3, "what is reproduced") — each one a fictional account driven through the
real MCP tools, each written BEFORE its fix and failing on the snapshot
``10df1ea`` (the run is kept in docs/chatgpt-app/release-2.12/defects.md).

Fictional profile, the brief's own figures: €2,500 a month after tax, two
people, €400 savings, in Sofia; "today" is Friday 18 December 2026, 12:00
local. No real account, no real conversation.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from decimal import Decimal

from tests_mcp.conftest import structured

D = Decimal
SOFIA = "Europe/Sofia"
NOV_10 = datetime(2026, 11, 10, 10, 0, tzinfo=timezone.utc)
NOV_20 = datetime(2026, 11, 20, 10, 0, tzinfo=timezone.utc)
DEC_18 = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)  # 12:00 in Sofia

PROFILE = {
    "monthly_net_income": "2500.00",
    "currency": "EUR",
    "timezone": SOFIA,
    "household_size": 2,
    "monthly_savings_target": "400.00",
}


async def call(m, token, tool, arguments=None):
    return structured(await m.call(token, tool, arguments or {}))


async def chatgpt_account(mcp, seed, now):
    """An account created on MITA's ChatGPT sign-up page: nothing stated."""
    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    m = mcp.at(now)
    token = m.token(user)
    await call(m, token, "update_financial_profile", dict(PROFILE))
    return user


def at(mcp, user, now):
    m = mcp.at(now)
    return m, m.token(user)


# --- D-1: an old plan is not a finished setup (brief §3, first point) --------


async def test_an_old_plan_is_not_a_finished_setup(mcp, seed):
    user = await chatgpt_account(mcp, seed, NOV_10)
    m, token = at(mcp, user, NOV_10)
    await seed.plan(user, date(2026, 11, 10), {"groceries": "20.00"})
    m, token = at(mcp, user, DEC_18)
    status = await call(m, token, "get_setup_status")
    onboarding = status["onboarding"]
    assert status["monthly_plan_exists"] is False
    # 10df1ea: stage "established", next_questions [] — the November plan
    # skipped every question that December's budget still needs
    assert onboarding["next_questions"], onboarding
    assert "regular_payments" in onboarding["next_questions"]
    assert "everyday_spending" in onboarding["next_questions"]
    assert status["suggested_next_step"] != "ready"


async def test_a_preliminary_plan_is_never_a_bare_ready(mcp, seed):
    user = await chatgpt_account(mcp, seed, NOV_10)
    await seed.plan(user, date(2026, 12, 1), {"groceries": "20.00"})
    await seed.txn(
        user, "12.00", "groceries", datetime(2026, 12, 17, 9, tzinfo=timezone.utc)
    )
    m, token = at(mcp, user, DEC_18)
    status = await call(m, token, "get_setup_status")
    onboarding = status["onboarding"]
    assert onboarding["budget_readiness"] == "preliminary"
    # 10df1ea: suggested_next_step "ready", next_questions [], stage
    # "established" — a preliminary plan with nothing left to do
    assert status["suggested_next_step"] == "refine_plan", status
    assert "everyday_spending" in onboarding["next_questions"]


# --- D-2: no history, no dates → an empty calendar (brief §3, C1) -----------


async def test_no_history_still_gives_visible_proposed_windows(mcp, seed):
    user = await chatgpt_account(mcp, seed, NOV_10)
    m, token = at(mcp, user, DEC_18)
    await call(
        m,
        token,
        "update_financial_profile",
        {"setup_answers": [{"topic": "regular_payments", "answer": "none"}]},
    )
    draft = await call(
        m,
        token,
        "preview_monthly_budget",
        {
            "budget_lines": [
                {"label": "Fuel", "amount": "200.00", "replaces": ["transport gas"]},
                {"label": "Groceries", "amount": "400.00", "replaces": ["groceries"]},
            ]
        },
    )
    await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    month = await call(m, token, "get_calendar_month")
    # 10df1ea: suggestions.total 0.00, days [], every line held "no_cadence"
    windows = month.get("windows") or {}
    proposed = [w for w in windows.get("items", []) if w["status"] == "proposed"]
    assert proposed, month.get("suggestions")
    assert {w["line"] for w in proposed} >= {"my:Fuel", "my:Groceries"}
    for w in proposed:
        assert w["source"] == "mita_proposal"
        assert w["rationale_code"]


# --- D-4: no plan is not a negative balance (brief §3, C5) ------------------


async def test_no_plan_and_spending_is_no_false_minus(mcp, seed):
    user = await chatgpt_account(mcp, seed, NOV_10)
    for day, amount in ((3, "160.00"), (12, "200.00")):
        await seed.txn(
            user,
            amount,
            "groceries",
            datetime(2026, 9, day, 9, tzinfo=timezone.utc),
            currency="EUR",
        )
    m, token = at(mcp, user, DEC_18)
    status = await call(m, token, "get_budget_status", {"year": 2026, "month": 9})
    assert status["plan_status"] == "not_generated"
    assert status["total_spent"] == "360.00"
    # 10df1ea: total_remaining "-360.00", total_planned "0.00"
    assert status["total_remaining"] is None, status
    assert status["total_planned"] is None
    forecast = await call(m, token, "get_budget_forecast", {"year": 2026, "month": 9})
    # 10df1ea: no spending fact at all without a plan
    assert forecast["total_spent"] == "360.00", forecast
    summary = await call(m, token, "get_financial_summary", {"year": 2026, "month": 9})
    assert (summary["spent_total"], summary["remaining_total"]) == ("360.00", None)


# --- D-5: a saved payment the user never had cannot be corrected (§3, §4) ---


async def test_a_saved_payment_can_be_reviewed_and_corrected(mcp, seed):
    user = await chatgpt_account(mcp, seed, NOV_10)
    m, token = at(mcp, user, DEC_18)
    names = {tool.name for tool in await m.list_tools(token)}
    # 10df1ea: only add_recurring_expense — nothing changes or ends a payment
    assert "review_recurring_expense" in names, sorted(names)
    assert "apply_recurring_expense_review" in names


# --- D-6: example amounts in write-tool descriptions (brief §4) -------------

AMOUNT = re.compile(r"[€$£]\s?\d|\d[\d,.]*\s?(EUR|USD|€)")


async def test_write_tools_carry_no_example_amounts(mcp, seed):
    user = await seed.user()
    m, token = at(mcp, user, DEC_18)
    tools = await m.list_tools(token)
    for tool in tools:
        if tool.annotations and tool.annotations.read_only_hint:
            continue
        # 10df1ea: "My rent is €700 every month on the first" in
        # add_recurring_expense, "I earn €2,500 … save €400" in
        # update_financial_profile — the brief's very profile
        assert not AMOUNT.search(tool.description or ""), (tool.name, tool.description)


# --- D-7: the build cannot be identified from outside (brief §2) ------------


async def test_health_names_the_build(mcp, seed):
    async with mcp.http() as client:
        health = (await client.get("/health")).json()
    # 10df1ea: {"status", "service", "version"} — no commit, no component
    build = health.get("build") or {}
    assert build.get("component_uri", "").startswith("ui://mita/financial-calendar")
    assert re.fullmatch(r"[0-9a-f]{64}", build.get("component_sha256", ""))
    assert re.fullmatch(r"[0-9a-f]{64}", build.get("tools_sha256", ""))
    assert build.get("tools_count", 0) >= 26


# --- D-8: no US state and no household income before tax (§3, §6) ---------


async def test_a_us_state_and_gross_household_income_can_be_stated(mcp, seed):
    user = await seed.user(currency="USD", tz="UTC", income=None, onboarded=False)
    m, token = at(mcp, user, DEC_18)
    saved = await call(
        m,
        token,
        "update_financial_profile",
        {
            "monthly_net_income": "5200.00",
            "currency": "USD",
            "timezone": "America/Los_Angeles",
            "household_size": 2,
            "country": "US",
            "us_state": "US-CA",
            "household_gross_annual_income": "78000.00",
        },
    )
    assert "us_state" in saved["updated_fields"], saved


# --- D-9: one answer to "how much can I spend today?" (§3, §7.8) -----------


async def test_one_answer_to_how_much_today(mcp, seed):
    user = await seed.user()
    m, token = at(mcp, user, DEC_18)
    names = {tool.name for tool in await m.list_tools(token)}
    # 10df1ea: three different figures in three tools (today.everyday_remaining,
    # summary.flexible_per_day, safe_daily_limit), none of them the answer
    assert "get_spending_now" in names


# --- D-10: the forecast's method contradicts the link rule (§7.9) ----------


async def test_the_forecast_method_follows_the_link_rule(mcp, seed):
    user = await seed.user()
    await seed.plan(user, date(2026, 12, 1), {"groceries": "20.00"})
    m, token = at(mcp, user, DEC_18)
    forecast = await call(m, token, "get_budget_forecast")
    # 10df1ea: "A bill counts as paid once it is recorded as an expense" —
    # since 2.7.0 only an expense linked to the saved payment pays it
    assert "recorded as an expense" not in forecast["method"]
    assert "linked" in forecast["method"]

"""A user with no data gets explicit absence — never a default figure."""

from datetime import datetime, timezone

from tests_mcp.conftest import structured

NOW = datetime(2026, 3, 15, 12, 0, tzinfo=timezone.utc)

# Values the codebase has used as placeholders before (CLAUDE.md): monthly
# income defaults, tier averages, /30 daily budgets, neutral scores.
PLACEHOLDERS = ("3000", "1500", "50.00", "173.33", "0.15", '"stable"', '"C"', "75")


def _no_placeholders(text: str):
    for value in PLACEHOLDERS:
        assert value not in text, value


async def test_new_account_has_no_invented_figures(mcp, seed):
    m = mcp.at(NOW)
    user = await seed.user(income=None, onboarded=False, name=None)
    token = m.token(user)

    summary = structured(await m.call(token, "get_financial_summary"))
    assert summary["stated_monthly_income"] is None
    assert summary["plan_status"] == "not_generated"
    assert summary["planned_total"] is None and summary["remaining_total"] is None
    assert summary["spent_total"] == "0.00" and summary["transaction_count"] == 0
    assert summary["top_categories"] == []
    assert any("onboarding" in n for n in summary["notes"])

    status = structured(await m.call(token, "get_budget_status"))
    assert status["plan_status"] == "not_generated"
    assert status["categories"] == []
    # No plan: what is left of a budget MITA does not have is unknown, never
    # 0.00 (owner brief 2026-12-18, C5); what was spent is a fact.
    assert status["total_planned"] is None and status["total_spent"] == "0.00"
    assert status["total_remaining"] is None
    assert status["today"] == {
        "date": "2026-03-15",
        "planned": None,
        "spent": "0.00",
        "remaining": None,
        "everyday_planned": None,
        "everyday_spent": "0.00",
        "everyday_remaining": None,
    }

    forecast = structured(await m.call(token, "get_budget_forecast"))
    assert forecast["plan_status"] == "not_generated" and forecast["status"] is None
    # what was spent is a fact with or without a plan (C5): nothing yet
    assert forecast["total_spent"] == "0.00"
    for key in (
        "total_planned",
        "remaining_budget",
        "current_daily_pace",
        "safe_daily_limit",
        "projected_month_end_spend",
        "projected_month_end_balance",
    ):
        assert forecast[key] is None, key
    assert forecast["categories_at_risk"] == []

    assert structured(await m.call(token, "get_goals"))["goals"] == []
    recurring = structured(await m.call(token, "get_recurring_expenses"))
    assert recurring["scheduled_recurring"] == recurring["upcoming_one_time"] == []
    assert recurring["marked_recurring"] == recurring["inferred"] == []
    txns = structured(await m.call(token, "list_transactions"))
    assert txns["transactions"] == [] and txns["matching_total"] == "0.00"

    profile = structured(await m.call(token, "get_profile"))
    # No name set: omitted, never null (OpenAI's profile schema has no null).
    assert set(profile) == {"id", "nickname"}

    for tool in ("get_financial_summary", "get_budget_status", "get_budget_forecast"):
        _no_placeholders((await m.call(token, tool)).content[0].text)


async def test_an_income_nobody_stated_is_unknown_and_a_stated_zero_is_zero(mcp, seed):
    """``users.monthly_income`` starts at 0: that is no statement. An account
    that went through the app's onboarding gave an income there, so a 0 on it
    was set later and means none (owner brief 2026-12-23, zero income)."""
    fresh = await seed.user(income="0", onboarded=False)
    stated = await seed.user(income="0")
    m = mcp.at(NOW)
    for user, expected in ((fresh, None), (stated, "0.00")):
        data = structured(await m.call(m.token(user), "get_financial_summary"))
        assert data["stated_monthly_income"] == expected
        assert data["income_shortfall"] is None  # no saved budget, nothing asked


async def test_onboarded_user_without_this_months_plan(mcp, seed):
    """The month has not been materialized yet (it is created on first app
    open): report it, do not compute a preview, and do not write it."""
    m = mcp.at(NOW)
    user = await seed.user()
    await seed.txn(user, "25.00", "food", datetime(2026, 3, 3, tzinfo=timezone.utc))
    status = structured(await m.call(m.token(user), "get_budget_status"))
    assert status["plan_status"] == "not_generated"
    # 2026-12-18 (C5): no plan is no "-25.00 left" — remaining is unknown
    assert status["total_planned"] is None and status["total_spent"] == "25.00"
    assert status["total_remaining"] is None
    assert [c["state"] for c in status["categories"]] == ["unplanned_spending"]
    assert any(
        "has no saved budget plan" in n and "preview_monthly_budget" in n
        for n in status["notes"]
    )
    # The read did not materialize the month.
    from sqlalchemy import text

    count = await seed.connection.scalar(
        text("SELECT count(*) FROM daily_plan WHERE user_id = :u"), {"u": user.id}
    )
    assert count == 0


async def test_transaction_only_plan_rows_are_not_a_plan(mcp, seed):
    """rebuild_month_plan creates zero-allocation rows for unplanned spend;
    those must not flip plan_status to generated (month_has_plan semantics)."""
    from datetime import date

    m = mcp.at(NOW)
    user = await seed.user()
    await seed.plan(user, date(2026, 3, 3), {"food": "0.00"})
    status = structured(await m.call(m.token(user), "get_budget_status"))
    assert status["plan_status"] == "not_generated"

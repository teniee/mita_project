"""Setup, preview, save and reconnect share one decision (owner brief
2026-12-20, §2).

Reproduced first on ``2ee310b4``: ``SetupState.topic_state`` judged regular
payments "partially_known" while one saved bill was not confirmed as all of
them, but ``budget_draft`` called the topic "answered" as soon as any bill
was saved — so get_setup_status said "preliminary" while the preview said
"personalized". A skip with a bill saved was "answered" in the draft, and
"described" with no bill saved was "none" in setup but "unknown" in the
draft. Now the draft reads the setup's own rule, and a preliminary plan is
saved only when the user chose it (``preliminary_confirmed``) — a skipped
topic being already a choice. A savings target at or above the income is
refused with both amounts, never silently turned into zero.

Fictional accounts only (US, en-US).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from tests_mcp.conftest import structured

NOV_10 = datetime(2026, 11, 10, 18, 0, tzinfo=timezone.utc)
DEC_2 = datetime(2026, 12, 2, 18, 0, tzinfo=timezone.utc)
PROFILE = {
    "monthly_net_income": "5200.00",
    "currency": "USD",
    "timezone": "America/Chicago",
    "household_size": 1,
    "monthly_savings_target": "500.00",
}


async def call(m, token, tool, arguments=None):
    result = await m.call(token, tool, arguments or {})
    assert not result.is_error, result.content[0].text
    return structured(result)


async def refused(m, token, tool, arguments=None):
    result = await m.call(token, tool, arguments or {})
    assert result.is_error, result.content[0].text
    return result.content[0].text, (result.structured_content or {})


async def user_with_profile(mcp, seed, at=NOV_10, profile=None):
    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    m = mcp.at(at)
    token = m.token(user)
    await call(m, token, "update_financial_profile", dict(profile or PROFILE))
    return user, m, token


async def answer(m, token, **topics):
    await call(
        m,
        token,
        "update_financial_profile",
        {
            "setup_answers": [
                {"topic": topic, "answer": value} for topic, value in topics.items()
            ]
        },
    )


async def bill(m, token, name="Phone", amount="40.00", day=28):
    await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": name,
            "amount": amount,
            "category": "utilities",
            "recurrence": "monthly",
            "day_of_month": day,
            "idempotency_key": str(uuid.uuid4()),
        },
    )


async def decision(m, token):
    """What setup and the preview say, side by side."""
    st = (await call(m, token, "get_setup_status"))["state"]
    draft = await call(m, token, "preview_monthly_budget")
    p = draft["personalization"]
    return st, draft, p


def topic(st, name):
    return "unknown" if name in st["unknown_topics"] else "known"


async def test_one_saved_bill_is_partly_known_in_setup_and_preview(mcp, seed):
    _user, m, token = await user_with_profile(mcp, seed)
    await bill(m, token)
    await answer(m, token, everyday_spending="described")
    st, draft, p = await decision(m, token)
    assert st["readiness"] == "preliminary"
    assert (p["level"], p["regular_payments"]) == ("preliminary", "partially_known")
    assert p["open_topics"] == ["regular_payments"] and p["save_needs_choice"]
    assert topic(st, "regular_payments") == "unknown"
    text, sc = await refused(
        m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]}
    )
    assert "would be preliminary" in text and "regular payments" in text, text
    assert "Nothing was saved" in text
    # the user says the saved payments are all of them: both personalized
    await answer(m, token, regular_payments="described")
    st, draft, p = await decision(m, token)
    assert (st["readiness"], p["level"]) == ("personalized", "personalized")
    assert (p["regular_payments"], p["open_topics"], p["save_needs_choice"]) == (
        "answered",
        [],
        False,
    )
    saved = await call(
        m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]}
    )
    assert saved["status"] in ("saved", "replaced")


async def test_a_skip_with_a_bill_saved_is_a_skip_everywhere(mcp, seed):
    _user, m, token = await user_with_profile(mcp, seed)
    await bill(m, token)
    await answer(m, token, regular_payments="skipped", everyday_spending="described")
    st, draft, p = await decision(m, token)
    assert (st["readiness"], p["level"]) == ("preliminary", "preliminary")
    assert p["regular_payments"] == "skipped"  # was "answered" in the draft
    # a skip is the user's choice: saved without another question
    assert p["open_topics"] == [] and not p["save_needs_choice"]
    assert st["stop_reason"] is None
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})


async def test_described_with_no_bill_is_none_in_setup_and_preview(mcp, seed):
    """The reverse case: no saved payment and "that is all" = none."""
    _user, m, token = await user_with_profile(mcp, seed)
    await answer(m, token, regular_payments="described", everyday_spending="described")
    st, draft, p = await decision(m, token)
    assert (st["readiness"], p["level"]) == ("personalized", "personalized")
    assert p["regular_payments"] == "none"  # was "unknown" in the draft
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})


async def test_a_direct_save_needs_the_users_choice(mcp, seed):
    """ChatGPT skips the setup questions and previews at once: the plan is
    preliminary (unknown is never zero), saving it needs the user's choice,
    reading stays available, and a reconnect sees the same decision; the
    user's own amount survives the plan made again after the answers."""
    user, m, token = await user_with_profile(mcp, seed, at=DEC_2)
    draft = await call(
        m,
        token,
        "preview_monthly_budget",
        {
            "budget_lines": [
                {"label": "Fuel", "amount": "200.00", "replaces": ["transport gas"]}
            ]
        },
    )
    p = draft["personalization"]
    assert p["level"] == "preliminary"
    assert p["open_topics"] == ["regular_payments", "everyday_spending"]
    assert p["everyday_spending"] == "partially_known"  # the Fuel line said now
    text, sc = await refused(
        m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]}
    )
    assert "regular payments" in text and "everyday spending" in text, text
    status = await call(m, token, "get_budget_status")
    assert status["plan_status"] == "not_generated"  # nothing saved
    saved = await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    assert saved["status"] == "saved"
    # a new connection: the same decision, the questions still asked
    fresh = m.token(user)
    st = (await call(m, fresh, "get_setup_status"))["state"]
    assert (st["plan"], st["readiness"]) == ("current", "preliminary")
    assert {"regular_payments", "everyday_spending"} <= set(st["unknown_topics"])
    # reading the saved plan stays available
    month = await call(m, fresh, "get_calendar_month")
    assert month["plan_status"] == "generated"
    # the answers make it personalized; Fuel stays exactly 200.00
    await answer(m, fresh, regular_payments="described", everyday_spending="described")
    again = await call(m, fresh, "preview_monthly_budget")
    assert again["personalization"]["level"] == "personalized"
    fuel = [c for c in again["category_allocations"] if c["category"] == "my:Fuel"]
    assert [(c["amount"], c["source"]) for c in fuel] == [("200.00", "set_by_you")]
    await call(m, fresh, "save_monthly_budget", {"draft_token": again["draft_token"]})


async def test_a_previous_month_plan_does_not_finish_the_setup(mcp, seed):
    user, m, token = await user_with_profile(mcp, seed)
    november = await call(m, token, "preview_monthly_budget")
    await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": november["draft_token"], "preliminary_confirmed": True},
    )
    m = mcp.at(DEC_2)
    token = m.token(user)
    st = (await call(m, token, "get_setup_status"))["state"]
    assert st["plan"] == "past_only" and st["stop_reason"] == "needs_answers"
    december = await call(m, token, "preview_monthly_budget")
    assert december["personalization"]["save_needs_choice"]
    await refused(
        m, token, "save_monthly_budget", {"draft_token": december["draft_token"]}
    )


async def test_a_stale_token_after_the_answers_is_refused(mcp, seed):
    _user, m, token = await user_with_profile(mcp, seed, at=DEC_2)
    old = await call(m, token, "preview_monthly_budget")
    await answer(m, token, regular_payments="described", everyday_spending="described")
    # the answers change the plan (lines never confirmed are left out):
    # the old preview is no longer what would be saved
    text, _sc = await refused(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": old["draft_token"], "preliminary_confirmed": True},
    )
    assert "preview" in text.lower(), text
    new = await call(m, token, "preview_monthly_budget")
    assert new["personalization"]["level"] == "personalized"
    await call(m, token, "save_monthly_budget", {"draft_token": new["draft_token"]})


async def test_a_savings_target_is_never_silently_zero(mcp, seed):
    """Savings at the income, and an income lowered below the savings target:
    nothing prepared, both amounts said, the target kept as stated."""
    profile = dict(PROFILE, monthly_savings_target="5200.00")
    _user, m, token = await user_with_profile(mcp, seed, at=DEC_2, profile=profile)
    text, sc = await refused(m, token, "preview_monthly_budget")
    assert "5200.00" in text and "never lower the target" in text, text
    details = sc["error"]["details"]
    assert details == {
        "reason": "savings_not_below_income",
        "currency": "USD",
        "monthly_savings_target": "5200.00",
        "monthly_net_income": "5200.00",
    }, details
    # the income falls below an existing target of 500
    await call(m, token, "update_financial_profile", dict(PROFILE))
    ok = await call(m, token, "preview_monthly_budget")
    assert ok["savings_allocation"] == "500.00"
    await call(m, token, "update_financial_profile", {"monthly_net_income": "450.00"})
    text, _sc = await refused(m, token, "preview_monthly_budget")
    assert "(500.00)" in text and "(450.00)" in text, text
    known = (await call(m, token, "get_setup_status"))["known"]
    assert Decimal(known["monthly_savings_target"]) == Decimal("500.00")

"""A fresh account never receives an expense, a bill or an income nobody named
(owner, 2026-12-22: "Keep regression tests ensuring that fresh accounts never
receive invented expenses").

The real path, from nothing: the sign-up page, the OAuth code, then onboarding
from scratch through the tools. After every step the rows MITA holds about the
person are compared with what the person said. MITA's own suggestions are
allowed in a budget, and only there: each is labelled a suggestion, none is a
bill, and none is ever a recorded expense or a saved payment.
"""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy.orm import Session

from tests_mcp.test_forget_us_state import call, dec, everything, key
from tests_mcp.test_oauth_flow import exchange
from tests_mcp.test_registration import _login_url, _sign_up, _user_row

ACCOUNT = {"users", "mcp_user_profiles", "mcp_oauth_refresh_tokens"}
PROFILE = {
    "monthly_net_income": "5200.00",
    "currency": "USD",
    "timezone": "America/Los_Angeles",
    "household_size": 1,
    "monthly_savings_target": "500.00",
    "country": "US",
}
NO_PAYMENTS = [
    {"topic": "regular_payments", "answer": "none"},
    {"topic": "everyday_spending", "answer": "skipped"},
]
# Lines that are somebody's bill, by any of the names MITA knows
BILLS = {"rent", "mortgage", "utilities", "debt repayment", "school fees"}


async def signed_up(mcp, connection, email):
    async with mcp.http() as http:
        client_id, verifier, login_url = await _login_url(http)
        _, done = await _sign_up(http, login_url, email, usage=None)
        code = parse_qs(urlparse(done.headers["location"]).query)["code"][0]
        token = (await exchange(http, client_id, code, verifier)).json()["access_token"]
    return await _user_row(connection, email), token


async def held(connection, user) -> set:
    """The tables with a row about this person, beyond the account itself."""
    return set(await everything(connection, user)) - ACCOUNT


async def assert_nothing_owed_or_spent(m, token):
    """No surface shows a payment, a bill or an expense."""
    recurring = await call(m, token, "get_recurring_expenses")
    assert recurring["scheduled_recurring"] == recurring["upcoming_one_time"] == []
    assert recurring["marked_recurring"] == recurring["inferred"] == []
    found = await call(m, token, "list_transactions")
    assert (found["transactions"], found["matching_total"]) == ([], "0.00")
    month = await call(m, token, "get_calendar_month")
    assert month["summary"]["commitments_reserved"] in (None, "0.00")
    assert month["summary"]["total_spent"] == "0.00"
    assert {c["group"] for c in month["categories"]} <= {"everyday", "set_aside"}
    assert not {c["category"] for c in month["categories"]} & BILLS
    assert {day["spent"] for day in month["days"]} <= {None, "0.00"}
    return month


async def test_signing_up_stores_the_account_and_nothing_else(mcp, connection):
    user, token = await signed_up(mcp, connection, "fresh.only@example.test")
    m = mcp.at(dec(1))
    assert await held(connection, user) == set()
    month = await assert_nothing_owed_or_spent(m, token)
    assert (month["plan_status"], month["categories"]) == ("not_generated", [])
    known = (await call(m, token, "get_setup_status"))["known"]
    assert {k: v for k, v in known.items() if v not in (None, [])} == {}


@pytest.mark.parametrize("answers", [[], NO_PAYMENTS], ids=["unsaid", "none"])
async def test_onboarding_from_scratch_adds_nothing_nobody_said(
    mcp, connection, answers
):
    """Whether the person says they have no regular payments or says nothing
    about them and keeps a first draft."""
    user, token = await signed_up(mcp, connection, "fresh.start@example.test")
    m = mcp.at(dec(1))
    await call(m, token, "update_financial_profile", PROFILE)
    if answers:
        await call(m, token, "update_financial_profile", {"setup_answers": answers})
    stated = {"mcp_setup_answers"} if answers else set()

    draft = await call(m, token, "preview_monthly_budget")
    assert (draft["fixed_obligations"], draft["fixed_obligations_total"]) == (
        [],
        "0.00",
    )
    lines = {a["category"]: a for a in draft["category_allocations"]}
    assert lines and {a["line_status"] for a in lines.values()} == {"mita_suggested"}
    assert not set(lines) & BILLS
    assert await held(connection, user) == stated  # a preview stores nothing

    await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    assert await held(connection, user) == stated | {"daily_plan"}
    month = await assert_nothing_owed_or_spent(m, token)
    planned = {c["category"]: c["planned"] for c in month["categories"]}
    savings = {c["category"] for c in month["categories"] if c["group"] == "set_aside"}
    assert {k: v for k, v in planned.items() if k not in savings} == {
        k: a["amount"] for k, a in lines.items()
    }
    assert [planned[s] for s in savings] == ["500.00"]

    # The next month continues the same lines and no other, in ChatGPT's
    # preview and in the plan the app's own first read creates.
    ahead = await call(m, token, "preview_monthly_budget", {"month": "2027-01"})
    assert ahead["fixed_obligations"] == []
    assert {a["category"] for a in ahead["category_allocations"]} == set(lines)

    def roll(sync_connection):
        from app.services.monthly_plan_service import ensure_month_plan, month_base_plan

        with Session(
            bind=sync_connection, join_transaction_mode="create_savepoint"
        ) as db:
            assert ensure_month_plan(db, user.id, 2027, 1).source == "rollover"
            return {line for _day, line in month_base_plan(db, user.id, 2027, 1)}

    assert await connection.run_sync(roll) == set(lines) | savings
    assert await held(connection, user) == stated | {"daily_plan"}


async def test_the_only_bill_and_the_only_expense_are_the_ones_named(mcp, connection):
    """One payment and one purchase said: one of each, everywhere."""
    user, token = await signed_up(mcp, connection, "fresh.named@example.test")
    m = mcp.at(dec(1))
    await call(m, token, "update_financial_profile", PROFILE)
    said = {"name": "Car insurance", "amount": "120.00", "category": "insurance"}
    await call(
        m,
        token,
        "add_recurring_expense",
        {**said, "recurrence": "monthly", "day_of_month": 10, "idempotency_key": key()},
    )
    done = [
        {"topic": "regular_payments", "answer": "described"},
        {"topic": "everyday_spending", "answer": "skipped"},
    ]
    await call(m, token, "update_financial_profile", {"setup_answers": done})
    draft = await call(m, token, "preview_monthly_budget")
    assert [o["amount"] for o in draft["fixed_obligations"]] == ["120.00"]
    assert draft["fixed_obligations_total"] == "120.00"
    assert not {a["category"] for a in draft["category_allocations"]} & BILLS
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})
    coffee = {"amount": "4.50", "category": "dining", "merchant": "Blue Bottle"}
    await call(m, token, "add_transaction", {**coffee, "idempotency_key": key()})

    rows = await everything(connection, user)
    assert [(r["merchant"], r["amount"]) for r in rows["scheduled_expenses"]] == [
        ("Car insurance", 120.0)
    ]
    assert [(r["merchant"], r["amount"]) for r in rows["transactions"]] == [
        ("Blue Bottle", 4.5)
    ]
    assert "goals" not in rows and "obligation_payments" not in rows
    month = await call(m, token, "get_calendar_month")
    bills = [
        c for c in month["categories"] if c["group"] not in ("everyday", "set_aside")
    ]
    assert [(c["category_label"], c["planned"]) for c in bills] == [
        ("Car insurance", "120.00")
    ]
    assert month["summary"]["total_spent"] == "4.50"

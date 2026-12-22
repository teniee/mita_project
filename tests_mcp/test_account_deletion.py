"""Deleting an account made in ChatGPT ends the connection and leaves nothing
behind (release audit, 2026-12-22). The privacy text promises it: "deleting
your MITA account deletes your records, feedback, usage statistics and
connection". The same service answers the app's own request
(``app/tests/test_account_deletion.py``: every table, all or nothing)."""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.account_deletion import delete_account
from tests_mcp.test_forget_us_state import call, dec, everything, key
from tests_mcp.test_oauth_flow import exchange
from tests_mcp.test_registration import (
    NEW_PASSWORD,
    _login_url,
    _sign_in,
    _sign_up,
    _user_row,
)

PROFILE = {
    "monthly_net_income": "5200.00",
    "currency": "USD",
    "timezone": "America/Los_Angeles",
    "household_size": 1,
    "monthly_savings_target": "500.00",
    "country": "US",
    "us_state": "US-CA",
}


async def a_used_account(mcp, connection, email):
    """Sign-up page, OAuth code, then something of every kind through the
    tools: a payment, an expense linked to it, a goal, a plan, feedback."""
    async with mcp.http() as http:
        client_id, verifier, login_url = await _login_url(http)
        _, done = await _sign_up(http, login_url, email, usage="on")
        code = parse_qs(urlparse(done.headers["location"]).query)["code"][0]
        tokens = (await exchange(http, client_id, code, verifier)).json()
    user = await _user_row(connection, email)
    m, token = mcp.at(dec(1)), tokens["access_token"]
    await call(m, token, "update_financial_profile", PROFILE)
    said = {"name": "Car insurance", "amount": "120.00", "category": "insurance"}
    await call(
        m,
        token,
        "add_recurring_expense",
        {**said, "recurrence": "monthly", "day_of_month": 15, "idempotency_key": key()},
    )
    saved = await call(m, token, "get_recurring_expenses")
    (bill,) = saved["scheduled_recurring"]
    paid = {
        "amount": "120.00",
        "category": "insurance",
        "obligation_ref": bill["obligation_ref"],
    }
    await call(m, token, "add_transaction", {**paid, "idempotency_key": key()})
    draft = await call(m, token, "preview_monthly_budget")
    await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    await call(
        m,
        token,
        "submit_feedback",
        {
            "type": "praise",
            "feature_area": "budget",
            "message": "A fictional note",
            "idempotency_key": key(),
        },
    )
    return user, client_id, tokens


async def test_nothing_is_left_and_the_connection_is_over(mcp, connection):
    leaving, client_id, tokens = await a_used_account(
        mcp, connection, "leaving@example.test"
    )
    staying, _, other = await a_used_account(mcp, connection, "staying@example.test")
    before = await everything(connection, staying)
    assert {"transactions", "obligation_payments", "product_feedback"} <= set(before)
    assert set(await everything(connection, leaving)) == set(before)

    async with AsyncSession(
        bind=connection, join_transaction_mode="create_savepoint"
    ) as db:
        gone = await delete_account(db, leaving.id)
        await db.commit()
    assert gone["users"] == 1 and gone["transactions"] == 1

    assert await everything(connection, leaving) == {}
    assert await everything(connection, staying) == before
    # ChatGPT's registration is not the person's and stays
    clients = "SELECT count(*) FROM mcp_oauth_clients WHERE client_id = :c"
    found = await connection.execute(text(clients), {"c": client_id})
    assert found.scalar_one() == 1

    # The access token, the refresh token and the password are all worth nothing
    m = mcp.at(dec(1))
    refused = await m.call(tokens["access_token"], "get_setup_status")
    assert refused.is_error
    assert refused.structured_content["error"]["category"] == "auth"
    async with mcp.http() as http:
        renewed = await http.post(
            "/token",
            data={
                "grant_type": "refresh_token",
                "refresh_token": tokens["refresh_token"],
                "client_id": client_id,
            },
        )
        _, _, login_url = await _login_url(http)
        again = await _sign_in(http, login_url, "leaving@example.test", NEW_PASSWORD)
    assert (renewed.status_code, renewed.json()["error"]) == (400, "invalid_grant")
    assert "location" not in again.headers
    # The other person's connection works as before
    known = (await call(m, other["access_token"], "get_setup_status"))["known"]
    assert known["monthly_net_income"] == "5200.00"

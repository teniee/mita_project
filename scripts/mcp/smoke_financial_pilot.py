"""Exercise the synthetic pilot on the exact staging build. No credentials in output.

The operator supplies a fresh random suffix, so the exact account can be
removed over the private database connection even if a check fails.
"""

import argparse
import asyncio
import re
import secrets
from datetime import date, timedelta

from smoke_release_212 import (
    PASSED,
    PacedSession,
    assert_writable_target,
    build,
    check,
    connect,
    key,
    onboarding,
)

STAGING = "https://mita-mcp-staging-staging.up.railway.app"


async def exercise(s):
    await onboarding(s)
    today = date.fromisoformat((await s.call("get_spending_now"))["date"])
    payday = today + timedelta(days=1)
    await s.call("update_financial_profile", dict(next_income_date=payday.isoformat()))
    draft = await s.call(
        "preview_monthly_budget",
        dict(
            budget_lines=[
                dict(
                    label="Gallery",
                    amount="180",
                    replaces=["entertainment events"],
                    counts=[],
                )
            ]
        ),
    )
    await s.call(
        "save_monthly_budget",
        dict(draft_token=draft["draft_token"], preliminary_confirmed=True),
    )
    result = await s.call(
        "add_transaction",
        dict(
            amount="27", category="entertainment", one_off=True, idempotency_key=key()
        ),
    )
    check(
        "unlinked expense does not use a custom line",
        not result["transactions"][0].get("counts_on"),
    )
    await s.call("get_budget_forecast")
    first = await s.call(
        "set_money_on_hand",
        dict(amount="125", complete=True, included_savings="35", idempotency_key=key()),
    )
    cash = first["cash"]
    check("only the stated savings are included", cash["free_cash"] == "90.00")
    if today.month == payday.month:
        check("cash limits the budget", cash.get("available") == "90.00")
    for tool in ("get_spending_now", "get_calendar_month", "show_financial_calendar"):
        check(tool + " agrees with the balance", (await s.call(tool))["cash"] == cash)
    pay = dict(
        day=today.isoformat(),
        amount="10",
        kind="pay",
        included_in_balance=False,
        idempotency_key=key(),
    )
    saved = await s.call("record_income", pay)
    again = await s.call("record_income", pay)
    check(
        "income counted once",
        again["status"] == "replayed"
        and again["entry"] == saved["entry"]
        and again["cash"]["calculated_balance"] == "135.00",
    )
    ref = saved["entry"]["ref"]
    revised = await s.call(
        "correct_income", dict(ref=ref, version=1, amount="11", idempotency_key=key())
    )
    check(
        "correction changes cash only",
        revised["cash"]["calculated_balance"] == "136.00"
        and revised["cash"]["month_remaining"] == cash["month_remaining"],
    )
    await s.call(
        "correct_income", dict(ref=ref, version=2, cancel=True, idempotency_key=key())
    )
    second = await s.call(
        "set_money_on_hand",
        dict(
            amount="120",
            complete=True,
            included_savings="35",
            previous_ref=first["entry"]["ref"],
            idempotency_key=key(),
        ),
    )
    check(
        "difference stays outside the budget",
        second["cash"]["difference"] == "-5.00"
        and second["cash"]["month_remaining"] == cash["month_remaining"],
    )
    await s.call(
        "cancel_balance_check",
        dict(
            ref=second["entry"]["ref"], version=1, confirmed=True, idempotency_key=key()
        ),
    )
    history = await s.call("get_money_history")
    check(
        "history reflects both cancellations",
        len(history["entries"]) == 3 and history["cash"] == cash,
    )


async def run(base, expected, suffix):
    if (
        base != STAGING
        or not re.fullmatch("[0-9a-f]{40}", expected)
        or not re.fullmatch("[0-9a-f]{24}", suffix)
    ):
        raise ValueError(
            "Require the isolated staging URL, full SHA and a fresh random tag."
        )
    assert_writable_target(base, purpose="financial pilot")
    await build(base, expected)
    tokens = await connect(
        base,
        f"pilot215-{suffix}@example.test",
        "Synthetic-" + secrets.token_urlsafe(20) + "!",
        register=True,
    )
    async with PacedSession(base, tokens["access"], "pilot-215") as s:
        await exercise(s)
    print(f"Pilot complete with {len(PASSED)} checks. Remove the synthetic account.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--expect-commit", required=True)
    parser.add_argument("--suffix", required=True)
    args = parser.parse_args()
    asyncio.run(run(args.base_url, args.expect_commit, args.suffix))

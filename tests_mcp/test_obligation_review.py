"""A saved payment the user never had can be corrected — and nothing else
moves (owner brief 2026-12-18, §4; evidence matrix A4).

Fictional account, the brief's own figures: €2,500 a month after tax, two
people, €400 savings, Sofia; a "Rent" of €700 on the 1st saved before MITA
kept who confirmed what (``origin`` unknown, no review row). Today is Friday
18 December 2026, 12:00 local.
"""

from __future__ import annotations

import secrets
from datetime import date, datetime, timezone
from decimal import Decimal

from tests_mcp.conftest import structured

SOFIA = "Europe/Sofia"
DEC_18 = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)
PROFILE = {
    "monthly_net_income": "2500.00",
    "currency": "EUR",
    "timezone": SOFIA,
    "household_size": 2,
    "monthly_savings_target": "400.00",
}


def key() -> str:
    return secrets.token_urlsafe(12)


async def call(m, token, tool, arguments=None):
    return structured(await m.call(token, tool, arguments or {}))


async def refused(m, token, tool, arguments) -> str:
    result = await m.call(token, tool, arguments)
    assert result.is_error, result.structured_content
    return result.content[0].text


async def account(mcp, seed, *, rent_amount="700.00", name="Rent"):
    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    m = mcp.at(DEC_18)
    token = m.token(user)
    await call(m, token, "update_financial_profile", dict(PROFILE))
    # saved before 2.12: no review row, origin unknown — "unconfirmed"
    await seed.scheduled(
        user,
        category="rent",
        amount=Decimal(rent_amount),
        merchant=name,
        scheduled_date=date(2026, 12, 1),
        day_of_month=1,
        recurrence="monthly",
    )
    return user, m, token


async def saved_december(m, token):
    draft = await call(m, token, "preview_monthly_budget")
    saved = await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    assert saved["status"] in ("saved", "replaced"), saved
    return draft


async def rent_ref(m, token, name="Rent"):
    found = await call(m, token, "get_recurring_expenses")
    return [item for item in found["scheduled_recurring"] if item["merchant"] == name]


async def review(m, token, ref, action, **extra):
    return await call(
        m,
        token,
        "review_recurring_expense",
        {"obligation_ref": ref, "action": action, **extra},
    )


async def apply(m, token, review_token, idempotency_key=None):
    return await call(
        m,
        token,
        "apply_recurring_expense_review",
        {"review_token": review_token, "idempotency_key": idempotency_key or key()},
    )


async def held(m, token) -> str:
    return (await call(m, token, "get_budget_forecast"))["commitments_reserved"]


# --- a legacy payment is asked about once, never assumed ---------------------


async def test_a_legacy_payment_is_asked_about_never_assumed(mcp, seed):
    _user, m, token = await account(mcp, seed)
    status = await call(m, token, "get_setup_status")
    conflicts = status["state"]["conflicts"]
    assert [(c["name"], c["amount"], c["currency"]) for c in conflicts] == [
        ("Rent", "700.00", "EUR")
    ]
    assert "Is it still current?" in conflicts[0]["question"]
    assert status["state"]["stop_reason"] == "obligations_to_confirm"
    # before a budget is built on it, it is asked about
    assert status["suggested_next_step"] == status["state"]["next_action"]
    assert status["state"]["next_action"] == "review_obligations"

    [rent] = await rent_ref(m, token)
    assert (rent["reliability"], rent["saved_in"]) == ("unconfirmed", "unknown")

    # a payment the user states now is theirs: never a conflict
    await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": "Gym",
            "amount": "30.00",
            "category": "entertainment",
            "recurrence": "monthly",
            "day_of_month": 20,
            "idempotency_key": key(),
        },
    )
    found = await call(m, token, "get_recurring_expenses")
    by_name = {i["merchant"]: i for i in found["scheduled_recurring"]}
    assert by_name["Gym"]["reliability"] == "user_stated"
    status = await call(m, token, "get_setup_status")
    assert [c["name"] for c in status["state"]["conflicts"]] == ["Rent"]

    # "yes, it is current" ends the question
    checked = await review(m, token, rent["obligation_ref"], "confirm")
    assert checked["after"] == checked["before"]
    await apply(m, token, checked["review_token"])
    status = await call(m, token, "get_setup_status")
    assert status["state"]["conflicts"] == []
    [rent] = await rent_ref(m, token)
    assert rent["reliability"] == "user_confirmed"


# --- "not mine": out of new budgets, the saved reserve kept until re-saved ---


async def test_not_mine_keeps_the_saved_reserve_until_a_corrected_plan(mcp, seed):
    user, m, token = await account(mcp, seed)
    before_draft = await saved_december(m, token)
    assert before_draft["fixed_obligations_total"] == "700.00"
    assert await held(m, token) == "700.00"
    [rent] = await rent_ref(m, token)

    shown = await review(m, token, rent["obligation_ref"], "not_mine")
    assert shown["status"] == "review"
    assert shown["after"]["active"] is False
    effect = shown["this_month"]
    assert (effect["amount_before"], effect["amount_after"]) == ("700.00", "0.00")
    assert effect["due_dates_before"] == ["2026-12-01"]
    assert effect["due_dates_after"] == []
    assert effect["saved_plan_holds"] == "700.00"
    assert effect["kept_until_corrected_plan"] is True
    # a review changes nothing
    assert len(await rent_ref(m, token)) == 1
    assert await held(m, token) == "700.00"

    applied = await apply(m, token, shown["review_token"])
    assert applied["status"] == "applied"
    assert applied["reliability"] == "rejected"
    assert applied["can_undo"] is True
    assert await rent_ref(m, token) == []
    # the old reserve still applies, and is said to — never freed silently
    assert await held(m, token) == "700.00"
    assert any(
        "held until the user saves a corrected plan" in n for n in applied["notes"]
    )

    # the corrected preview leaves it out; saving it frees the money
    corrected = await call(m, token, "preview_monthly_budget")
    assert corrected["fixed_obligations_total"] == "0.00"
    assert corrected["fixed_obligations"] == []
    await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": corrected["draft_token"], "preliminary_confirmed": True},
    )
    assert await held(m, token) == "0.00"

    # undo: the payment is back, exactly as it was, held again
    back = await review(m, token, rent["obligation_ref"], "undo")
    assert back["after"]["active"] is True
    assert back["after"]["amount"] == "700.00"
    await apply(m, token, back["review_token"])
    [again] = await rent_ref(m, token)
    assert again["reliability"] == "unconfirmed"
    assert await held(m, token) == "700.00"


async def test_a_partial_payment_stays_paid_after_a_denial(mcp, seed):
    _user, m, token = await account(mcp, seed)
    await saved_december(m, token)
    [rent] = await rent_ref(m, token)
    await call(
        m,
        token,
        "add_transaction",
        {
            "amount": "300.00",
            "category": "rent",
            "obligation_ref": rent["obligation_ref"],
            "date": "2026-12-01",
            "idempotency_key": key(),
        },
    )
    assert await held(m, token) == "400.00"
    shown = await review(m, token, rent["obligation_ref"], "not_mine")
    assert shown["linked_payments"] == {"count": 1, "total": "300.00"}
    await apply(m, token, shown["review_token"])
    # the 300.00 paid stays paid; 400.00 of the saved plan stays held
    assert await held(m, token) == "400.00"
    spent = await call(m, token, "list_transactions", {"start_date": "2026-12-01"})
    assert [t["amount"] for t in spent["transactions"]] == ["300.00"]


# --- retries are safe; a stale review is refused ----------------------------


async def test_a_retry_is_safe_and_a_stale_review_is_refused(mcp, seed):
    _user, m, token = await account(mcp, seed)
    [rent] = await rent_ref(m, token)
    ref = rent["obligation_ref"]
    confirm = await review(m, token, ref, "confirm")
    correct = await review(m, token, ref, "correct", amount="650.00")
    assert correct["after"]["amount"] == "650.00"

    same_key = key()
    first = await apply(m, token, correct["review_token"], same_key)
    again = await apply(m, token, correct["review_token"], same_key)
    assert (first["status"], again["status"]) == ("applied", "already_applied")
    [rent] = await rent_ref(m, token)
    assert rent["amount"] == "650.00"

    # the same review with another key, or a review shown before the change
    text = await refused(
        m,
        token,
        "apply_recurring_expense_review",
        {"review_token": correct["review_token"], "idempotency_key": key()},
    )
    assert "changed after the review" in text
    text = await refused(
        m,
        token,
        "apply_recurring_expense_review",
        {"review_token": confirm["review_token"], "idempotency_key": key()},
    )
    assert "changed after the review" in text
    [rent] = await rent_ref(m, token)
    assert rent["amount"] == "650.00"


async def test_one_of_two_payments_with_one_name_is_corrected(mcp, seed):
    user, m, token = await account(mcp, seed)
    await seed.scheduled(
        user,
        category="rent",
        amount=Decimal("300.00"),
        merchant="Rent",
        scheduled_date=date(2026, 12, 5),
        day_of_month=5,
        recurrence="monthly",
    )
    rents = await rent_ref(m, token)
    assert sorted(r["amount"] for r in rents) == ["300.00", "700.00"]
    small = next(r for r in rents if r["amount"] == "300.00")
    shown = await review(m, token, small["obligation_ref"], "correct", amount="350.00")
    await apply(m, token, shown["review_token"])
    rents = await rent_ref(m, token)
    assert sorted(r["amount"] for r in rents) == ["350.00", "700.00"]


async def test_another_users_payment_is_never_found(mcp, seed):
    _user, m, token = await account(mcp, seed)
    [rent] = await rent_ref(m, token)
    other = await seed.user(currency="EUR", tz=SOFIA)
    other_token = m.token(other)
    text = await refused(
        m,
        other_token,
        "review_recurring_expense",
        {"obligation_ref": rent["obligation_ref"], "action": "not_mine"},
    )
    assert "No saved payment of this user" in text
    shown = await review(m, token, rent["obligation_ref"], "not_mine")
    text = await refused(
        m,
        other_token,
        "apply_recurring_expense_review",
        {"review_token": shown["review_token"], "idempotency_key": key()},
    )
    assert "not valid for this user" in text
    assert len(await rent_ref(m, token)) == 1


# --- "changed from a date" is not "wrong from the start" --------------------


async def test_a_change_from_a_date_keeps_the_earlier_dates(mcp, seed):
    _user, m, token = await account(mcp, seed)
    [rent] = await rent_ref(m, token)
    text = await refused(
        m,
        token,
        "review_recurring_expense",
        {
            "obligation_ref": rent["obligation_ref"],
            "action": "change_from",
            "amount": "750.00",
            "effective_from": "2026-12-01",
        },
    )
    assert "use 'correct'" in text
    shown = await review(
        m,
        token,
        rent["obligation_ref"],
        "change_from",
        amount="750.00",
        effective_from="2027-01-01",
    )
    assert shown["successor"]["first_date"] == "2027-01-01"
    assert shown["this_month"]["amount_after"] == "700.00"  # December keeps 700
    applied = await apply(m, token, shown["review_token"])
    assert applied["successor_ref"]
    [now] = await rent_ref(m, token)
    assert (now["amount"], now["due_date"], now["reliability"]) == (
        "750.00",
        "2027-01-01",
        "user_confirmed",
    )
    december = await call(m, token, "preview_monthly_budget")
    january = await call(m, token, "preview_monthly_budget", {"month": "2027-01"})
    assert december["fixed_obligations_total"] == "700.00"
    assert january["fixed_obligations_total"] == "750.00"


async def test_stopping_never_orphans_a_linked_payment(mcp, seed):
    _user, m, token = await account(mcp, seed)
    [rent] = await rent_ref(m, token)
    await call(
        m,
        token,
        "add_transaction",
        {
            "amount": "700.00",
            "category": "rent",
            "obligation_ref": rent["obligation_ref"],
            "date": "2026-12-01",
            "idempotency_key": key(),
        },
    )
    text = await refused(
        m,
        token,
        "review_recurring_expense",
        {
            "obligation_ref": rent["obligation_ref"],
            "action": "stop_from",
            "effective_from": "2026-12-01",
        },
    )
    assert "2026-12-01" in text
    shown = await review(
        m, token, rent["obligation_ref"], "stop_from", effective_from="2027-01-01"
    )
    await apply(m, token, shown["review_token"])
    january = await call(m, token, "preview_monthly_budget", {"month": "2027-01"})
    assert january["fixed_obligations_total"] == "0.00"
    december = await call(m, token, "preview_monthly_budget")
    assert december["fixed_obligations_total"] == "700.00"

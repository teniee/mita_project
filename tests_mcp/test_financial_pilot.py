"""Exercise the gated financial model through real MCP requests and PostgreSQL."""

import random
from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace
from uuid import UUID

import pytest

from app.mcp.queries.cash import Movement, limits, reconcile
from app.mcp.serializers import profile_id
from app.services.financial_features import enabled
from tests_mcp.calendar_scenes import key, newcomer


@pytest.fixture
def pilot(monkeypatch):
    for flag in ("FORECAST_V2", "MONTH_RULES", "MONEY_ON_HAND"):
        monkeypatch.setenv("MITA_" + flag, "1")


def person(mcp, seed, **kwargs):
    return newcomer(mcp, seed, (2026, 12, 22), income="3000.00", **kwargs)


async def checkpoint(me, amount="125", savings="0", **extra):
    return await me.ask(
        "set_money_on_hand",
        amount=amount,
        included_savings=savings,
        complete=extra.pop("complete", True),
        idempotency_key=key(),
        **extra
    )


def test_pilot_cannot_activate_in_production_or_for_regular_staging_accounts(
    monkeypatch, pilot
):
    monkeypatch.setenv("ENVIRONMENT", "staging")
    assert not enabled("MONEY_ON_HAND", SimpleNamespace(email="regular@example.test"))
    assert not enabled(
        "MONEY_ON_HAND", SimpleNamespace(email="pilot215-one@example.com")
    )
    assert enabled("MONEY_ON_HAND", SimpleNamespace(email="pilot215-one@example.test"))
    monkeypatch.setenv("ENVIRONMENT", "production")
    assert not enabled(
        "MONEY_ON_HAND", SimpleNamespace(email="pilot215-one@example.test")
    )


def test_staging_money_exception_is_exact_and_respects_the_switch(monkeypatch):
    user = SimpleNamespace(user_id=UUID(int=1), email="one@example.test")
    other = SimpleNamespace(user_id=UUID(int=2), email=user.email)
    selected = profile_id(user.user_id)
    assert selected == "prf_669fd8499960d8f0"  # Original format for UUID(int=1).
    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.setenv("MITA_MONEY_ON_HAND", "on")
    for bad in ("", "*", user.email, selected[:-1], selected + ",*", str(user.user_id)):
        monkeypatch.setenv("MITA_STAGING_MONEY_PROFILE", bad)
        assert not enabled("MONEY_ON_HAND", user)
    monkeypatch.setenv("MITA_STAGING_MONEY_PROFILE", selected)
    assert enabled("MONEY_ON_HAND", user)
    assert not enabled("MONEY_ON_HAND", other)
    assert not enabled("MONEY_ON_HAND")
    assert not enabled("MONTH_RULES", user)
    assert not enabled("FORECAST_V2", user)
    monkeypatch.setenv("MITA_MONEY_ON_HAND", "off")
    assert not enabled("MONEY_ON_HAND", user)
    monkeypatch.setenv("MITA_MONEY_ON_HAND", "on")
    for env in ("prod", "production", "unknown"):
        monkeypatch.setenv("ENVIRONMENT", env)
        assert not enabled("MONEY_ON_HAND", user)


async def test_existing_staging_profile_can_try_cash_in_the_same_chat(
    mcp, seed, monkeypatch
):
    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.delenv("MITA_STAGING_MONEY_PROFILE", raising=False)
    async with person(mcp, seed) as me:
        await me.budget([("Art fair", "180", [])])
        assert (await me.call("get_money_history")).is_error
        profile = await me.ask("get_profile")
        monkeypatch.setenv("MITA_STAGING_MONEY_PROFILE", profile["id"])
        assert (await me.ask("get_money_history"))["entries"] == []
        await me.ask("update_financial_profile", next_income_date="2026-12-30")
        first = await checkpoint(me, amount="110", savings="10")
        assert first["cash"]["available"] == "100.00"
        me.on(2026, 12, 23)
        await me.ask(
            "record_income",
            amount="15",
            kind="pay",
            day="2026-12-23",
            idempotency_key=key(),
        )
        history = await me.ask("get_money_history")
        assert history["cash"]["available"] == "115.00"
        assert (await me.ask("get_calendar_month"))["cash"] == history["cash"]
        assert (await me.ask("get_spending_now"))["cash"] == history["cash"]
        monkeypatch.delenv("MITA_STAGING_MONEY_PROFILE")
        assert (await me.call("get_money_history")).is_error
        assert not (await me.ask("get_calendar_month")).get("cash")
        monkeypatch.setenv("MITA_STAGING_MONEY_PROFILE", profile["id"])
        assert (await me.ask("get_money_history")) == history
    async with person(mcp, seed) as other:
        assert (await other.call("get_money_history")).is_error
        assert (
            await other.call(
                "set_money_on_hand",
                amount=10,
                complete=True,
                included_savings=0,
                idempotency_key=key(),
            )
        ).is_error
        assert (
            await other.call("update_financial_profile", next_income_date="2026-12-30")
        ).is_error


def test_reconcile_matches_independent_running_totals():
    assert limits(D(125), D(0), D(50), D(0), D(180)) == (D(75), 0, 75)
    assert limits(D(125), D(35), D(50), D(0), D(180)) == (40, 0, 40)
    assert limits(D(125), D(0), D(50), D(0), D(40)) == (75, 0, 40)
    assert limits(D(-5), D(0), D(50), D(0), D(40)) == (-55, 55, 0)
    rng = random.Random(215)
    for _ in range(25):
        a, b = [
            SimpleNamespace(day=date(2026, 2, n), id=n, amount=D(120), currency="USD")
            for n in (1, 14)
        ]
        rows = []
        expected = D(120)
        actual = D(120)
        for _ in range(80):
            d = rng.randrange(2, 29)
            v = D(rng.randrange(-800, 1000)) / 100
            rows.append(
                Movement(
                    date(2026, 2, d),
                    v,
                    "USD",
                    14 if d == 14 else None,
                    True if d == 14 else None,
                )
            )
            if d <= 14:
                expected += v
            else:
                actual += v
            assert reconcile([a, b], rows) == (actual, D(120) - expected)


async def test_opt_out_by_default(mcp, seed):
    async with person(mcp, seed) as me:
        assert (
            await me.call(
                "set_money_on_hand",
                amount=90,
                complete=True,
                included_savings=0,
                idempotency_key=key(),
            )
        ).is_error


async def test_balance_bill_and_receipts(mcp, seed, pilot):
    async with person(mcp, seed, payments="described", savings="350") as me:
        await me.bill("Utilities", "50", "utilities", 26)
        await me.budget([("Art fair", "180", [])])
        info = await me.ask("update_financial_profile", next_income_date="2026-12-30")
        assert info["profile"]["next_income_date"] == "2026-12-30"
        first = await checkpoint(me)
        c = first["cash"]
        assert c["available"] == "75.00" and c["bills_due"] == "50.00", c
        assert (await me.ask("get_spending_now"))["cash"] == c
        assert (await me.ask("get_calendar_month"))["cash"] == c
        assert (await me.ask("show_financial_calendar"))["cash"] == c
        me.on(2026, 12, 23)
        await me.pay("Utilities", me.today, "20.00")
        c = (await me.ask("get_spending_now"))["cash"]
        assert (c["calculated_balance"], c["bills_due"], c["available"]) == (
            "105.00",
            "30.00",
            "75.00",
        )
        args = dict(amount="300", kind="pay", day="2026-12-23", idempotency_key=key())
        record = await me.ask("record_income", **args)
        again = await me.ask("record_income", **args)
        assert record["entry"] == again["entry"] and again["status"] == "replayed"
        assert again["cash"]["calculated_balance"] == "405.00"
        assert again["cash"]["month_remaining"] == c["month_remaining"]
        assert (await me.call("record_income", **{**args, "amount": "301"})).is_error
        rid = record["entry"]["ref"]
        fixed = await me.ask(
            "correct_income", ref=rid, version=1, amount=200, idempotency_key=key()
        )
        assert fixed["cash"]["calculated_balance"] == "305.00"
        assert (
            await me.call(
                "correct_income", ref=rid, version=1, cancel=True, idempotency_key=key()
            )
        ).is_error
        cancelled = await me.ask(
            "correct_income", ref=rid, version=2, cancel=True, idempotency_key=key()
        )
        assert cancelled["cash"]["calculated_balance"] == "105.00"
        assert (
            await me.call(
                "record_income",
                day="2026-12-28",
                amount=5,
                kind="pay",
                idempotency_key=key(),
            )
        ).is_error
        assert (
            await me.call(
                "record_income",
                day="2026-12-22",
                amount=5,
                kind="transfer",
                idempotency_key=key(),
            )
        ).is_error


async def test_reconciliation_creates_no_expense_and_moves_across_boundary(
    mcp, seed, pilot
):
    async with person(mcp, seed) as me:
        await me.budget([("Gifts", "180", [])])
        first = await checkpoint(me)
        assert "available" not in first["cash"] or first["cash"]["available"] is None
        me.on(2026, 12, 24)
        second = await checkpoint(me, "118.50", previous_ref=first["entry"]["ref"])
        assert second["cash"]["difference"] == "-6.50"
        assert (await me.ask("get_spending_now"))["spent_this_month"] == "0.00"
        assert (
            await me.call(
                "add_transaction",
                category="groceries",
                amount="6.50",
                idempotency_key=key(),
            )
        ).is_error
        txn = await me.spend(
            me.today,
            "6.50",
            "category:groceries",
            included_in_balance=True,
            one_off=True,
        )
        cash = (await me.ask("get_spending_now"))["cash"]
        assert cash["difference"] == "0.00" and cash["calculated_balance"] == "118.50"
        me.on(2026, 12, 25)
        await me.ask("update_transaction", ref=txn["ref"], date="2026-12-25")
        cash = (await me.ask("get_spending_now"))["cash"]
        assert cash["difference"] == "-6.50" and cash["calculated_balance"] == "112.00"
        assert (
            await me.call("update_transaction", ref=txn["ref"], date="2026-12-24")
        ).is_error
        await me.ask("update_transaction", ref=txn["ref"], date="2026-12-23")
        assert (await me.ask("get_spending_now"))["cash"]["difference"] == "0.00"
        ref = second["entry"]["ref"]
        assert (
            await me.call(
                "cancel_balance_check",
                ref=ref,
                version=1,
                confirmed=False,
                idempotency_key=key(),
            )
        ).is_error
        cancelled = await me.ask(
            "cancel_balance_check",
            ref=ref,
            version=1,
            confirmed=True,
            idempotency_key=key(),
        )
        assert cancelled["cash"]["confirmed_amount"] == "125.00"
        assert cancelled["cash"]["calculated_balance"] == "118.50"


async def test_coverage_and_cross_month(mcp, seed, pilot):
    async with person(mcp, seed, payments="described", tz="America/New_York") as me:
        await me.bill("Housing", "620.00", "rent", 1)
        await me.budget([("Art fair", "180.00", [])])
        me.on(2026, 12, 30)
        await me.ask("update_financial_profile", next_income_date="2027-01-05")
        first = await checkpoint(me, "700.00")
        c = first["cash"]
        assert D(c["free_cash"]) <= 80 and not c.get("available"), c
        assert c["uncovered_from"] == "2027-01-01"
        me.on(2027, 1, 6)
        assert (await me.ask("get_spending_now"))["cash"]["refresh_suggested"]
        me.on(2027, 1, 13)
        assert not (await me.ask("get_spending_now"))["cash"]["balance_known"]
        partial = await checkpoint(
            me, "35", previous_ref=first["entry"]["ref"], complete=False
        )
        assert not partial["cash"]["balance_known"] and not partial["cash"].get(
            "available"
        )


async def test_rules_and_history(mcp, seed, pilot):
    async with person(mcp, seed) as me:
        base = dict(label="Day trip", amount="180", replaces=["entertainment events"])
        draft = await me.ask("preview_monthly_budget", budget_lines=[base])
        assert "automatically" in str(draft) or "No automatic link" in str(draft)
        await me.ask(
            "save_monthly_budget",
            draft_token=draft["draft_token"],
            preliminary_confirmed=True,
        )
        txn = await me.spend(me.today, "27", "category:entertainment")
        assert not txn.get("counts_on")
        before = (await me.ask("get_spending_now"))["spent_this_month"]
        params = dict(budget_lines=[{**base, "counts": ["entertainment events"]}])
        preview = await me.ask("preview_monthly_budget", **params)
        assert "27.00" in str(preview["warnings"])
        assert (
            await me.call(
                "save_monthly_budget",
                draft_token=preview["draft_token"],
                preliminary_confirmed=True,
            )
        ).is_error
        changed = await me.ask("preview_monthly_budget", apply_existing=True, **params)
        await me.ask(
            "save_monthly_budget",
            draft_token=changed["draft_token"],
            preliminary_confirmed=True,
        )
        now = await me.ask("get_spending_now")
        assert now["spent_this_month"] == before == "27.00"
        other = await me.ask(
            "preview_monthly_budget",
            month="2027-01",
            budget_lines=[{**base, "counts": []}],
        )
        await me.ask(
            "save_monthly_budget",
            draft_token=other["draft_token"],
            preliminary_confirmed=True,
        )
        me.on(2027, 1, 5)
        await me.ask("update_transaction", ref=txn["ref"], date="2026-12-23")
        dec = await me.ask("get_calendar_month", year=2026, month=12)
        line = next(x for x in dec["categories"] if x["category_label"] == "Day trip")
        assert line["spent"] == "27.00", line
        moved = await me.ask("update_transaction", ref=txn["ref"], date="2027-01-03")
        assert "counts_on" not in str(moved) or not moved["transaction"].get(
            "counts_on"
        )


async def test_forecast_scenario(mcp, seed, pilot):
    async with person(mcp, seed, payments="described") as me:
        await me.bill("Housing", "1400", "rent", 23)
        await me.budget([("Groceries", "350", ["groceries"])])
        me.on(2026, 12, 23)
        await me.pay("Housing", me.today, "1400")
        await me.spend(me.today, "80", "Groceries", one_off=False)
        assert (await me.ask("get_budget_forecast"))["status"] == "no_data"
        me.on(2026, 12, 25)
        out = await me.spend(me.today, "40", "Groceries", one_off=True)
        f = await me.ask("get_budget_forecast")
        assert f["current_daily_pace"] == "20.00", f
        assert D(f["projected_month_end_balance"]) == D(f["left_to_spend"]) - 120
        await me.ask("update_transaction", ref=out["ref"], one_off=False)
        assert (await me.ask("get_budget_forecast"))["current_daily_pace"] == "30.00"


async def test_reserve_dated_purchase_once_and_release_partial_payment(
    mcp, seed, pilot
):
    async with person(mcp, seed) as me:
        draft = await me.ask(
            "preview_monthly_budget",
            budget_lines=[
                dict(label="Tickets", amount="50", only_this_month=True),
                dict(label="Meals", amount="250"),
            ],
            spending_patterns=[
                dict(
                    line="Tickets",
                    kind="planned",
                    frequency="dates",
                    days_of_month=[24],
                )
            ],
        )
        await me.ask(
            "save_monthly_budget",
            draft_token=draft["draft_token"],
            preliminary_confirmed=True,
        )
        await me.ask("update_financial_profile", next_income_date="2026-12-26")
        c = (await checkpoint(me, "140", "15"))["cash"]
        assert c["purchases_due"] == "50.00" and c["available"] == "75.00", c
        assert c["reserved_purchases"][0]["day"] == "2026-12-24"
        me.on(2026, 12, 23)
        await me.spend(me.today, "20", "Tickets")
        c = (await me.ask("get_spending_now"))["cash"]
        assert (c["calculated_balance"], c["purchases_due"], c["available"]) == (
            "120.00",
            "30.00",
            "75.00",
        ), c


async def test_owner_retry_time_and_negative_balance(mcp, seed, pilot):
    async with person(mcp, seed, tz="America/New_York") as me:
        first = await checkpoint(me, "-5")
        assert first["cash"]["cash_shortfall"] == "5.00"
        data = dict(day="2026-12-22", amount="7", kind="refund", idempotency_key=key())
        assert (
            await me.call("record_income", **data, received_at="2026-12-22T02:00:00Z")
        ).is_error
        data["included_in_balance"] = False
        one = await me.ask("record_income", **data)
        two = await me.ask("record_income", **data)
        assert {one["status"], two["status"]} == {"saved", "replayed"}
        assert one["entry"] == two["entry"]
        assert one["cash"]["calculated_balance"] == "2.00"
        assert len((await me.ask("get_money_history"))["entries"]) == 2
        async with person(mcp, seed) as other:
            assert not (await other.ask("get_money_history"))["entries"]
            assert (
                await other.call(
                    "correct_income",
                    ref=one["entry"]["ref"],
                    version=1,
                    cancel=True,
                    idempotency_key=key(),
                )
            ).is_error
            assert (
                await other.call(
                    "cancel_balance_check",
                    ref=first["entry"]["ref"],
                    version=1,
                    confirmed=True,
                    idempotency_key=key(),
                )
            ).is_error
        assert (await me.ask("get_money_history"))["cash"][
            "calculated_balance"
        ] == "2.00"


async def test_live_scenario_locally(mcp, seed, pilot, monkeypatch):
    from pathlib import Path

    from tests_mcp.calendar_scenes import noon
    from tests_mcp.conftest import mcp_client, started, structured

    monkeypatch.syspath_prepend(
        str(Path(__file__).resolve().parents[1] / "scripts/mcp")
    )
    from smoke_financial_pilot import exercise

    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    harness = mcp.at(noon(2026, 12, 22))
    service = harness._build()
    async with started(service), mcp_client(service, harness.token(user)) as client:

        class Adapter:
            async def call(self, tool, args=None):
                out = await client.call_tool(tool, args or {})
                assert not out.is_error, (tool, out.content[0].text)
                return structured(out)

        await exercise(Adapter())


async def test_legacy_mapping_survives_first_pilot_save(mcp, seed, monkeypatch):
    async with person(mcp, seed) as me:
        await me.budget([("Day trip", "150", ["entertainment events"])])
        await me.spend(me.today, "19", "category:entertainment")
        monkeypatch.setenv("MITA_MONTH_RULES", "1")
        draft = await me.ask(
            "preview_monthly_budget",
            budget_lines=[dict(label="Day trip", amount="170")],
        )
        await me.ask(
            "save_monthly_budget",
            draft_token=draft["draft_token"],
            preliminary_confirmed=True,
        )
        cal = await me.ask("get_calendar_month")
        assert (
            next(
                row for row in cal["categories"] if row["category_label"] == "Day trip"
            )["spent"]
            == "19.00"
        )

"""A purchase planned for one date and paid on another keeps both (2.14.0).

A simulated December: an easel planned for the 23rd and fuel planned
for the 24th were both paid on the 25th. The plan's money for them moves to the
day it is spent (``bill_timing.settle``: right for the sums, and unchanged), but
the calendar then said 137.00 had been *planned* for the 25th and nothing for
the 23rd and the 24th. A date now shows what the plan put there, and says of a
payment what it was planned for.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from tests_mcp import calendar_scenes as scenes

D = Decimal


async def month_of(me) -> dict:
    return await me.ask("get_calendar_month", year=me.today.year, month=me.today.month)


def day_of(cal: dict, day: int) -> dict:
    return cal["days"][day - 1]


def line_of(cal: dict, name: str) -> dict:
    return next(c for c in cal["categories"] if c["category_label"] == name)


def adds_up(cal: dict) -> None:
    """Every date's stored money is named, to the cent, and no date claims
    more than the plan has."""
    flexible = scheduled = moved = D("0")
    for day in cal["days"]:
        parts = [
            D(day[k])
            for k in ("planned_scheduled", "planned_flexible", "moved_by_payments")
        ]
        assert sum(parts) == D(day["planned"]), day["date"]
        assert D(day["planned_scheduled"]) >= 0, day["date"]
        scheduled, flexible = scheduled + parts[0], flexible + parts[1]
        moved += parts[2]
    # purchases keep their own dates and amounts, wherever they were paid
    for line in cal["categories"]:
        for purchase in line["purchases"]:
            on = next(d for d in cal["days"] if d["date"] == purchase["date"])
            assert purchase in on["purchases"], purchase
            assert D(purchase["paid"]) == sum(
                D(x["amount"]) for x in purchase["paid_on"]
            )
            for part in purchase["paid_on"]:
                there = next(d for d in cal["days"] if d["date"] == part["date"])
                named = [
                    x["amount"]
                    for x in there["paid_here"]
                    if (x["category"], x["planned_for"])
                    == (purchase["category"], purchase["date"])
                ]
                same_day = part["date"] == purchase["date"]
                assert named == ([] if same_day else [part["amount"]]), purchase
    planned = sum(D(day["planned"]) for day in cal["days"])
    assert scheduled + flexible + moved == planned


async def test_the_calendar_shows_the_plan_and_the_payment(mcp, seed):
    async with scenes.christmas(mcp, seed) as me:
        cal = await month_of(me)
        assert [day_of(cal, d)["planned_scheduled"] for d in (23, 24, 25)] == [
            "87.00", "50.00", "0.00",
        ]  # fmt: skip
        assert [day_of(cal, d)["moved_by_payments"] for d in (23, 24, 25)] == [
            "-87.00", "-50.00", "137.00",
        ]  # fmt: skip
        today = day_of(cal, 25)
        assert today["spent"] == "144.30"
        assert [
            (x["category_label"], x["planned_for"], x["planned"], x["amount"])
            for x in today["paid_here"]
        ] == [
            ("Easel", "2026-12-23", "87.00", "87.00"),
            ("Fuel", "2026-12-24", "50.00", "50.00"),
        ]
        [easel] = line_of(cal, "Easel")["purchases"]
        assert (easel["date"], easel["planned"], easel["paid"]) == (
            "2026-12-23", "87.00", "87.00",
        )  # fmt: skip
        assert [p["date"] for p in easel["paid_on"]] == ["2026-12-25"]
        # €90 was paid for it: the 3.00 above the plan is on the budget, once
        assert line_of(cal, "Easel")["spent"] == "90.00"
        # the 23rd is not "6.91 left": the easel's money went to the 25th. The
        # 24th is over because of the museum, which had no budget.
        assert [day_of(cal, d)["state"] for d in (23, 24, 25)] == [
            "within", "over", "within",
        ]  # fmt: skip
        assert day_of(cal, 23)["everyday_left"] is None
        # the plan of the whole month did not move
        assert sum(D(d["moved_by_payments"]) for d in cal["days"]) == 0
        assert sum(D(d["planned_scheduled"]) for d in cal["days"]) == D("137.00")
        adds_up(cal)


async def test_the_day_it_is_paid_changes_no_sum(mcp, seed):
    """Paid on the planned dates or two days later: the same month."""
    found = []
    for easel, fuel in ((23, 24), (25, 25)):
        async with scenes.newcomer(
            mcp, seed, (2026, 12, 22), income="2900.00", savings="480.00"
        ) as me:
            await me.budget(
                scenes.DECEMBER_LINES, spending_patterns=scenes.CHRISTMAS_DAYS
            )
            me.on(2026, 12, 25)
            await me.spend(date(2026, 12, easel), "90.00", "Easel")
            await me.spend(date(2026, 12, fuel), "50.00", "Fuel")
            cal = await month_of(me)
            adds_up(cal)
            found.append(
                (
                    cal["summary"]["left_to_spend"],
                    cal["summary"]["total_spent"],
                    cal["summary"]["total_planned"],
                    {
                        c["category_label"]: (c["limit"], c["spent"], c["available"])
                        for c in cal["categories"]
                    },
                    [day_of(cal, d)["planned_scheduled"] for d in (23, 24, 25)],
                )
            )
    assert found[0] == found[1]
    assert found[0][4] == ["87.00", "50.00", "0.00"]


async def test_early_late_and_in_part(mcp, seed):
    async with scenes.newcomer(
        mcp,
        seed,
        (2026, 12, 1),
        income="3000.00",
        savings="200.00",
        payments="described",
    ) as me:
        await me.bill("Rent", "900.00", "rent", 15)
        await me.bill("Electricity", "80.00", "utilities", 5)
        await me.budget(
            [("Bike", "120.00", []), ("Groceries", "300.00", ["groceries"])],
            spending_patterns=[
                {
                    "line": "Bike",
                    "kind": "planned",
                    "frequency": "dates",
                    "days_of_month": [20],
                }
            ],
        )
        adds_up(await month_of(me))

        me.on(2026, 12, 10)
        await me.pay("Electricity", date(2026, 12, 9), "80.00")  # four days late
        await me.pay("Rent", date(2026, 12, 10), "900.00")  # five days early
        await me.spend(date(2026, 12, 10), "50.00", "Bike")  # a deposit
        cal = await month_of(me)
        adds_up(cal)
        late, paid, today = day_of(cal, 5), day_of(cal, 9), day_of(cal, 10)
        assert (late["planned_scheduled"], late["moved_by_payments"]) == (
            "80.00", "-80.00",
        )  # fmt: skip
        assert (paid["planned_scheduled"], paid["moved_by_payments"]) == (
            "0.00", "80.00",
        )  # fmt: skip
        assert (today["planned_scheduled"], today["moved_by_payments"]) == (
            "0.00", "950.00",
        )  # fmt: skip
        # ahead: only what is still to come. The rent is paid, the bike in part.
        assert day_of(cal, 15)["still_to_come"] == "0.00"
        assert day_of(cal, 20)["still_to_come"] == "70.00"
        [bike] = line_of(cal, "Bike")["purchases"]
        assert (bike["date"], bike["planned"], bike["paid"]) == (
            "2026-12-20", "120.00", "50.00",
        )  # fmt: skip
        assert [
            (x["category_label"], x["planned_for"], x["amount"])
            for x in today["paid_here"]
        ] == [("Bike", "2026-12-20", "50.00")]
        due = {
            b["name"]: (b["date"], b["state"], b["paid_dates"]) for b in cal["bills"]
        }
        assert due == {
            "Electricity": ("2026-12-05", "paid", ["2026-12-09"]),
            "Rent": ("2026-12-15", "paid", ["2026-12-10"]),
        }

        # once those dates are over they show what had been planned for them
        me.on(2026, 12, 21)
        cal = await month_of(me)
        adds_up(cal)
        assert day_of(cal, 15)["planned_scheduled"] == "900.00"
        assert day_of(cal, 20)["planned_scheduled"] == "120.00"
        assert day_of(cal, 20)["still_to_come"] is None


async def test_a_correction_moves_the_payment_and_not_the_plan(mcp, seed):
    async with scenes.christmas(mcp, seed) as me:
        cal = await month_of(me)
        listed = await me.ask(
            "list_transactions", start_date="2026-12-25", end_date="2026-12-25"
        )
        easel = next(t for t in listed["transactions"] if t["amount"] == "90.00")
        await me.ask("update_transaction", ref=easel["ref"], date="2026-12-23")
        moved = await month_of(me)
        adds_up(moved)
        assert day_of(moved, 23)["planned_scheduled"] == "87.00"
        assert day_of(moved, 23)["moved_by_payments"] == "0.00"
        assert [x["category_label"] for x in day_of(moved, 25)["paid_here"]] == ["Fuel"]
        assert moved["summary"]["left_to_spend"] == cal["summary"]["left_to_spend"]

        await me.ask("delete_transaction", ref=easel["ref"])
        gone = await month_of(me)
        adds_up(gone)
        [unpaid] = line_of(gone, "Easel")["purchases"]
        assert (unpaid["date"], unpaid["planned"], unpaid["paid"]) == (
            "2026-12-23", "87.00", "0.00",
        )  # fmt: skip
        assert D(gone["summary"]["left_to_spend"]) == (
            D(cal["summary"]["left_to_spend"]) + D(easel["amount"])
        )


async def test_seven_receipts_after_two_date_corrections_and_a_transfer(mcp, seed):
    """The month total alone would hide either a wrong day or a wrong category."""
    async with scenes.newcomer(
        mcp, seed, (2026, 12, 22), income="2900.00", savings="480.00"
    ) as me:
        await me.budget(scenes.DECEMBER_LINES, spending_patterns=scenes.CHRISTMAS_DAYS)
        me.on(2026, 12, 25)
        for day, amount, label in [
            (22, "8.25", "Flowers"),
            (23, "12.35", "Groceries"),
            (24, "5.20", "Restaurants"),
            (23, "90.00", "Easel"),
            (24, "50.00", "Fuel"),
            (25, "27.00", "category:entertainment"),
            (25, "17.50", "Groceries"),
            (25, "6.45", "Flowers"),
            (25, "2.85", "Coffee"),
            (25, "11.70", "Groceries"),
        ]:
            await me.spend(date(2026, 12, day), amount, label)
        before = await month_of(me)
        assert before["summary"]["total_spent"] == "231.30"
        assert line_of(before, "Groceries")["spent"] == "41.55"
        assert day_of(before, 25)["spent"] == "65.50"

        receipts = await me.ask(
            "list_transactions", start_date="2026-12-22", end_date="2026-12-25"
        )
        refs = {t["amount"]: t["ref"] for t in receipts["transactions"]}
        for amount in ("90.00", "50.00"):
            await me.ask("update_transaction", ref=refs[amount], date="2026-12-25")
        await me.ask("update_transaction", ref=refs["17.50"], budget_line="Restaurants")

        today = await me.ask(
            "list_transactions", start_date="2026-12-25", end_date="2026-12-25"
        )
        assert (today["matching_count"], today["matching_total"]) == (7, "205.50")
        assert {t["category_label"]: t["amount"] for t in today["transactions"]} == {
            "Easel": "90.00",
            "Fuel": "50.00",
            "Entertainment": "27.00",
            "Restaurants": "17.50",
            "Flowers": "6.45",
            "Coffee": "2.85",
            "Groceries": "11.70",
        }

        cal = await month_of(me)
        spent = {22: "8.25", 23: "12.35", 24: "5.20", 25: "205.50"}
        planned = {23: "87.00", 24: "50.00"}
        for n in range(1, 32):
            day = day_of(cal, n)
            assert day["date"] == date(2026, 12, n).isoformat()
            assert day["spent"] == (spent.get(n, "0.00") if n <= 25 else None)
            assert day["planned_scheduled"] == planned.get(n, "0.00")
        assert {r["category_label"]: r["spent"] for r in cal["categories"]} == {
            "Art fair": "0.00",
            "Easel": "90.00",
            "Fuel": "50.00",
            "Entertainment": "27.00",
            "Restaurants": "22.70",
            "Flowers": "14.70",
            "Coffee": "2.85",
            "Clothing": "0.00",
            "Groceries": "24.05",
            "Savings": "0.00",
        }
        assert line_of(cal, "Easel")["adjustment"] == "3.00"
        for month in (before, cal):
            s = month["summary"]
            assert s["total_spent"] == "231.30"
            assert s["savings_set_aside"] == "480.00"
            assert s["left_to_spend"] == "180.60"
            assert sum(D(r["available"] or "0") for r in month["categories"]) == D(
                "180.60"
            )
            adds_up(month)

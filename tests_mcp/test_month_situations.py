"""The month in every situation specified for the calendar (task 7 of the
brief of 2026-12-25): several budgets over, nothing left and less than nothing,
a payment that grew, an income that falls and comes back, February with 28 and
29 days, the next month, a budget changed after it was saved, other currencies
and time zones.

The figures stand in each test and can be checked by hand. ``agreed`` then
compares every answer about the month with every other one to the cent
(``test_money_consistency.look``): the budget, the calendar, the forecast, the
summary, the suggestions, the periods, the dates and the mobile app's own sums.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from tests_mcp.calendar_scenes import (
    WORKDAYS,
    december,
    flat_tire,
    newcomer,
    short_month,
)
from tests_mcp.test_income_no_longer_covers import rent_becomes
from tests_mcp.test_money_consistency import look
from tests_mcp.test_purchases_month_to_month import open_months

D = Decimal


async def agreed(me, connection, year=None, month=None) -> dict:
    """The month everywhere, and what the calendar says about it."""
    seen = await look(
        me.harness,
        me.token,
        connection,
        me.user,
        year=year or me.today.year,
        month=month or me.today.month,
        today=me.today,
    )
    return seen.cal


def amounts(month: dict, field: str = "available") -> dict:
    return {
        c["category_label"]: c[field]
        for c in month["categories"]
        if c["group"] == "everyday"
    }


def reasons(month: dict) -> dict:
    return {
        x["code"]: (x["amount"], {y["category_label"]: y["amount"] for y in x["lines"]})
        for x in month["summary"]["used_elsewhere_because"]
    }


async def test_two_budgets_over_are_named_with_their_own_amounts(mcp, seed, connection):
    """400.00 in four budgets, 147.00 spent, two of them over by 12.00 and
    15.00: 253.00 is left, on the two that still have money."""
    async with newcomer(mcp, seed, (2026, 12, 1), income="1000.00") as me:
        await me.budget(
            [
                ("Groceries", "200.00", ["groceries"]),
                ("Snacks", "120.00", []),
                ("Books", "50.00", []),
                ("Games", "30.00", []),
            ]
        )
        me.on(2026, 12, 10)
        for amount, what in (("62.00", "Books"), ("45.00", "Games")):
            await me.spend(date(2026, 12, 4), amount, what)
        await me.spend(date(2026, 12, 5), "40.00", "Groceries")
        month = await agreed(me, connection)
        summary, left = month["summary"], amounts(month)
        assert summary["left_to_spend"] == "253.00"
        assert (left["Books"], left["Games"]) == ("0.00", "0.00")
        assert D(left["Groceries"]) + D(left["Snacks"]) == D("253.00")
        assert reasons(month) == {
            "over_budget": ("27.00", {"Games": "15.00", "Books": "12.00"})
        }
        assert summary["used_elsewhere_say"] == (
            "Games (€15.00) and Books (€12.00) went over, so your other budgets "
            "have €27.00 less to spend."
        )


async def test_nothing_left_and_less_than_nothing(mcp, seed, connection):
    """Everything spent to the cent is 0.00 and not an unknown; 20.00 more is a
    month that is 20.00 short. The savings are money to spend in neither."""
    async with newcomer(
        mcp, seed, (2026, 12, 1), income="900.00", savings="100.00"
    ) as me:
        await me.budget(
            [("Groceries", "100.00", ["groceries"]), ("Snacks", "50.00", [])]
        )
        me.on(2026, 12, 10)
        await me.spend(date(2026, 12, 3), "100.00", "Groceries")
        await me.spend(date(2026, 12, 4), "50.00", "Snacks")
        month = await agreed(me, connection)
        summary = month["summary"]
        assert summary["left_to_spend"] == "0.00"
        assert (summary["average_from_today"], summary["average_per_day"]) == (
            "0.00",
            "0.00",
        )
        assert summary["used_elsewhere_say"] is None
        assert {h["kind"] for h in month["highlights"]} == {"used_up"}
        assert summary["savings_set_aside"] == "100.00"

        await me.spend(me.today, "20.00", "category:clothing")
        month = await agreed(me, connection)
        summary = month["summary"]
        assert summary["left_to_spend"] == "-20.00"
        assert set(amounts(month).values()) == {"0.00"}
        assert reasons(month) == {"no_budget": ("20.00", {"Clothing": "20.00"})}
        assert summary["used_elsewhere_say"] == (
            "Clothing (€20.00) was in no budget, so nothing is left to spend and "
            "the month is €20.00 short."
        )
        assert summary["savings_set_aside"] == "100.00"
        # "how much a day?" has no answer below zero, and MITA says so
        assert summary["average_from_today"] is None
        now = await me.ask("get_spending_now", include_average=True)
        assert (now["average"], now["average_from_today"]) == (None, None)
        assert (
            "There is no average a day to give: less than nothing is left to spend "
            "this month."
        ) in now["notes"]


async def test_a_payment_that_grew_is_named(mcp, seed, connection):
    """The rent goes from 800.00 to 850.00 after the month was saved: the
    budgets have 50.00 less, and the reason is the rent."""
    async with newcomer(
        mcp,
        seed,
        (2026, 12, 1),
        income="2000.00",
        savings="100.00",
        payments="described",
    ) as me:
        await me.bill("Rent", "800.00", "rent", 28)
        await me.budget(
            [("Groceries", "300.00", ["groceries"]), ("Snacks", "200.00", [])]
        )
        await rent_becomes(me.harness, me.token, "850.00")
        month = await agreed(me, connection)
        summary = month["summary"]
        assert summary["left_to_spend"] == "450.00"
        assert amounts(month) == {"Groceries": "270.00", "Snacks": "180.00"}
        assert reasons(month) == {"bills": ("50.00", {"Rent": "50.00"})}
        assert summary["used_elsewhere_say"] == (
            "Rent needs €50.00 more than planned, so your budgets have €50.00 "
            "less to spend."
        )
        assert (summary["commitments_reserved"], summary["savings_set_aside"]) == (
            "850.00",
            "100.00",
        )


async def test_a_paid_rent_is_no_reason_for_alarm(mcp, seed, connection):
    """The forecast takes everything spent so far for the pace of every day
    ahead, a rent paid on the 1st too: with 940.00 left it said "danger" and
    16,120.00 by the end of the month. Its figures are the app's own and stay;
    MITA says what the alarm is made of, and how long the money really lasts."""
    async with newcomer(
        mcp,
        seed,
        (2026, 12, 1),
        income="3000.00",
        currency="USD",
        tz="America/New_York",
        country="US",
        payments="described",
    ) as me:
        await me.bill("Rent", "1500.00", "rent", 1)
        await me.budget([("Groceries", "600.00", ["groceries"]), ("Fun", "400.00", [])])

        async def forecast():
            await agreed(me, connection)
            return (await me.ask("get_budget_forecast")), (
                "status, current_daily_pace and the projection count the $1,500.00 "
                "of bills paid so far as if they were paid again on every day ahead: "
                "do not quote them. "
            )

        found, bills = await forecast()
        assert (found["status"], found["notes"]) == ("on_track", []), found

        await me.pay("Rent", date(2026, 12, 1), "1500.00")
        found, bills = await forecast()
        assert found["status"] == "danger" and found["left_to_spend"] == "1000.00"
        assert found["notes"] == [
            bills + "Nothing but bills is recorded so far, and $1,000.00 is left to "
            "spend to the end of the month: tell the user that."
        ]

        me.on(2026, 12, 3)
        await me.spend(date(2026, 12, 2), "60.00", "Groceries")
        found, bills = await forecast()
        assert found["projected_month_end_spend"] == "16120.00"
        assert (found["status"], found["left_to_spend"]) == ("danger", "940.00")
        assert found["notes"] == [
            bills + "Everyday spending is $20.00 a day so far, and at that pace the "
            "$940.00 left to spend lasts to the end of the month: tell the user that."
        ]

        # 560.00 in ten days is 56.00 a day: 440.00 are seven days more
        me.on(2026, 12, 10)
        await me.spend(date(2026, 12, 8), "300.00", "Groceries")
        await me.spend(date(2026, 12, 9), "200.00", "Fun")
        found, bills = await forecast()
        assert found["notes"] == [
            bills + "Everyday spending is $56.00 a day so far, and at that pace the "
            "$440.00 left to spend lasts through Dec 17: tell the user that."
        ]

        await me.spend(me.today, "440.00", "Fun")
        found, bills = await forecast()
        assert found["notes"] == [
            bills + "What counts is that nothing is left to spend this month."
        ]

    # nobody without a bill hears of bills, however fast they spend
    async with newcomer(mcp, seed, (2026, 12, 1), income="500.00") as me:
        await me.budget([("Groceries", "300.00", ["groceries"])])
        me.on(2026, 12, 3)
        await me.spend(date(2026, 12, 2), "150.00", "Groceries")
        found = await me.ask("get_budget_forecast")
        assert (found["status"], found["notes"]) == ("danger", [])


async def test_a_plan_begun_mid_month_has_a_pace_of_its_own(mcp, seed):
    """Begun on December 22 with nothing recorded before: 215.40 in three days
    are 71.80 a day, not 8.98 from the 1st."""
    async with december(mcp, seed) as me:
        found = await me.ask("get_budget_forecast")
        assert found["current_daily_pace"] == "8.98"
        assert found["notes"] == [
            "This plan began on Dec 22 and MITA knows no spending before it, while "
            "current_daily_pace and the projection count the days from the 1st, so "
            "they read low. Since Dec 22 the spending is €71.80 a day: use that when "
            "the user asks how fast they spend."
        ]


async def test_payments_and_spending_the_month_cannot_carry(mcp, seed, connection):
    """1,395.00 planned: 765.00 of payments, 100.00 of savings, 530.00 to spend.
    801.30 is spent, 420.00 of it in no budget: 271.30 is missing, and neither a
    payment nor the savings are used for it."""
    async with short_month(mcp, seed) as me:
        month = await agreed(me, connection)
        summary = month["summary"]
        assert summary["total_planned"] == "1395.00"
        assert summary["left_to_spend"] == "-271.30"
        assert summary["commitments_reserved"] == "765.00"
        assert summary["savings_set_aside"] == "100.00"
        assert set(amounts(month).values()) == {"0.00"}
        assert reasons(month) == {
            "over_budget": ("22.00", {"Going out": "22.00"}),
            "no_budget": ("420.00", {"Shopping": "420.00"}),
        }
        assert "€271.30 short" in summary["used_elsewhere_say"]


async def test_an_income_that_falls_and_comes_back(mcp, seed, connection):
    """1,200.00 planned. With 1,000.00 a month 200.00 of it is not covered: the
    budgets have that much less and keep their limits. With 2,600.00 nothing is
    missing, and what is in no budget is named, never spread over them."""
    async with newcomer(
        mcp, seed, (2026, 12, 1), income="2000.00", savings="200.00"
    ) as me:
        await me.budget(
            [("Groceries", "400.00", ["groceries"]), ("Snacks", "600.00", [])]
        )
        summary = (await agreed(me, connection))["summary"]
        assert (summary["left_to_spend"], summary["income_not_in_plan"]) == (
            "1000.00",
            "800.00",
        )

        await me.ask("update_financial_profile", monthly_net_income="1000.00")
        month = await agreed(me, connection)
        summary = month["summary"]
        assert summary["left_to_spend"] == "800.00"
        assert amounts(month) == {"Groceries": "320.00", "Snacks": "480.00"}
        assert amounts(month, "limit") == {"Groceries": "400.00", "Snacks": "600.00"}
        assert reasons(month) == {"income": ("200.00", {})}
        assert summary["used_elsewhere_say"] == (
            "Your income doesn't cover €200.00 of this plan, so your budgets have "
            "€200.00 less to spend."
        )
        assert summary["income_not_in_plan"] is None

        await me.ask("update_financial_profile", monthly_net_income="2600.00")
        month = await agreed(me, connection)
        summary = month["summary"]
        assert summary["left_to_spend"] == "1000.00"
        assert amounts(month) == {"Groceries": "400.00", "Snacks": "600.00"}
        assert summary["used_elsewhere_say"] is None
        assert summary["income_not_in_plan"] == "1400.00"
        assert summary["income_say"] == (
            "This plan uses €1,200.00 of the €2,600.00 a month you told MITA: "
            "€1,000.00 for everyday spending and €200.00 for savings. The other "
            "€1,400.00 is in no budget: MITA never splits it by itself and can't "
            "see whether it is still in your account."
        )


@pytest.mark.parametrize(
    "year, workdays, coffee, last",
    [(2027, 20, "100.00", 28), (2028, 21, "105.00", 29)],
)
async def test_february_has_its_own_days(
    mcp, seed, connection, year, workdays, coffee, last
):
    """A $5 coffee on every working day, 280.00 for groceries, paid on the last
    day of the month (31): in a short February and in a leap year's."""
    async with newcomer(
        mcp,
        seed,
        (year, 2, 1),
        income="1000.00",
        currency="USD",
        tz="America/New_York",
        country="US",
        pay_frequency="monthly",
        pay_days=[31],
    ) as me:
        await me.budget(
            [("Groceries", "280.00", ["groceries"])],
            spending_patterns=[
                {
                    "line": "coffee",
                    "kind": "planned",
                    "frequency": "weekdays",
                    "weekdays": WORKDAYS,
                    "typical_amount": "5.00",
                }
            ],
        )
        month = await agreed(me, connection)
        lines = {c["category_label"]: c for c in month["categories"]}
        assert len(lines["Coffee"]["purchases"]) == workdays
        assert lines["Coffee"]["limit"] == coffee
        assert month["summary"]["days_left"] == last
        assert month["paydays"] == [f"{year}-02-{last}"]

        me.on(year, 2, 20)
        summary = (await agreed(me, connection))["summary"]
        left, days = D(summary["left_to_spend"]), last - 20 + 1
        assert summary["days_left"] == days
        assert abs(D(summary["average_from_today"]) * days - left) <= D("0.005") * days

        me.on(year, 2, last)
        summary = (await agreed(me, connection))["summary"]
        assert (summary["days_left"], summary["average_from_today"]) == (1, None)


async def test_the_next_month_starts_with_its_own_amounts(mcp, seed, connection):
    """The app opens January from December's budgets. December's tire is not
    January's: every budget has its limit, and nothing is explained away."""
    async with flat_tire(mcp, seed) as me:
        december = await agreed(me, connection)
        assert reasons(december)["no_budget"] == ("60.00", {"Transport": "60.00"})
        await open_months(connection, me.user, (2027, 1))
        me.on(2027, 1, 1)
        january = await agreed(me, connection)
        summary = january["summary"]
        assert summary["used_elsewhere"] == "0.00"
        assert summary["used_elsewhere_because"] == []
        assert summary["days_left"] == 31
        assert "began" not in (summary["income_say"] or "")
        for c in january["categories"]:
            if c["group"] == "everyday":
                assert c["available"] == c["limit"] == c["planned"], c
        # what is over is a fact: no amount to spend, no advice, no average
        december = await agreed(me, connection, 2026, 12)
        assert set(amounts(december).values()) == {None}
        assert december["highlights"] == [] and december["ahead"] is None
        assert december["summary"]["average_from_today"] is None


async def test_a_budget_changed_after_it_was_saved(mcp, seed, connection):
    """A synthetic December: 30.00 more for restaurants is 30.00 more to spend;
    an easel budget that covers the easel leaves nothing to explain."""
    async with december(mcp, seed) as me:
        await me.budget([("Restaurants", "90.00", ["dining out"])])
        month = await agreed(me, connection)
        assert month["summary"]["left_to_spend"] == "226.50"
        assert amounts(month, "limit")["Restaurants"] == "90.00"
        assert reasons(month) == {"over_budget": ("3.00", {"Easel": "3.00"})}

        await me.budget([("Easel", "90.00", [])])
        month = await agreed(me, connection)
        assert month["summary"]["left_to_spend"] == "229.50"
        assert month["summary"]["used_elsewhere_say"] is None
        assert amounts(month)["Groceries"] == "18.70"
        assert {c["adjustment"] for c in month["categories"] if c["adjustment"]} == {
            "0.00"
        }


@pytest.mark.parametrize(
    "currency, tz, country, today, said",
    [
        ("USD", "Pacific/Honolulu", "US", date(2026, 12, 31), "$1,150.00"),
        ("GBP", "Europe/London", "GB", date(2027, 1, 1), "£1,150.00"),
        ("CHF", "Europe/Zurich", "CH", date(2027, 1, 1), "1,150.00 CHF"),
        ("EUR", "Asia/Tokyo", "JP", date(2027, 1, 1), "€1,150.00"),
    ],
)
async def test_the_day_and_the_money_are_the_persons(
    mcp, seed, connection, currency, tz, country, today, said
):
    """One moment, 05:00 UTC on January 1: in Hawaii it is still the last
    day of December, with what is left today and no average; elsewhere January
    has begun, a month nobody planned yet."""
    async with newcomer(
        mcp,
        seed,
        (2026, 12, 1),
        income="2000.00",
        currency=currency,
        tz=tz,
        country=country,
    ) as me:
        await me.budget([("Travel fund", "1200.00", [])])
        me.on(2026, 12, 5)
        await me.spend(me.today, "50.00", "Travel fund")
        me.harness.now = datetime(2027, 1, 1, 5, 0, tzinfo=timezone.utc)
        me.today = today
        month = await agreed(me, connection)
        assert month["today"] == today.isoformat()
        assert month["currency"] == currency
        if today.year == 2026:
            assert month["summary"]["left_to_spend"] == "1150.00"
            assert month["summary"]["days_left"] == 1
            assert month["summary"]["average_from_today"] is None
            assert said in " ".join(month["today_summary"])
        else:
            assert month["plan_status"] == "not_generated"
            assert month["summary"]["left_to_spend"] is None
            ended = await agreed(me, connection, 2026, 12)
            assert ended["month_position"] == "past"
            assert ended["summary"]["total_spent"] == "50.00"

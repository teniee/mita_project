"""What a person can still spend is one amount, and the reason for it is true.

The calendar review of 2.13.2 in the real ChatGPT (2026-12-25) found a
month whose figures did not agree: EUR 196.50 left for the eight days to
December 31, an "average" of 24.94 a day instead of 24.56, two amounts for every
budget (Groceries 18.70 and 18.42), and "bills not paid yet and savings come
first" in a month without a single bill.

The causes, each pinned here:

* the average added up what each budget still had of its own amount (199.50),
  and forgot that the easel had cost 3.00 more than its budget; the limit that
  should have caught it divided by the days AFTER today, so it never bit;
* a budget's own rest and its part of what the month still has were two figures,
  and every surface chose one;
* whatever lowered that part was called bills and savings.

``self.own``, ``self.available`` and the reasons are checked against a book the
test keeps for itself: limits and spending typed in, nothing read from MITA.
"""

from __future__ import annotations

import json
from calendar import monthrange
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict

import pytest

from tests_mcp.calendar_scenes import (
    DECEMBER_LINES,
    DECEMBER_SPENT,
    LINKED_LINES,
    december,
    newcomer,
)

D = Decimal
CENT = D("0.01")
BILLS_FIRST = "Bills not paid yet and savings come first"


def cents(value) -> Decimal:
    return D(value).quantize(CENT, ROUND_HALF_UP)


async def month_of(me, **args) -> dict:
    return await me.ask("get_calendar_month", include_averages=True, **args)


def lines_of(month: dict) -> Dict[str, dict]:
    return {c["category_label"]: c for c in month["categories"]}


async def everything_said(me) -> str:
    """Every sentence and note MITA gives about the month, as the model and the
    person read them."""
    shown = await me.call("show_financial_calendar")
    answers = [
        await me.ask(tool)
        for tool in (
            "get_calendar_month",
            "get_spending_now",
            "get_budget_status",
            "get_budget_forecast",
        )
    ]
    return json.dumps(answers, ensure_ascii=False) + shown.content[0].text


# --- the art fair example, each defect by itself -------------------------------------


def spans(now: dict) -> dict:
    """The two averages of "how much a day", each with the days it is for."""
    return {
        name: (x["amount"], x["days"], x["from_date"], x["to_date"])
        for name in ("average_from_today", "average")
        for x in [now[name]]
    }


async def test_the_average_is_what_is_left_over_the_days_left(mcp, seed):
    """196.50 for eight days, today included, is 24.56 a day: 2.13.2 said 24.94
    in the calendar (199.50 / 8, the easel's 3.00 forgotten). The forecast for
    the seven days after today, if nothing more is spent today, is another
    figure with a name of its own, and keeps it."""
    async with december(mcp, seed) as me:
        summary = (await month_of(me))["summary"]
        assert summary["left_to_spend"] == "196.50"
        assert summary["flexible_per_day"] == "24.56"
        assert summary["average_from_today"] == "24.56"
        assert summary["average_per_day"] == "28.07"
        forecast = await me.ask("get_budget_forecast")
        assert (forecast["average_from_today"], forecast["days_left"]) == ("24.56", 8)
        assert (forecast["safe_daily_limit"], forecast["days_remaining"]) == (
            "28.07",
            7,
        )
        now = await me.ask("get_spending_now", include_average=True)
        assert spans(now) == {
            "average_from_today": ("24.56", 8, "2026-12-24", "2026-12-31"),
            "average": ("28.07", 7, "2026-12-25", "2026-12-31"),
        }


async def test_the_linked_budget_on_christmas_day(mcp, seed):
    """December 25: 246.70 spent of 411.90, seven days left, today included.
    The average is 23.60 (2.13.2: 24.03, the easel's 3.00 forgotten), and the
    forecast for the six days after today stays 27.53."""
    spent = [*DECEMBER_SPENT, (24, "27.00", "category:entertainment")]
    async with december(mcp, seed, spent, LINKED_LINES) as me:
        me.on(2026, 12, 25)
        await me.spend(me.today, "4.30", "Groceries")
        summary = (await month_of(me))["summary"]
        assert (summary["everyday_planned"], summary["everyday_spent"]) == (
            "411.90",
            "246.70",
        )
        assert (summary["left_to_spend"], summary["days_left"]) == ("165.20", 7)
        assert summary["average_from_today"] == "23.60"
        assert summary["flexible_per_day"] == "23.60"
        assert summary["average_per_day"] == "27.53"
        now = await me.ask("get_spending_now", include_average=True)
        assert spans(now) == {
            "average_from_today": ("23.60", 7, "2026-12-25", "2026-12-31"),
            "average": ("27.53", 6, "2026-12-26", "2026-12-31"),
        }


async def test_three_budgets_of_ten_over_three_days_are_ten_a_day(mcp, seed):
    """10.00 / 3 is 3.33 three times over: the average is made of the money,
    once, and not of averages that were rounded before (2.13.2: 9.99)."""
    async with newcomer(mcp, seed, (2026, 12, 29), income="1000.00") as me:
        await me.budget([(n, "10.00", []) for n in ("Books", "Snacks", "Games")])
        month = await month_of(me)
        assert month["summary"]["days_left"] == 3
        flexible = [c for c in month["categories"] if c["left_per_day"]]
        assert [c["left_per_day"] for c in flexible] == ["3.33"] * 3
        assert month["summary"]["flexible_left"] == "30.00"
        assert month["summary"]["flexible_per_day"] == "10.00"
        assert month["summary"]["average_from_today"] == "10.00"


async def test_every_surface_names_the_same_amount_for_a_budget(mcp, seed):
    """Groceries were 18.70 in one place and 18.42 in another: what can still be
    spent is 18.42, in the calendar, the budget, the period and today's answer."""
    async with december(mcp, seed) as me:
        month = await month_of(me)
        status = await me.ask("get_budget_status")
        now = await me.ask("get_spending_now")
        expected = {
            "Easel": "0.00",
            "Fuel": "0.00",
            "Art fair": "98.50",
            "Restaurants": "35.46",
            "Groceries": "18.42",
            "Flowers": "9.95",
            "Clothing": "24.62",
            "Coffee": "9.55",
        }
        assert sum(map(D, expected.values())) == D("196.50")
        everyday = [c for c in month["categories"] if c["group"] == "everyday"]
        assert {c["category_label"]: c.get("available") for c in everyday} == expected
        budgets = {
            c["category_label"]: c.get("available") for c in status["categories"]
        }
        assert {name: budgets[name] for name in expected} == expected
        periods = {w["line_label"]: w["remaining"] for w in month["windows"]["items"]}
        assert periods == {name: expected[name] for name in periods}
        today = {i["line_label"]: i["amount"] for i in now["items"]}
        assert today == {name: expected[name] for name in today}
        assert now["available_now"] == "196.50" == month["summary"]["flexible_left"]


async def test_the_details_of_a_budget_add_up_to_what_is_available(mcp, seed):
    async with december(mcp, seed) as me:
        lines = lines_of(await month_of(me))
        limits = {name: amount for name, amount, _ in DECEMBER_LINES}
        for name, limit in limits.items():
            line = lines[name]
            assert line["limit"] == limit, name
            rest = D(line["limit"]) - D(line["spent"]) + D(line["adjustment"])
            assert rest == D(line["available"]), name
        # what the easel cost beyond its budget is what the others give, once
        assert lines["Easel"]["adjustment"] == "3.00"
        given = [D(x["adjustment"]) for n, x in lines.items() if n in limits]
        assert sum(given) == 0


async def test_the_reason_is_the_easel_and_no_bill_is_invented(mcp, seed):
    """There is no regular payment in this month: nothing can be held for one."""
    async with december(mcp, seed) as me:
        month = await month_of(me)
        said = await everything_said(me)
        assert BILLS_FIRST not in said
        assert "bills_and_savings_first" not in said
        [reason] = month["summary"]["used_elsewhere_because"]
        assert (reason["code"], reason["amount"]) == ("over_budget", "3.00")
        assert [(x["category_label"], x["amount"]) for x in reason["lines"]] == [
            ("Easel", "3.00")
        ]
        sentence = (
            "Easel went €3.00 over, so your other budgets have €3.00 less to spend."
        )
        assert month["today_summary"].count(sentence) == 1
        # once: not under every budget
        assert (
            json.dumps(month["today_summary"], ensure_ascii=False).count("€3.00") == 2
        )


async def test_a_plan_begun_on_the_22nd_has_the_pace_of_its_own_days(mcp, seed):
    """Three of the plan's ten days are gone, not twenty-four of thirty-one:
    2.13.2 called groceries "on pace" with 63% used, and said the rest would
    last 14 more days."""
    async with december(mcp, seed) as me:
        lines = lines_of(await month_of(me))
        pace = {
            n: (x["pace_status"], x["days_until_exhausted"]) for n, x in lines.items()
        }
        assert pace["Groceries"] == ("faster_than_pace", 2)
        assert pace["Flowers"] == ("faster_than_pace", 2)
        assert pace["Coffee"] == ("on_pace", 7)
        assert pace["Art fair"] == ("not_started", None)
        assert pace["Easel"][0] == "over_limit"


async def test_a_first_purchase_is_no_pace(mcp, seed):
    """40.00 of 100.00 on the plan's first day: "faster than its pace, gone in
    two days" would be a guess. From the third day on it is a pace; what is over
    its limit is said at once."""
    one = [(22, "40.00", "Art fair"), (22, "90.00", "Easel")]
    async with december(mcp, seed, one) as me:
        for day, budget in (
            (22, (None, None)),
            (23, (None, None)),
            (24, ("faster_than_pace", 4)),
        ):
            me.on(2026, 12, day)
            lines = lines_of(await month_of(me))
            art_fair = lines["Art fair"]
            assert (art_fair["pace_status"], art_fair["days_until_exhausted"]) == budget
            assert lines["Easel"]["pace_status"] == "over_limit"
            assert lines["Easel"]["days_until_exhausted"] == 0
            assert lines["Coffee"]["pace_status"] == "not_started"
            forecast = await me.ask("get_budget_forecast")
            risk = {x["category_label"] for x in forecast["categories_at_risk"]}
            assert risk == {"Easel"} | ({"Art fair"} if budget[0] else set()), day


async def test_a_used_up_budget_is_not_split_into_one_weekly_period(mcp, seed):
    """ "MITA suggests splitting Fuel into 1 weekly periods" with nothing left."""
    async with december(mcp, seed) as me:
        said = await everything_said(me)
        assert "1 weekly periods" not in said
        assert "splitting Fuel" not in said


async def test_the_income_that_is_in_no_budget_is_said(mcp, seed):
    """2,900.00 a month, 891.90 in the plan: the rest is named, never spread
    over the budgets and never called money to spend."""
    async with december(mcp, seed) as me:
        summary = (await month_of(me))["summary"]
        assert summary["stated_monthly_income"] == "2900.00"
        assert summary["total_planned"] == "891.90"
        assert summary["income_not_in_plan"] == "2008.10"
        assert D(summary["left_to_spend"]) == D("196.50")


@pytest.mark.parametrize("day", [24, 25, 28, 30])
async def test_the_average_follows_the_days(mcp, seed, day):
    """Nothing more is spent: the same 196.50 for fewer days, rounded once."""
    async with december(mcp, seed) as me:
        me.on(2026, 12, day)
        summary = (await month_of(me))["summary"]
        days = monthrange(2026, 12)[1] - day + 1
        assert summary["days_left"] == days
        assert D(summary["flexible_per_day"]) == cents(D("196.50") / days)
        assert D(summary["average_from_today"]) == cents(D("196.50") / days)
        assert D(summary["average_per_day"]) == cents(D("196.50") / (days - 1))


async def test_on_the_last_day_there_is_no_average_only_what_is_left(mcp, seed):
    """No day comes after it (rule ME-2): 196.50 is left today."""
    async with december(mcp, seed) as me:
        me.on(2026, 12, 31)
        summary = (await month_of(me))["summary"]
        assert (summary["left_to_spend"], summary["days_left"]) == ("196.50", 1)
        assert summary["average_per_day"] is None
        assert summary["average_from_today"] is None
        assert summary["flexible_left"] == "196.50"
        now = await me.ask("get_spending_now", include_average=True)
        assert now["average"] is None
        assert now["average_from_today"] is None
        assert (
            "There is no average a day to give: today is the month's last day, and "
            "what is left is for today."
        ) in now["notes"]


async def test_a_new_person_without_spending_has_every_limit(mcp, seed):
    """Nothing recorded: each budget is available in full and nothing is
    explained away."""
    async with newcomer(mcp, seed, (2026, 12, 1), income="1000.00") as me:
        await me.budget([("Books", "31.00", []), ("Snacks", "62.00", [])])
        month = await month_of(me)
        lines = lines_of(month)
        assert [lines[n]["available"] for n in ("Books", "Snacks")] == [
            "31.00",
            "62.00",
        ]
        assert [lines[n]["adjustment"] for n in ("Books", "Snacks")] == ["0.00", "0.00"]
        assert month["summary"]["used_elsewhere_because"] == []
        assert month["summary"]["days_left"] == 31


def test_the_fixture_has_eight_days_left():
    """The reference amounts, so that nobody changes the scene by accident."""
    assert sum(D(a) for _, a, _ in DECEMBER_LINES) == D("411.90")
    assert date(2026, 12, 31) - date(2026, 12, 24) == date(2026, 12, 8) - date(
        2026, 12, 1
    )

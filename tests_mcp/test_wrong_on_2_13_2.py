"""The questions the version before answered wrongly, asked again (2.14.0).

These synthetic cases reproduce errors in 2.13.2 (``8e9b00cf``).
Every test here asks only for figures and words which that version gives too, so
there it fails on a wrong answer and not on a field it does not know: each test
names the answer it got. What 2.14.0 adds to the answers is tested in
``test_available_money``, ``test_planned_and_paid_dates``,
``test_what_an_expense_counts_on``, ``test_a_purchase_on_one_day``,
``test_month_situations`` and ``test_calendar_outlook``.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from tests_mcp import calendar_scenes as scenes

D = Decimal


async def month_of(me) -> dict:
    return await me.ask("get_calendar_month", include_averages=True)


def line_of(month: dict, name: str) -> dict:
    [line] = [c for c in month["categories"] if c["category_label"] == name]
    return line


def periods(month: dict, name: str) -> list:
    return [
        (int(w["local_start"][8:]), int(w["local_end"][8:]), w["original_allocation"])
        for w in month["windows"]["items"]
        if w["line_label"] == name
    ]


async def test_the_average_a_day_forgot_the_easels_three_euros(mcp, seed):
    """196.50 left for eight days. 2.13.2: 24.94, made of 199.50."""
    async with scenes.december(mcp, seed) as me:
        summary = (await month_of(me))["summary"]
        assert summary["left_to_spend"] == "196.50"
        assert summary["flexible_per_day"] == "24.56"


async def test_and_the_day_after(mcp, seed):
    """165.20 left for seven days. 2.13.2: 24.03, made of 168.20. The forecast
    for the six days after today was right and stays."""
    spent = [*scenes.DECEMBER_SPENT, (24, "27.00", "category:entertainment")]
    async with scenes.december(mcp, seed, spent, scenes.LINKED_LINES) as me:
        me.on(2026, 12, 25)
        await me.spend(me.today, "4.30", "Groceries")
        summary = (await month_of(me))["summary"]
        assert summary["left_to_spend"] == "165.20"
        assert summary["average_per_day"] == "27.53"
        assert summary["flexible_per_day"] == "23.60"


async def test_three_times_ten_for_three_days(mcp, seed):
    """2.13.2: 9.99, three averages of 3.33 added up."""
    async with scenes.newcomer(mcp, seed, (2026, 12, 29), income="1000.00") as me:
        await me.budget([(n, "10.00", []) for n in ("Books", "Snacks", "Games")])
        assert (await month_of(me))["summary"]["flexible_per_day"] == "10.00"


async def test_a_budget_is_counted_from_one_amount(mcp, seed):
    """18.42 can still go on groceries: 2.30 a day for eight days. 2.13.2 gave
    18.42 for the period and 2.34 a day, which is made of 18.70."""
    async with scenes.december(mcp, seed) as me:
        month = await month_of(me)
        [period] = [
            w for w in month["windows"]["items"] if w["line_label"] == "Groceries"
        ]
        assert period["remaining"] == "18.42"
        assert line_of(month, "Groceries")["left_per_day"] == "2.30"


async def test_no_bill_is_made_up_as_the_reason(mcp, seed):
    """The easel cost 3.00 more than its budget, so the others have less.
    2.13.2: "bills and savings first", in a month without a single bill."""
    async with scenes.december(mcp, seed) as me:
        month = await month_of(me)
        reasons = {w["limiting_factor"] for w in month["windows"]["items"]}
        assert "bills_and_savings_first" not in reasons


async def test_what_was_planned_for_the_23rd_and_the_24th_stays_there(mcp, seed):
    """Both were paid on the 25th. 2.13.2: 0.00, 0.00 and 137.00 planned."""
    async with scenes.christmas(mcp, seed, lines=scenes.LINKED_LINES) as me:
        days = (await month_of(me))["days"]
        assert [days[d - 1]["planned_scheduled"] for d in (23, 24, 25)] == [
            "87.00", "50.00", "0.00",
        ]  # fmt: skip


async def test_the_museum_leaves_art_fair_with_a_word(mcp, seed):
    """An expense recorded as entertainment lowers Art fair. 2.13.2 did not say
    so, neither with the expense nor before the budget was saved."""
    async with scenes.newcomer(
        mcp, seed, (2026, 12, 22), income="2900.00", savings="480.00"
    ) as me:
        draft = await me.budget(scenes.LINKED_LINES)
        assert any("Art fair (Entertainment)" in w for w in draft["warnings"])
        out = await me.ask(
            "add_transaction",
            amount="27.00",
            category="entertainment",
            merchant="Museum",
            idempotency_key=scenes.key(),
        )
        assert any("Art fair" in note for note in out["notes"]), out["notes"]


async def test_a_gift_on_one_day_is_not_a_monthly_amount(mcp, seed):
    """Asked for a price it did not have, 2.13.2 wanted "its monthly amount"."""
    async with scenes.christmas(mcp, seed) as me:
        asked = await me.call(
            "preview_monthly_budget",
            budget_lines=[{"label": "Gift for a colleague", "only_this_month": True}],
        )
        words = asked.content[0].text
        assert asked.is_error and "Gift for a colleague" in words
        assert "monthly amount" not in words, words


async def test_a_flat_tire_is_in_every_figure(mcp, seed):
    """A $60 repair nobody planned. The money with dates and the money without
    are what is left. 2.13.2: 43.61 more than that, the flexible budgets still
    held what the tire had taken."""
    async with scenes.flat_tire(mcp, seed) as me:
        month = await month_of(me)
        left, dated = month["summary"]["left_to_spend"], month["suggestions"]["total"]
        assert (left, dated) == ("1085.25", "296.51")
        assert D(month["summary"]["flexible_left"]) + D(dated) == D(left)


async def test_a_payday_on_the_last_day_starts_no_period_of_one_day(mcp, seed):
    """Paid on the 15th and on the 31st. 2.13.2: a third of the money for
    restaurants was for December 31 alone, and the first half was "over"."""
    async with scenes.household(mcp, seed) as me:
        assert periods(await month_of(me), "Restaurants") == [
            (1, 14, "120.00"), (15, 31, "120.00"),
        ]  # fmt: skip


async def test_a_coffee_costs_what_it_was_planned_at(mcp, seed):
    """1.50 every day, none recorded by the 10th. 2.13.2 suggested 2.14 and 2.15
    a day, to use up what the first nine days had not taken."""
    async with scenes.newcomer(mcp, seed, (2026, 11, 1), income="1000.00") as me:
        await me.budget(
            [("Coffee", "45.00", ["coffee"])],
            spending_patterns=[
                {
                    "line": "Coffee",
                    "kind": "planned",
                    "frequency": "daily",
                    "typical_amount": "1.50",
                }
            ],
        )
        me.on(2026, 11, 10)
        days = (await month_of(me))["suggestions"]["days"]
        assert len(days) == 21
        assert {i["amount"] for d in days for i in d["items"]} == {"1.50"}


async def test_the_last_period_has_all_that_is_left(mcp, seed):
    """$200 for fuel, nothing spent, December 22: the month's last period. 2.13.2
    said $50.00 through Dec 31 and $200.00 left this month."""
    async with scenes.newcomer(
        mcp, seed, (2026, 12, 1), income="3000.00", currency="USD", country="US"
    ) as me:
        await me.budget([("Fuel", "200.00", ["transport gas"])])
        me.on(2026, 12, 22)
        [fuel] = (await me.ask("get_spending_now"))["items"]
        assert (fuel["amount"], fuel["line_left_this_month"]) == ("200.00", "200.00")


@pytest.mark.parametrize(
    "name,pace,gone_in",
    [
        ("Groceries", "10.43", 2),  # 2.13.2: 1.30 a day, enough for 14 days
        ("Restaurants", "8.00", 4),  # 2.13.2: 1.00 a day, enough for 36 days
    ],
)
async def test_the_pace_is_of_the_plans_own_days(mcp, seed, name, pace, gone_in):
    """The plan began on the 22nd: 31.30 for groceries in three days."""
    async with scenes.december(mcp, seed) as me:
        line = line_of(await month_of(me), name)
        assert line["pace_per_day"] == pace
        assert line["pace_status"] == "faster_than_pace"
        assert line["days_until_exhausted"] == gone_in

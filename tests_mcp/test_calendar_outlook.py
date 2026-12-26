"""What the calendar's first screen says: what matters now, what is coming, and
one amount for one purchase.

The calendar review of 2026-12-25: in five seconds a person knows how much they
can spend and on what; a date nobody planned anything for stays empty; what MITA
names is a fact or says that it is a suggestion. Every figure here is checked
against the month's own data or against a sum written beside it, for the same
fictional people the pictures and the preview show (``calendar_scenes``).
"""

from __future__ import annotations

import random
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.services.core.engine import spending_rhythm as rhythm
from tests_mcp.calendar_scenes import (
    DECEMBER_LINES,
    SCENES,
    WORKDAYS,
    christmas,
    december,
    flat_tire,
    household,
    mid_month,
    newcomer,
    short_month,
)

D = Decimal
ZERO = D("0.00")
WITH_A_PLAN = [name for name in SCENES if name not in ("no_plan", "new_month")]


async def month_of(me, **args) -> dict:
    return await me.ask("get_calendar_month", **args)


def rows_of(month: dict) -> dict:
    return {h["category_label"]: h for h in month["highlights"]}


def budgets_of(month: dict) -> dict:
    return {c["category"]: c for c in month["categories"]}


def dated_of(month: dict) -> dict:
    """What MITA suggests per (date, budget)."""
    return {
        (day["date"], item["category"]): D(item["amount"])
        for day in month["suggestions"]["days"]
        for item in day["items"]
    }


def drawn_on(day: dict) -> Decimal:
    """The amount a date ahead shows in the grid; before 2.14.0 it was what the
    plan had put there."""
    return D(day.get("still_to_come") or day["planned_scheduled"])


# --- a purchase costs what it costs -------------------------------------------------


async def commuter(mcp, seed):
    """$5 of coffee on every working day of December (23: $115.00) and $50 of
    fuel on its four Saturdays, planned on the 1st."""
    return newcomer(
        mcp,
        seed,
        (2026, 12, 1),
        income="3000.00",
        currency="USD",
        tz="America/New_York",
        country="US",
        us_state="US-NY",
    )


COFFEE_AND_FUEL = dict(
    budget_lines=[
        {"label": "Coffee", "amount_is": "purchases", "replaces": ["coffee"]},
        {"label": "Fuel", "amount": "200.00", "replaces": ["transport gas"]},
    ],
    spending_patterns=[
        {
            "line": "Coffee",
            "kind": "planned",
            "frequency": "weekdays",
            "weekdays": WORKDAYS,
            "typical_amount": "5.00",
        },
        {
            "line": "Fuel",
            "kind": "planned",
            "frequency": "weekdays",
            "weekdays": ["saturday"],
            "typical_amount": "50.00",
        },
    ],
)


async def planned_december(me):
    draft = await me.ask("preview_monthly_budget", **COFFEE_AND_FUEL)
    assert draft["plan_total"] == "315.00"
    await me.ask(
        "save_monthly_budget",
        draft_token=draft["draft_token"],
        **({"preliminary_confirmed": True} if draft.get("save_needs_choice") else {}),
    )


async def test_a_skipped_coffee_never_makes_the_next_one_dearer(mcp, seed):
    """Three coffees of eleven by December 16, $40 of fuel on one Saturday and
    none on the next. 2.13.2 suggested $8.34 for a $5 coffee and $80 for a $50
    tank, beside a grid that said $5 and $50."""
    async with await commuter(mcp, seed) as me:
        await planned_december(me)
        me.on(2026, 12, 16)
        for day, amount, what in (
            (1, "5.00", "Coffee"),
            (2, "5.00", "Coffee"),
            (3, "5.00", "Coffee"),
            (5, "40.00", "Fuel"),
        ):
            await me.spend(date(2026, 12, day), amount, what)
        month = await month_of(me)
        dated = dated_of(month)
        coffees = {a for (_, line), a in dated.items() if line == "my:Coffee"}
        tanks = {a for (_, line), a in dated.items() if line == "my:Fuel"}
        assert (coffees, tanks) == ({D("5.00")}, {D("50.00")})
        # 12 working days and two Saturdays are left
        assert len(dated) == 14
        # the grid and the chat say the same amounts
        for day in month["days"]:
            if day["date"] >= "2026-12-16":
                on_it = [a for (d, _), a in dated.items() if d == day["date"]]
                assert drawn_on(day) == sum(on_it, ZERO), day["date"]
        now = await me.ask("get_spending_now")
        assert [(i["line"], i["amount"]) for i in now["items"]] == [
            ("my:Coffee", "5.00")
        ]
        # what the days that passed did not use stays the budget's money, on no
        # date: 11 - 3 coffees, 10.00 of one Saturday and all of the other
        budgets = budgets_of(month)
        assert budgets["my:Coffee"]["available"] == "100.00"
        assert budgets["my:Fuel"]["available"] == "160.00"
        lines = {x["category"]: x for x in month["suggestions"]["lines"]}
        assert [
            (x["suggested"], x["held"], x["held_reason"], x["held_not_used"])
            for x in (lines["my:Coffee"], lines["my:Fuel"])
        ] == [
            ("60.00", "40.00", "not_used", "40.00"),
            ("100.00", "60.00", "not_used", "60.00"),
        ]


@pytest.mark.parametrize(
    "unplanned, coffee, tank, unused",
    [
        # $52 on something with no budget leaves 80 and 128 of 100 and 160: the
        # money on no date gives way first, every purchase keeps its amount
        ("52.00", {D("5.00")}, {D("50.00")}, ("20.00", "28.00")),
        # $130 leaves 50 and 80: now the purchases themselves cost too much
        ("130.00", {D("4.16"), D("4.17")}, {D("40.00")}, ("0.00", "0.00")),
    ],
)
async def test_money_on_no_date_gives_way_before_a_purchase(
    mcp, seed, unplanned, coffee, tank, unused
):
    async with await commuter(mcp, seed) as me:
        await planned_december(me)
        me.on(2026, 12, 16)
        for day, amount, what in (
            (1, "5.00", "Coffee"),
            (2, "5.00", "Coffee"),
            (3, "5.00", "Coffee"),
            (5, "40.00", "Fuel"),
            (15, unplanned, "category:shopping"),
        ):
            await me.spend(date(2026, 12, day), amount, what)
        month = await month_of(me)
        dated = dated_of(month)
        assert {a for (_, x), a in dated.items() if x == "my:Coffee"} == coffee
        assert {a for (_, x), a in dated.items() if x == "my:Fuel"} == tank
        lines = {x["category"]: x for x in month["suggestions"]["lines"]}
        budgets = budgets_of(month)
        for key, on_no_date in zip(("my:Coffee", "my:Fuel"), unused):
            assert lines[key]["held_not_used"] == on_no_date
            together = D(lines[key]["suggested"]) + D(lines[key]["held"])
            assert together == D(budgets[key]["available"]), key


def test_a_purchase_ahead_never_gets_more_than_it_was_planned_at():
    """The engine's rule on its own, 4,000 made-up budgets: a date never gets
    more than the purchase still asks for, all of them get exactly that while the
    budget has the money, and every cent is on a date, on no date or withheld."""
    rng = random.Random(20261225)
    first = date(2026, 12, 1)
    for _ in range(4000):
        dates = sorted(rng.sample([first + timedelta(d) for d in range(31)], 6))
        planned = [D(rng.randint(1, 20000)) / 100 for _ in dates]
        today = first + timedelta(rng.randint(0, 30))
        # some dates were paid, in part or in full; MITA took from others since
        paid = [
            (p * rng.choice((0, 0, 1, 1, D("0.5")))).quantize(D("0.01"))
            for p in planned
        ]
        paid = [p if d <= today else ZERO for d, p in zip(dates, paid)]
        taken = [
            (p * rng.choice((0, 0, 0, D("0.3")))).quantize(D("0.01")) if d > today
            else ZERO
            for d, p in zip(dates, planned)
        ]  # fmt: skip
        spent_today = any(d == today and p > 0 for d, p in zip(dates, paid))
        item = rhythm.LineInput(
            "my:Fuel",
            sum(planned, ZERO) - sum(taken, ZERO),
            sum(paid, ZERO),
            purchase_dates=tuple(dates),
            purchase_amounts=tuple(
                (d, p - t) for d, p, t in zip(dates, planned, taken)
            ),
            purchase_asks=tuple((d, p - q) for d, p, q in zip(dates, planned, paid)),
            spent_today=spent_today,
        )
        asks = dict(item.purchase_asks)
        limit = rng.choice(
            (None, item.planned - item.spent, D(rng.randint(0, 30000)) / 100)
        )
        [line] = rhythm.month_suggestions([item], 2026, 12, today, limit).lines
        ahead = [d for d in dates if d > today or (d == today and not spent_today)]
        on_dates = {o.day: o.amount for o in line.opportunities}
        assert set(on_dates) <= set(ahead)
        assert all(ZERO < a <= asks[d] for d, a in on_dates.items())
        dated = sum(on_dates.values(), ZERO)
        assert dated + line.held + line.withheld == line.remaining
        assert ZERO <= line.not_used <= line.held
        has = line.remaining - line.withheld
        assert dated == min(has, sum((asks[d] for d in ahead), ZERO))


# --- one amount for one purchase, everywhere ----------------------------------------


@pytest.mark.parametrize("scene", WITH_A_PLAN)
async def test_a_date_ahead_shows_what_is_still_to_come_on_it(mcp, seed, scene):
    """The grid, the date's list, "coming up" and the chat name one amount for a
    purchase or a bill. Before 2.14.0 a $60 tire left $47.90 in the grid and
    $45.39 in the suggestion for the same Saturday."""
    async with SCENES[scene](mcp, seed) as me:
        month = await month_of(me)
        today = month["today"]
        bills = defaultdict(lambda: ZERO)
        for bill in month["bills"]:
            bills[bill["date"]] += D(bill["outstanding"])
        planned_lines = {
            c["category"]
            for c in month["categories"]
            if c["spending_type"] == "planned"
        }
        dated = dated_of(month)
        for day in month["days"]:
            when = day["date"]
            if when < today:
                assert day.get("still_to_come") is None, when
                continue
            purchases = [
                a for (d, x), a in dated.items() if d == when and x in planned_lines
            ]
            assert drawn_on(day) == bills[when] + sum(purchases, ZERO), when
        # "coming up" repeats them, and nothing else
        ahead = month["ahead"]
        for event in ahead["today"] + ahead["tomorrow"] + ahead["later"]:
            if event["kind"] == "purchase":
                key = (event["date"], event["category"])
                assert D(event["amount"]) == dated[key], event
        now = await me.ask("get_spending_now")
        for item in now["items"]:
            if item["kind"] != "window":
                assert D(item["amount"]) == dated[(today, item["line"])], item


@pytest.mark.parametrize("scene", WITH_A_PLAN)
async def test_every_budget_is_there_once_with_the_money_it_has(mcp, seed, scene):
    """Each everyday budget has one row. A row's amount is all the budget has,
    or says which part of it: its date's, or its period's until a date."""
    async with SCENES[scene](mcp, seed) as me:
        month = await month_of(me)
        rows = month["highlights"]
        budgets = {
            c["category"]: c
            for c in month["categories"]
            if c["group"] == "everyday" and c["spending_type"] != "unplanned"
        }
        assert sorted(h["category"] for h in rows) == sorted(budgets)
        dated = dated_of(month)
        lines = {x["category"]: x for x in month["suggestions"]["lines"]}
        windows = month["windows"]
        items = windows["items"] if windows else []
        for h in rows:
            amount, available = D(h["amount"]), D(budgets[h["category"]]["available"])
            mine = {d: a for (d, x), a in dated.items() if x == h["category"]}
            where = (scene, h)
            if h["when"] == "left":
                assert amount == available, where
            elif h["kind"] in ("today", "next_purchase"):
                assert amount == mine[h["date"]], where
                held = D(lines[h["category"]]["held"])
                assert sum(mine.values(), ZERO) + held == available, where
            else:
                assert h["when"].startswith("through "), where
                periods = [w for w in items if w["line"] == h["category"]]
                [open_now] = [w for w in periods if w["local_end"] == h["until"]]
                assert amount == D(open_now["remaining"]), where
                [divided] = [x for x in windows["lines"] if x["line"] == h["category"]]
                left = [D(w["remaining"]) for w in periods if w["status"] != "closed"]
                assert sum(left, ZERO) + D(divided["held"]) == available, where
            assert (h["kind"] in ("used_up", "over")) == (available == ZERO), where
        # together: what the month has, never less than nothing
        left = max(ZERO, D(month["summary"]["left_to_spend"]))
        assert sum((D(c["available"]) for c in budgets.values()), ZERO) == left


async def test_an_unplanned_repair_changes_the_next_fuel_everywhere(mcp, seed):
    """The repair of a tire nobody planned: $60.00 less for the budgets that have
    something left, each in proportion, and the grid says so for Saturday."""
    async with flat_tire(mcp, seed) as me:
        month = await month_of(me)
        fuel = dated_of(month)[("2026-12-12", "my:Fuel")]
        # 1,145.25 left before it, 1,085.25 after: 47.90 x 1085.25 / 1145.25
        assert fuel == D("45.39")
        saturday = next(d for d in month["days"] if d["date"] == "2026-12-12")
        assert drawn_on(saturday) == fuel + D("65.00")  # the phone bill is due too


# --- what matters now ---------------------------------------------------------------


async def test_what_matters_now_comes_first(mcp, seed):
    """An American household on December 9. Today's coffee, the budget that goes
    too fast, what is open now, the next dates, then what is on no date."""
    async with household(mcp, seed) as me:
        rows = (await month_of(me))["highlights"]
        assert [
            (h["kind"], h["category_label"], h["amount"], h["when"]) for h in rows
        ] == [
            ("today", "Coffee", "5.00", "today"),
            ("runs_out_early", "Restaurants", "13.90", "through Dec 14"),
            ("period", "Groceries", "150.00", "through Dec 14"),
            ("period", "Fun", "47.00", "through Dec 14"),
            ("next_purchase", "Fuel", "47.90", "Sat, Dec 12"),
            ("next_purchase", "Gallery tickets", "80.00", "Sun, Dec 20"),
            ("left", "Car maintenance", "200.00", "left"),
            ("left", "Home", "120.00", "left"),
        ]
        said = {h["category_label"]: h["detail"] for h in rows}
        assert said["Coffee"] == "a day you named, 16 more ahead"
        assert said["Restaurants"] == "then $120.00 from Dec 15"
        assert said["Fuel"] == "a day you named, 2 more ahead"
        assert said["Car maintenance"] == "nothing of $200.00 spent yet"
        # 106.10 of 240.00 in nine days of thirty-one
        assert rows[1]["pace"] == "44% used in 9 of 31 days"


async def test_a_date_mita_proposes_is_said_to_be_its_own(mcp, seed):
    """ "About once a week", no day named: the dates are MITA's, and the calendar
    and the answer about today say so in the same plain words."""
    async with newcomer(mcp, seed, (2026, 12, 1), income="1500.00") as me:
        await me.budget(
            [("Fuel", "200.00", ["transport gas"])],
            spending_patterns=[
                {"line": "Fuel", "kind": "planned", "frequency": "weekly"}
            ],
        )
        month = await month_of(me)
        dates = [
            date.fromisoformat(day["date"]) for day in month["suggestions"]["days"]
        ]
        assert len(dates) == 4 and len({d.weekday() for d in dates}) == 1, dates
        assert rows_of(month)["Fuel"]["detail"] == "a date MITA proposes, 3 more ahead"
        me.on(dates[0].year, dates[0].month, dates[0].day)
        now = await me.ask("get_spending_now")
        assert "Dated today: Fuel €50.00 (on a date MITA proposes)." in now["say"]


async def test_the_art_fair_month_says_which_budget_went_over(mcp, seed):
    """December 24 of the art fair example: what is used up or over is last, with
    how much, and nothing has a date nobody named."""
    async with december(mcp, seed) as me:
        month = await month_of(me)
        rows = rows_of(month)
        easel, fuel = rows["Easel"], rows["Fuel"]
        assert (easel["kind"], easel["amount"], easel["over"]) == (
            "over",
            "0.00",
            "3.00",
        )
        assert easel["detail"] == "€3.00 over its €87.00 limit"
        assert (fuel["kind"], fuel["detail"]) == ("used_up", "all of €50.00 is used")
        assert [h["category_label"] for h in month["highlights"]][-2:] == [
            "Fuel",
            "Easel",
        ]
        assert month["suggestions"]["days"] == []
        ahead = month["ahead"]
        assert (ahead["today"], ahead["tomorrow"], ahead["later"]) == ([], [], [])


async def test_a_budget_used_up_by_others_says_so(mcp, seed):
    """Nothing recorded on a budget, nothing left of it: the money went on
    something else, and "all of it is used" would be untrue."""
    async with newcomer(mcp, seed, (2026, 12, 1), income="1500.00") as me:
        await me.budget(
            [
                ("Groceries", "200.00", ["groceries"]),
                ("Clothing", "50.00", ["clothing"]),
            ]
        )
        me.on(2026, 12, 10)
        await me.spend(date(2026, 12, 9), "250.00", "category:travel")
        rows = rows_of(await month_of(me))
        assert (rows["Clothing"]["kind"], rows["Clothing"]["amount"]) == (
            "used_up",
            "0.00",
        )
        assert rows["Clothing"]["detail"] == "used up by other spending"


@pytest.mark.parametrize(
    "spent, goes_fast",
    [
        # one big shop on the first day says nothing about a pace
        ([(1, "120.00")], False),
        ([(1, "60.00"), (1, "60.00")], False),
        # 120 of 200 in ten days of thirty-one, on two days: gone by the 17th
        ([(2, "60.00"), (8, "60.00")], True),
        # 60 in ten days lasts the month
        ([(2, "30.00"), (8, "30.00")], False),
    ],
)
async def test_a_pace_needs_days_and_purchases(mcp, seed, spent, goes_fast):
    async with newcomer(mcp, seed, (2026, 12, 1), income="1500.00") as me:
        await me.budget([("Groceries", "200.00", ["groceries"])])
        me.on(2026, 12, 10)
        for day, amount in spent:
            await me.spend(date(2026, 12, day), amount, "Groceries")
        month = await month_of(me)
        row = rows_of(month)["Groceries"]
        assert (row["kind"] == "runs_out_early") == goes_fast, row
        assert (row["pace"] is not None) == goes_fast
        if goes_fast:
            assert row["pace"] == "60% used in 10 of 31 days"
            # 12.00 a day, 80.00 left: 8.00 of it for the seventh day from now
            assert row["date"] == "2026-12-17"


# --- one short question -------------------------------------------------------------


@pytest.mark.parametrize("scene", WITH_A_PLAN)
async def test_at_most_one_question(mcp, seed, scene):
    async with SCENES[scene](mcp, seed) as me:
        month = await month_of(me)
        asked = [h for h in month["highlights"] if h["question"]]
        assert len(asked) <= 1, asked


async def test_dates_before_the_plan_are_asked_about_first(mcp, seed):
    """A plan made on December 17 with fuel on every Saturday: only the person
    knows whether the 5th and the 12th were paid for."""
    async with mid_month(mcp, seed) as me:
        month = await month_of(me)
        asked = [h for h in month["highlights"] if h["question"]]
        assert [(h["category_label"], h["question"]) for h in asked] == [
            (
                "Fuel",
                "Fuel: were the purchases of Dec 5 and Dec 12 made, before this plan "
                "began? $100.00 is kept for them.",
            )
        ]
        # two days later nothing is recorded for the 19th either: that money is
        # not part of the question, and Saturday the 26th still costs $50.00
        me.on(2026, 12, 21)
        month = await month_of(me)
        [line] = [
            x for x in month["suggestions"]["lines"] if x["category"] == "my:Fuel"
        ]
        assert (line["suggested"], line["held"], line["held_reason"]) == (
            "50.00",
            "150.00",
            "before_plan_start",
        )
        assert line["held_not_used"] == "50.00"
        question = rows_of(month)["Fuel"]["question"]
        assert question.endswith("$100.00 is kept for them.")
        shown = await me.call("show_financial_calendar")
        assert "so $100.00 is held for them" in shown.content[0].text


async def test_a_date_that_passed_with_nothing_recorded_is_asked_about(mcp, seed):
    """The easel was planned for the 23rd; on the 24th nothing is recorded."""
    async with newcomer(
        mcp, seed, (2026, 12, 22), income="2900.00", savings="480.00"
    ) as me:
        await me.budget(
            DECEMBER_LINES,
            spending_patterns=[
                {
                    "line": "Easel",
                    "kind": "planned",
                    "frequency": "dates",
                    "days_of_month": [23],
                }
            ],
        )
        me.on(2026, 12, 24)
        month = await month_of(me)
        row = rows_of(month)["Easel"]
        assert (row["kind"], row["amount"], row["when"]) == (
            "not_recorded",
            "87.00",
            "left",
        )
        assert row["detail"] == "planned for Wed, Dec 23, nothing recorded yet"
        assert row["question"] == ("Did you buy Easel on Dec 23, or is it still ahead?")
        # nothing is assumed: it is not spent, and it is on no date ahead
        assert month["summary"]["everyday_spent"] == "0.00"
        assert month["suggestions"]["days"] == []


async def test_a_small_budget_is_not_worth_a_question(mcp, seed):
    """One question when the answer changes what MITA can say about a good part
    of what is left; none about a budget with a few euros."""
    async with newcomer(mcp, seed, (2026, 12, 1), income="1500.00") as me:
        await me.budget(
            [
                (name, "50.00", [])
                for name in ("Books", "Plants", "Paint", "Wool", "Tea")
            ]
        )
        month = await month_of(me)
        assert not [h for h in month["highlights"] if h["question"]]
    async with newcomer(mcp, seed, (2026, 12, 1), income="1500.00") as me:
        await me.budget([("Party", "400.00", []), ("Books", "50.00", [])])
        rows = rows_of(await month_of(me))
        assert rows["Party"]["question"] == (
            "Party: one purchase or several, and on which days?"
        )


# --- what is coming -----------------------------------------------------------------


def said_of(events) -> list:
    return [(e["date"][5:], e["kind"], e["name"], e["amount"]) for e in events]


async def test_what_is_coming(mcp, seed):
    """Each payment and each budget's purchases once, on the nearest date; a
    payday the person named; the rent of the next month."""
    async with household(mcp, seed) as me:
        ahead = (await month_of(me))["ahead"]
        assert said_of(ahead["today"]) == [("12-09", "purchase", "Coffee", "5.00")]
        assert said_of(ahead["tomorrow"]) == [("12-10", "purchase", "Coffee", "5.00")]
        assert said_of(ahead["later"]) == [
            ("12-11", "purchase", "Coffee", "5.00"),
            ("12-12", "bill", "Phone", "65.00"),
            ("12-12", "purchase", "Fuel", "47.90"),
            ("12-15", "payday", "Payday", None),
            ("12-20", "purchase", "Gallery tickets", "80.00"),
            ("12-28", "bill", "Car insurance", "140.00"),
            ("01-01", "bill", "Rent", "1900.00"),
        ]
        # through Sunday the 13th: three coffees and Saturday's fuel
        week = ahead["week"]
        assert (week["to_date"], week["days"]) == ("2026-12-13", 5)
        assert (week["bills"], week["purchases"]) == ("65.00", "62.90")


async def test_an_overdue_bill_is_the_next_one_not_januarys(mcp, seed):
    """The rent of December 10 is not paid on the 14th: "coming up" does not
    name January's rent as if December's were done."""
    async with short_month(mcp, seed) as me:
        month = await month_of(me)
        overdue = [b["name"] for b in month["reminders"] if b["state"] == "overdue"]
        assert overdue == ["Rent"]
        ahead = month["ahead"]
        names = [e["name"] for e in ahead["today"] + ahead["later"]]
        assert "Rent" not in names
        assert said_of(ahead["today"]) == [("12-14", "bill", "Electricity", "85.00")]


@pytest.mark.parametrize(
    "today, ends, days",
    [
        ((2026, 12, 9), "2026-12-13", 5),  # a Wednesday: through Sunday
        ((2026, 12, 12), "2026-12-13", 2),  # a Saturday
        ((2026, 12, 13), "2026-12-20", 8),  # a Sunday: through the next one
        ((2026, 12, 29), "2026-12-31", 3),  # the month ends first
        ((2026, 12, 31), "2026-12-31", 1),
    ],
)
async def test_the_week_ends_on_sunday_or_with_the_month(mcp, seed, today, ends, days):
    async with newcomer(mcp, seed, (2026, 12, 1), income="1500.00") as me:
        await me.budget([("Groceries", "310.00", ["groceries"])])
        me.on(*today)
        month = await month_of(me, include_averages=True)
        week = month["ahead"]["week"]
        assert (week["to_date"], week["days"]) == (ends, days)
        left_days = 31 - today[2] + 1
        even = (D("310.00") * days / left_days).quantize(D("0.01"), "ROUND_HALF_UP")
        assert week["even_share"] == str(even)
        assert (week["bills"], week["purchases"]) == ("0.00", "0.00")


async def test_a_likely_purchase_is_never_counted_twice(mcp, seed, connection):
    """Groceries on the person's own Wednesdays and Saturdays are likely, not
    planned. "Coming up" names them with where they come from; the week's sum of
    planned purchases holds none of them, and no date does, because their money is
    in the budgets with no dates and is counted there."""
    from tests_mcp import test_economic_personalization as ep

    user, m, token = await ep.person(mcp, seed, income=800)
    await ep.records_begin(seed, user)
    await ep.grocery_history(seed, user)
    await ep.save(m, token, await ep.call(m, token, "preview_monthly_budget"))
    month = await ep.call(m, token, "get_calendar_month", {"include_averages": True})
    ahead = month["ahead"]
    likely = [
        e
        for e in ahead["today"] + ahead["tomorrow"] + ahead["later"]
        if e["kind"] == "purchase"
    ]
    assert {(e["name"], e["state"]) for e in likely} == {("Groceries", "history")}
    week, summary = ahead["week"], month["summary"]
    assert (week["bills"], week["purchases"]) == ("0.00", "0.00")
    assert summary["flexible_left"] == summary["left_to_spend"]
    even = D(summary["flexible_left"]) * week["days"] / summary["days_left"]
    assert D(week["even_share"]) == even.quantize(D("0.01"), "ROUND_HALF_UP")
    assert all(drawn_on(d) == ZERO for d in month["days"])


async def test_what_today_changed(mcp, seed):
    """246.70 spent by Christmas, 144.30 of it today: 309.50 was left this
    morning and 165.20 is left now."""
    async with christmas(mcp, seed) as me:
        month = await month_of(me)
        ahead = month["ahead"]
        assert (ahead["spent_today"], ahead["left_before_today"]) == (
            "144.30",
            "309.50",
        )
        assert month["summary"]["left_to_spend"] == "165.20"


async def test_a_month_with_no_dates_names_none(mcp, seed):
    """No date was named and no bill saved: nothing is coming, and MITA fills no
    day of the month with a purchase of its own."""
    async with december(mcp, seed) as me:
        month = await month_of(me)
        assert all(
            drawn_on(d) == ZERO for d in month["days"] if d["date"] >= month["today"]
        )
        assert month["ahead"]["week"]["purchases"] == "0.00"
        assert month["suggestions"]["total"] == "0.00"


@pytest.mark.parametrize(
    "stated, today, december_days, next_one",
    [
        (
            dict(pay_frequency="twice_monthly", pay_days=[15, 31]),
            9,
            ["15", "31"],
            "12-15",
        ),
        (
            dict(pay_frequency="twice_monthly", pay_days=[15, 31]),
            15,
            ["15", "31"],
            "12-31",
        ),
        (dict(pay_frequency="monthly", pay_days=[5]), 9, ["05"], "01-05"),
        # weekly or irregular pay has no day of the month: MITA names none
        (dict(pay_frequency="weekly"), 9, [], None),
        (dict(pay_frequency="irregular"), 9, [], None),
    ],
)
async def test_a_payday_is_a_day_the_person_named(
    mcp, seed, stated, today, december_days, next_one
):
    async with newcomer(mcp, seed, (2026, 12, 1), income="1500.00", **stated) as me:
        await me.budget([("Groceries", "300.00", ["groceries"])])
        me.on(2026, 12, today)
        month = await month_of(me)
        assert [d[8:] for d in month["paydays"]] == december_days
        coming = [
            e for k in ("today", "tomorrow", "later") for e in month["ahead"][k]
            if e["kind"] == "payday"
        ]  # fmt: skip
        assert [e["date"][5:] for e in coming] == ([next_one] if next_one else [])
        # a payday is a date, never an amount: MITA does not know what arrived
        assert all(e["amount"] is None for e in coming)

"""Calendar component v10, rendered: the calendar review of 2026-12-25.

"The user should understand within five seconds how much money there is and
what it is for." v10 therefore shows, in this order: what is left, a few
budgets with ONE amount each and why, the next bills and purchases, and then
the month. These checks hold what v10 brought; the older ones are in
``test_calendar_rendering.py`` and ``test_calendar_v9_rendering.py``.

Every month here is one of the fictional ones in ``calendar_scenes.py``, made
through MITA's own tools: a synthetic December (eight budgets, an easel that
cost 3.00 more, an evening in no budget, two purchases paid later than
planned), an American household with a rent, a payday and habits, and the same
household before and after a $60 tire. The figures on screen are compared with
the payload the tools returned, and added up.
"""

from __future__ import annotations

import asyncio
import re
from contextlib import asynccontextmanager
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Tuple

import pytest

from tests_mcp import calendar_scenes as scenes
from tests_mcp.test_calendar_rendering import (
    InProcessBridge,
    _harness,
    accessible,
    calc_rows,
    export,
    keep,
    no_console_error,
    page_text,
    plain,
    rows_in,
    set_filter,
    text_of,
    view_all,
    wait_title,
    whole_month,
)
from tests_mcp.test_calendar_v9_rendering import (
    BLOCKS,
    DAY,
    LINES,
    MARKS,
    available_of,
    each,
    fits,
    month_of,
    open_card,
    open_full,
    suggested,
)

if True:  # the browser packages: test_calendar_rendering skips or fails first
    from playwright.sync_api import sync_playwright

D = Decimal
SIGN = {"EUR": "€", "USD": "$"}
# The ink an amount is written in, and which dates carry one.
INKS = """() => Object.fromEntries([...document.querySelectorAll('.grid .cell[data-date]')]
  .filter(c => c.querySelector('.amt .v')).map(c => [c.dataset.date, {
    value: c.querySelector('.amt .v').dataset.amount,
    ink: getComputedStyle(c.querySelector('.amt')).color, past: c.classList.contains('past')}]))"""


class SceneBridge(InProcessBridge):
    """The component's own calls, answered by MITA for a scene's person."""

    def __init__(self, loop, me):
        super().__init__(loop, None, "")
        self.me = me

    async def _call(self, tool: str, arguments: dict):
        async with self.lock:
            return await self.me.client.call_tool(tool, arguments)


@asynccontextmanager
async def drawn(scene, mcp, seed, **more):
    """A scene, the bridge to its tools and what show_financial_calendar gave."""
    async with scene(mcp, seed, **more) as me:
        bridge = SceneBridge(asyncio.get_running_loop(), me)
        result = await me.call("show_financial_calendar")
        assert not result.is_error, result.content[0].text
        yield me, bridge, result.model_dump(
            mode="json", by_alias=True, exclude_none=True
        )


def said(month: dict, value) -> str:
    """An amount as the component writes it."""
    amount = D(value)
    return f"{'-' if amount < 0 else ''}{SIGN[month['currency']]}{abs(amount):,.2f}"


def read(text: str) -> Decimal:
    """The amount in a cell's words: "− €3.00" and "€3.00" are both 3.00."""
    (found,) = re.findall(r"\d[\d,]*\.\d\d", text)
    return D(found.replace(",", ""))


def day_name(iso: str) -> str:
    return f"{date.fromisoformat(iso):%b} {int(iso[-2:])}"


# --- five seconds -----------------------------------------------------------------


@pytest.mark.parametrize("name", ("household", "christmas"))
async def test_the_first_screen_answers_how_much_and_for_what(mcp, seed, name):
    """On a phone of 390 × 844 px, before any scrolling: what is left and until
    when, three budgets with one amount each and why they stand there, and
    what is coming — in words when nothing is. The month's grid begins on the
    same screen. In 2.13.2 the grid came first and MITA's suggestions began
    about two screens under it."""
    harness = _harness()
    async with drawn(scenes.SCENES[name], mcp, seed) as (_me, bridge, result):
        month = month_of(result)
        left = month["summary"]["left_to_spend"]

        def look(host, width: int, where: str) -> None:
            at = host.frame.evaluate(BLOCKS)
            rows = suggested(host)
            assert text_of(host, "#money-available") == said(month, left), where
            hero = plain(text_of(host, ".hero"))
            assert "left to spend through Dec 31" in hero, (where, hero)
            assert "your budget, not your bank balance" in hero, (where, hero)
            assert text_of(host, "#today-title") == "MITA suggests", where
            first = [h for h in month["highlights"] if D(h["amount"]) > 0][:3]
            assert [(r["name"], r["amount"], r["when"], r["why"]) for r in rows] == [
                (
                    h["category_label"],
                    said(month, h["amount"]),
                    plain(h["when"]),
                    plain(h["detail"]),
                )
                for h in first
            ], (where, rows)
            # no share of a day is offered as advice
            text = page_text(host)
            assert "a day if spread" not in text and "≈" not in text, (where, text)
            events = rows_in(host, "#coming-up")
            if name == "household":
                assert [(e["name"], e["amount"]) for e in events[:2]] == [
                    ("Phone", "$65.00"),
                    ("Fuel", "$47.90"),
                ], (where, events)
            else:
                assert events == [], (where, events)
                assert (
                    text_of(host, "#nothing-dated")
                    == "No bills or planned purchases through Dec 31."
                ), where
            if width < 560:
                rows_end = at.pop("rows")[1]
                order = ["figure", "suggestions", "coming", "grid", "legend", "actions"]
                assert sorted(at, key=lambda n: at[n][0]) == order, (where, at)
                if width == 390:
                    assert rows_end <= 480, (where, rows_end, at)
                    assert at["coming"][1] <= 700 and at["grid"][0] <= 720, (where, at)
                    assert at["actions"][1] <= 920, (where, at)
            fits(harness, host, where)
            keep(host, f"first-screen-{name}-{where.replace(' ', '-')}", full=True)

        await asyncio.to_thread(
            each, harness, bridge, result, look, widths=(320, 390, 430, 820)
        )


# --- one amount for each budget, and how it comes about ---------------------------


def _why(host, slug: str) -> Tuple[Dict[str, Decimal], str]:
    """An opened row's sum ``{words: amount}`` and the sentences under it."""
    rows = host.frame.evaluate(
        "(s) => [...document.querySelectorAll(s + ' .calc > div')].map("
        "d => [...d.children].map(c => c.textContent.trim()))",
        f"#row-{slug}-why",
    )
    words = host.frame.evaluate(
        "(s) => [...document.querySelectorAll(s + ' > p')].map(p => p.textContent).join(' ')",
        f"#row-{slug}-why",
    )
    return {label: read(value) for label, value in rows}, plain(words)


@pytest.mark.parametrize(
    "name", ("christmas", "household", "flat_tire", "mid_month", "last_day")
)
async def test_every_budgets_amount_adds_up_to_the_cent(mcp, seed, name):
    """Each budget opened: its limit, less what is spent, less (or plus) what
    the month moved, is what is left; the dates and periods named under it add
    up to that same amount; and all budgets together are the main figure. In
    2.13.2 a budget had two amounts ("18.70 / 18.42") and the list added up to
    neither of them."""
    harness = _harness()
    async with drawn(scenes.SCENES[name], mcp, seed) as (_me, bridge, result):
        month = month_of(result)
        lines = {
            c["category"]: c
            for c in month["categories"]
            if c["available"] is not None and c["limit"] is not None
        }
        total = sum((D(c["available"]) for c in lines.values()), D(0))
        assert total == D(month["summary"]["left_to_spend"])

        def look(host, width: int, where: str) -> None:
            view_all(host)
            ids = host.frame.evaluate(
                "() => [...document.querySelectorAll('#today-suggestions button.srow')]"
                ".map(b => b.id)"
            )
            shown_rows = {r["name"]: r for r in suggested(host)}
            assert len(ids) == len(shown_rows), (where, ids)
            added = D(0)
            for row_id in ids:
                host.frame.click(f"#{row_id}")
                host.settle(120)
                sums, words = _why(host, row_id[4:])
                (line,) = [
                    c
                    for key, c in lines.items()
                    if re.sub(r"[^a-z0-9]+", "-", key, flags=re.I) == row_id[4:]
                ]
                label = line["category_label"]
                limit, spent = sums["Monthly limit"], sums["− Spent"]
                moved = sums.get("+ Covered by your other budgets", D(0)) - sums.get(
                    "− Used elsewhere this month", D(0)
                )
                left = sums["= Left to spend"]
                assert limit - spent + moved == left, (where, label, sums)
                assert (limit, spent, left) == (
                    D(line["limit"]),
                    D(line["spent"]),
                    D(line["available"]),
                ), (where, label, sums)
                assert moved == D(line["adjustment"]), (where, label, sums)
                added += left
                split = re.search(r"split of it: ([^.]*(?:\.\d\d[^.]*)*)\.", words)
                if split:
                    parts = [
                        D(x.replace(",", ""))
                        for x in re.findall(r"[$€]([\d,]+\.\d\d)", split.group(1))
                    ]
                    assert sum(parts) == left, (where, label, words)
                assert text_of(host, f"#{row_id}-why-show").strip() == (
                    f"Show only {label}"
                ), where
                fits(harness, host, f"{where}, {label}")
                host.frame.click(f"#{row_id}")
                host.settle(60)
            assert added == total, (where, added)
            keep(host, f"all-budgets-{name}-{where.replace(' ', '-')}", full=True)
            # the open calendar's list says the same amounts
            open_full(host)
            listed = {x["name"]: x for x in host.frame.evaluate(LINES)}
            for line in lines.values():
                row = listed[line["category_label"]]
                over = D(line["spent"]) - D(line["limit"])
                if D(line["available"]) > 0:
                    expected = f"{said(month, line['available'])} left"
                elif over > 0 and D(line["limit"]) > 0:
                    expected = f"{said(month, over)} over"
                else:
                    expected = None  # used up, or spending in no budget
                if expected:
                    assert plain(row["amount"]) == expected, (where, row)
            fits(harness, host, where + ", open")

        await asyncio.to_thread(
            each,
            harness,
            bridge,
            result,
            look,
            widths=(390, 1280),
            themes=("light",),
        )


async def test_an_unexpected_repair_is_explained_once(mcp, seed):
    """A $60 tire nobody planned. The figure on top falls by exactly $60.00,
    the budgets' amounts fall by $60.00 together, and why is one plain
    sentence — not a phrase about bills and savings under every budget (2.13.2:
    "held for your bills and savings", eight times, though neither was the
    reason)."""
    harness = _harness()
    async with drawn(scenes.flat_tire, mcp, seed, repaired=False) as (
        me,
        bridge,
        result,
    ):
        before = month_of(result)
        assert before["summary"]["used_elsewhere_say"] is None
        assert before["summary"]["used_elsewhere_because"] == []
        await me.spend(
            me.today, "60.00", "category:transportation", merchant="Tire shop"
        )
        again = (await me.call("show_financial_calendar")).model_dump(
            mode="json", by_alias=True, exclude_none=True
        )
        after = month_of(again)
        reason = (
            "Transport ($60.00) was in no budget, so your budgets have $60.00 "
            "less to spend."
        )
        first, second = available_of(before), available_of(after)
        assert set(first) == set(second)
        lost = {k: read(first[k]) - read(second[k]) for k in first}
        assert sum(lost.values()) == D("60.00") and all(v >= 0 for v in lost.values())

        def look(host, width: int, where: str) -> None:
            assert text_of(host, "#money-available") == said(
                after, D(before["summary"]["left_to_spend"]) - 60
            ), where
            text = page_text(host)
            assert text.count(reason) == 1, (where, text)
            assert text_of(host, "#used-elsewhere").strip() == reason, where
            assert "held for" not in text and "savings and bills" not in text, where
            assert "· $60.00 today" in plain(text_of(host, "#spent-of")), where
            # what today did to the month, on today's own page
            host.frame.click("#mday-2026-12-09")
            host.settle(200)
            found = host.frame.evaluate(DAY)
            assert "$1,145.25 was left this month before today, $1,085.25 now." in (
                plain(found["text"])
            ), (where, found["text"])
            assert dict(found["sections"])["Recorded"] == [
                ["Transport", "$60.00", "in no budget"]
            ], (where, found)
            fits(harness, host, where)
            keep(host, f"tire-{where.replace(' ', '-')}", full=True)
            open_full(host)
            assert page_text(host).count(reason) == 1, where
            fits(harness, host, where + ", open")

        def untouched(host, width: int, where: str) -> None:
            assert host.frame.query_selector("#used-elsewhere") is None, where
            assert "less to spend" not in page_text(host), where

        def both() -> None:
            each(harness, bridge, result, untouched, widths=(390,), themes=("light",))
            each(harness, bridge, again, look, widths=(320, 390, 1280))

        await asyncio.to_thread(both)


# --- what was planned, and when it was paid ---------------------------------------


async def test_a_purchase_paid_later_keeps_its_planned_date(mcp, seed):
    """A purchase paid late: the easel (€87.00) was planned
    for the 23rd and fuel (€50.00) for the 24th, both were paid on the 25th.
    2.13.2 said that €137.00 had been planned for the 25th and nothing for the
    days before. The dates keep the plan, the 25th shows what was paid and for
    which date, and nothing is counted twice."""
    harness = _harness()
    async with drawn(scenes.christmas, mcp, seed) as (_me, bridge, result):
        month = month_of(result)
        days = {d["date"]: d for d in month["days"]}
        assert [
            (iso, days[f"2026-12-{iso}"]["planned_scheduled"])
            for iso in ("23", "24", "25")
        ] == [("23", "87.00"), ("24", "50.00"), ("25", "0.00")]
        assert days["2026-12-25"]["spent"] == "144.30"

        def look(host, width: int, where: str) -> None:
            whole_month(host)
            host.frame.click("#mday-2026-12-23")
            host.settle(200)
            found = host.frame.evaluate(DAY)
            sections = dict(found["sections"])
            assert found["stat"] == "€24.00 spent", (where, found)
            assert sections["Recorded"] == [["Restaurants", "€24.00", ""]], sections
            ((name, amount, why),) = sections["Was planned"]
            assert (name, amount) == ("Easel", "€87.00"), (where, sections)
            assert why == "paid on Dec 25", (where, why)
            host.frame.click("#mday-2026-12-24")
            host.settle(200)
            ((name, amount, why),) = dict(host.frame.evaluate(DAY)["sections"])[
                "Was planned"
            ]
            assert (name, amount, why) == ("Fuel", "€50.00", "paid on Dec 25"), where
            fits(harness, host, where + ", the 24th")
            host.frame.click("#mday-2026-12-25")
            host.settle(200)
            found = host.frame.evaluate(DAY)
            sections = dict(found["sections"])
            assert found["stat"] == "€144.30 spent", (where, found)
            assert set(sections) == {"Recorded"}, (where, sections)  # nothing planned
            rows = {r[0]: r[1:] for r in sections["Recorded"]}
            assert rows["Easel"][0] == "€90.00", (where, rows)
            assert "planned for Dec 23 at €87.00" in rows["Easel"][1], (where, rows)
            assert rows["Fuel"][0] == "€50.00", (where, rows)
            assert "planned for Dec 24" in rows["Fuel"][1], (where, rows)
            assert rows["Coffee"] == ["€4.30", ""], (where, rows)
            assert sum(read(r[0]) for r in rows.values()) == D("144.30"), (where, rows)
            assert "€309.50 was left this month before today, €165.20 now." in plain(
                found["text"]
            ), (where, found["text"])
            fits(harness, host, where + ", the 25th")
            keep(host, f"paid-later-{where.replace(' ', '-')}", full=True)
            open_full(host)
            amounts = {
                iso: cell["value"]
                for iso, cell in host.frame.evaluate(INKS).items()
                if cell["value"] is not None
            }
            assert amounts == {
                "2026-12-22": "28.60",
                "2026-12-23": "24.00",
                "2026-12-24": "49.80",
                "2026-12-25": "144.30",
            }, (where, amounts)

        await asyncio.to_thread(
            each, harness, bridge, result, look, widths=(320, 390, 1280)
        )


# --- what is coming ---------------------------------------------------------------


async def test_what_is_coming_names_each_thing_once(mcp, seed):
    """Bills not paid yet, purchases the user gave a date, the next payday: one
    row for each on its nearest date, a habit with how many more there are.
    What MITA already says above is not said again in the card; the open
    calendar has them all, and what the rest of the week holds — with the
    average called arithmetic."""
    harness = _harness()
    async with drawn(scenes.household, mcp, seed) as (_me, bridge, result):
        month = month_of(result)
        ahead = month["ahead"]
        expected = [
            ("Coffee", "$5.00", "today, 16 more ahead"),
            ("Phone", "$65.00", "Bill · in 3 days"),
            ("Fuel", "$47.90", "in 3 days, 2 more ahead"),
            ("Payday", "", "in 6 days"),
            ("Gallery tickets", "$80.00", "in 11 days"),
            ("Car insurance", "$140.00", "Bill · in 19 days"),
            ("Rent", "$1,900.00", "Bill · in 23 days"),
        ]
        week = ahead["week"]
        assert (week["to_date"], week["days"]) == ("2026-12-13", 5)

        def events(host) -> List[tuple]:
            return [
                (r["name"], r["amount"], r["why"].split(". ")[-1])
                for r in rows_in(host, "#coming-up")
            ]

        def look(host, width: int, where: str) -> None:
            # the next two; coffee stands under "MITA suggests" already
            assert events(host) == expected[1:3], (where, events(host))
            open_full(host)
            assert events(host) == expected[:5], (where, events(host))
            host.frame.click("#all-events")
            host.settle(200)
            assert events(host) == expected, (where, events(host))
            assert host.frame.get_attribute("#all-events", "aria-expanded") == "true"
            note = plain(text_of(host, "#coming-up .note"))
            assert note == (
                f"Through Sun, Dec 13: {said(month, week['bills'])} in bills and "
                f"{said(month, week['purchases'])} in planned purchases; the budgets "
                f"with no dates come to about {said(month, week['even_share'])} for "
                "these 5 days if spread evenly: arithmetic, not a limit."
            ), (where, note)
            fits(harness, host, where)
            keep(host, f"coming-{where.replace(' ', '-')}", full=True)
            if width != 640:
                accessible(host, where)
            # a payday is marked on its date and says so there
            host.frame.click("#day-2026-12-15")
            host.settle(200)
            assert "Payday" in text_of(host, "#day-payday"), where

        await asyncio.to_thread(
            each, harness, bridge, result, look, widths=(320, 640, 1280)
        )


async def test_a_month_with_nothing_dated_is_a_useful_state(mcp, seed):
    """Nothing is made up to fill a date. The open calendar says that nothing
    is dated, that the money is not tied to a day, and how to put something on
    one; a date ahead says the same for itself."""
    harness = _harness()
    async with drawn(scenes.december, mcp, seed) as (_me, bridge, result):
        month = month_of(result)
        assert not month["suggestions"]["days"] and not month["bills"]

        def look(host, width: int, where: str) -> None:
            assert (
                text_of(host, "#nothing-dated")
                == "No bills or planned purchases through Dec 31."
            ), where
            host.frame.click("#mday-2026-12-30")
            host.settle(200)
            assert host.frame.evaluate(DAY)["empty"] == (
                "Nothing is planned for this date. €196.50 is in budgets with no "
                "dates, for any day."
            ), where
            open_full(host)
            ahead = plain(text_of(host, "#coming-up"))
            assert (
                "No bills or planned purchases through Dec 31. The €196.50 isn’t "
                "tied to any day."
            ) in ahead, (where, ahead)
            assert "like “fuel every Saturday”" in ahead, (where, ahead)
            # no amount on a date ahead, in the grid or read out
            for day in month["days"]:
                if day["day_kind"] == "future":
                    label = host.frame.get_attribute(
                        f"#day-{day['date']}", "aria-label"
                    )
                    assert "€" not in label, (where, label)
                    assert (
                        host.frame.query_selector(f"#day-{day['date']} .amt .v") is None
                    )
            fits(harness, host, where)
            keep(host, f"nothing-dated-{where.replace(' ', '-')}", full=True)

        await asyncio.to_thread(
            each, harness, bridge, result, look, widths=(390, 1280), themes=("light",)
        )


# --- where the income is ----------------------------------------------------------


async def test_the_plan_says_what_of_the_income_is_in_no_budget(mcp, seed):
    """€2,900.00 a month, €411.90 of everyday budgets and €480.00 of savings,
    begun on December 22: the other €2,008.10 is named, never split, and never
    said to be in the account. 2.13.2 showed the two sums and not a word about
    the rest. How the main figure is worked out adds up to the cent."""
    harness = _harness()
    async with drawn(scenes.december, mcp, seed) as (_me, bridge, result):
        month = month_of(result)
        s = month["summary"]
        assert D(s["everyday_planned"]) + D(s["savings_set_aside"]) == D(
            s["total_planned"]
        )
        assert D(s["income_not_in_plan"]) == D("2900.00") - D(s["total_planned"])

        def look(host, width: int, where: str) -> None:
            open_full(host)
            rows = {r["name"]: r for r in rows_in(host, "#plan")}
            assert {k: v["amount"] for k, v in rows.items()} == {
                "Everyday spending": "€411.90",
                "Savings": "€480.00",
                "Not in this plan": "€2,008.10",
            }, (where, rows)
            assert sum(read(r["amount"]) for r in rows.values()) == D("2900.00")
            assert rows["Everyday spending"]["why"] == "€215.40 spent", where
            assert rows["Not in this plan"]["why"] == (
                "of the €2,900.00 a month you told MITA"
            ), where
            assert text_of(host, "#income-outside") == (
                "MITA never splits the rest of your income by itself and can’t see "
                "whether it is still in your account."
            ), where
            assert plain(text_of(host, "#plan-started")) == (
                "The plan began on Dec 22. Spending you recorded before that day "
                "still counts."
            ), where
            host.frame.click("#calc-toggle")
            host.settle(200)
            calc = calc_rows(host)
            assert calc == {
                "This month’s plan": "€891.90",
                "− Spent": "€215.40",
                "− Kept for savings": "€480.00",
                "= Left to spend": "€196.50",
                "÷ Days left, today included": "8",
                "= A day, if spread evenly": "≈ €24.56",
            }, (where, calc)
            assert "not a recommendation" in text_of(host, "#calc-guide"), where
            fits(harness, host, where)
            keep(host, f"income-{where.replace(' ', '-')}", full=True)
            accessible(host, where)

        await asyncio.to_thread(each, harness, bridge, result, look, widths=(320, 1280))


# --- the month's grid -------------------------------------------------------------


async def test_a_phone_opens_on_two_weeks_and_a_tap_shows_the_month(mcp, seed):
    """Under 560 px the card shows this week and the next; one tap unfolds the
    month and one folds it again, the button under the finger. From 560 px, in
    the open calendar and in any other month all dates are there at once."""
    harness = _harness()
    count = "() => document.querySelectorAll('.mini [data-date]').length"
    async with drawn(scenes.household, mcp, seed) as (_me, bridge, result):

        def look(host, width: int, where: str) -> None:
            button = host.frame.query_selector("#whole-month")
            # the card's own width: a chat's column is narrower than its window
            if host.frame.evaluate("() => window.innerWidth") >= 560:
                assert button is None and host.frame.evaluate(count) == 31, where
                return
            assert width < 640, where
            assert host.frame.evaluate(count) == 14, where
            days = host.frame.evaluate(
                "() => [...document.querySelectorAll('.mini [data-date]')].map(c => c.dataset.date)"
            )
            assert days == [
                (date(2026, 12, 6) + timedelta(days=n)).isoformat() for n in range(14)
            ], (where, days)
            # by keyboard: Safari gives a clicked button no focus at all
            host.frame.focus("#whole-month")
            for opened, dates in ((True, 31), (False, 14)):
                host.page.keyboard.press("Enter")
                host.settle(200)
                assert host.frame.evaluate(count) == dates, where
                assert host.frame.evaluate("() => document.activeElement.id") == (
                    "whole-month"
                ), where
                assert host.frame.get_attribute("#whole-month", "aria-expanded") == (
                    "true" if opened else "false"
                ), where
                assert host.frame.evaluate(MARKS, ".keys") == host.frame.evaluate(
                    MARKS, ".mini"
                ), where
                fits(harness, host, f"{where}, {dates} dates")
            host.frame.click("#mday-2026-12-12")
            host.settle(200)
            # a picked date stays in sight when the month folds again
            assert host.frame.evaluate(DAY)["title"].endswith("December 12"), where

        await asyncio.to_thread(
            each,
            harness,
            bridge,
            result,
            look,
            widths=(320, 430, 560, 640, 1024),
            themes=("light",),
        )


@asynccontextmanager
async def busy_first(mcp, seed):
    """December 1, as much as one date can hold: the rent is paid, groceries
    are bought, a coffee is planned, it is payday, and two budgets begin a new
    period."""
    async with scenes.newcomer(
        mcp,
        seed,
        (2026, 11, 20),
        income="4200.00",
        savings="200.00",
        currency="USD",
        tz="America/Chicago",
        country="US",
        payments="described",
        pay_frequency="twice_monthly",
        pay_days=[1, 15],
    ) as me:
        await me.bill("Rent", "1400.00", "rent", 1)
        me.on(2026, 12, 1)
        await me.budget(
            [
                ("Groceries", "480.00", ["groceries"]),
                ("Restaurants", "200.00", ["dining out"]),
                ("Coffee", "115.00", ["coffee"]),
            ],
            spending_patterns=[
                {
                    "line": "Coffee",
                    "kind": "planned",
                    "frequency": "weekdays",
                    "weekdays": scenes.WORKDAYS,
                }
            ],
        )
        await me.pay("Rent", me.today, "1400.00")
        await me.spend(me.today, "64.20", "Groceries", merchant="Kroger")
        yield me


async def test_a_busy_date_has_three_marks_and_says_everything(mcp, seed):
    """Five things on one date were five marks, wider than a phone's date (found
    by drawing the months of random people). Three stay, a paid bill and a new
    period give way, and the date's label and its day still say all five."""
    harness = _harness()
    marks = (
        "(id) => [...document.querySelectorAll('#' + id + ' .mark')]"
        ".map(m => m.className.replace(/^mark /, ''))"
    )
    async with drawn(busy_first, mcp, seed) as (_me, bridge, result):

        def look(host, width: int, where: str) -> None:
            first = "mday-2026-12-01"
            assert host.frame.evaluate(marks, first) == [
                "spent", "mplan", "mpay",
            ], where  # fmt: skip
            # with room for them, both are there: nothing is planned on a Sunday
            assert host.frame.evaluate(marks, "mday-2026-12-08") == [
                "mplan", "mper",
            ], where  # fmt: skip
            assert host.frame.evaluate(MARKS, ".keys") == host.frame.evaluate(
                MARKS, ".mini"
            ), where
            fits(harness, host, where)
            label = plain(host.frame.get_attribute(f"#{first}", "aria-label"))
            host.frame.click(f"#{first}")
            host.settle(200)
            day = host.frame.evaluate(DAY)["text"]
            held = ("rent", "groceries", "coffee", "payday")
            for words, until in ((label, "december 7"), (plain(day), "dec 7")):
                for thing in (*held, until):
                    assert thing in words.lower(), (where, thing, words)
            # the rent of that day is paid, and that is said once
            rent = {r["name"]: r for r in rows_in(host, "#inline-day")}["Rent"]
            assert (rent["amount"], rent["why"]) == (
                "$1,400.00", "Paid on Dec 1",
            ), (where, rent)  # fmt: skip
            fits(harness, host, where + ", its day")

        await asyncio.to_thread(
            each,
            harness,
            bridge,
            result,
            look,
            widths=(320, 390, 820),
            themes=("light",),
        )


async def test_spent_and_planned_are_told_apart_in_ink_and_words(mcp, seed):
    """What was spent and what is still to come are different inks in the
    grid, both readable, and each date says which it is; a future date shows
    only what is dated, to the cent."""
    harness = _harness()
    async with drawn(scenes.household, mcp, seed) as (_me, bridge, result):
        month = month_of(result)
        days = {d["date"]: d for d in month["days"]}

        def look(host, width: int, where: str) -> None:
            open_full(host)
            inks = host.frame.evaluate(INKS)
            for iso, cell in inks.items():
                day = days[iso]
                ahead = day["day_kind"] == "future" or not D(day["spent"] or 0)
                value = day["still_to_come"] if ahead else day["spent"]
                assert D(cell["value"]) == D(value), (where, iso, cell)
                label = host.frame.get_attribute(f"#day-{iso}", "aria-label")
                word = "planned" if ahead else "spent"
                assert f"{word} {said(month, value)}" in label, (where, label)
            spent = {
                c["ink"]
                for iso, c in inks.items()
                if days[iso]["day_kind"] == "past" and D(days[iso]["spent"])
            }
            planned = {
                c["ink"] for iso, c in inks.items() if days[iso]["day_kind"] == "future"
            }
            assert len(spent) == 1 and len(planned) == 1 and spent != planned, (
                where,
                spent,
                planned,
            )
            # every dated purchase and bill ahead, and nothing else
            to_come = sum(
                (
                    D(d["still_to_come"])
                    for d in month["days"]
                    if d["day_kind"] != "past"
                ),
                D(0),
            )
            dated = sum(
                (
                    D(i["amount"])
                    for d in month["suggestions"]["days"]
                    for i in d["items"]
                ),
                D(0),
            )
            bills = sum(
                (
                    D(b["outstanding"])
                    for b in month["bills"]
                    if b["date"] >= month["today"]
                ),
                D(0),
            )
            assert to_come == dated + bills, (where, to_come, dated, bills)
            fits(harness, host, where)
            accessible(host, where)

        await asyncio.to_thread(each, harness, bridge, result, look, widths=(390, 1280))


# --- one budget at a time ---------------------------------------------------------


async def test_a_filter_shows_one_budget_and_opens_its_sum(mcp, seed):
    """One budget picked: its row alone, opened, with its own dates in the
    grid and its own events; the banner says whose it is; one tap brings all
    of them back. The month's figure is not filtered: it is still the month."""
    harness = _harness()
    async with drawn(scenes.household, mcp, seed) as (_me, bridge, result):
        month = month_of(result)

        def look(host, width: int, where: str) -> None:
            open_full(host)
            set_filter(host, "Fuel")
            (row,) = suggested(host)
            assert (row["name"], row["amount"]) == ("Fuel", "$47.90"), (where, row)
            sums, words = _why(host, "my-Fuel")
            assert sums == {
                "Monthly limit": D("200.00"),
                "− Spent": D("52.10"),
                "= Left to spend": D("147.90"),
            }, (where, sums)
            assert words.count("Dated:") == 1, (where, words)
            assert page_text(host).count("Monthly limit") == 1, where
            banner = plain(text_of(host, "#filter-banner"))
            assert "Fuel" in banner and "$147.90" in banner, (where, banner)
            inks = host.frame.evaluate(INKS)
            assert {iso: D(c["value"]) for iso, c in inks.items()} == {
                "2026-12-05": D("52.10"),
                "2026-12-12": D("47.90"),
                "2026-12-19": D("50.00"),
                "2026-12-26": D("50.00"),
            }, (where, inks)
            assert text_of(host, "#money-available") == said(
                month, month["summary"]["left_to_spend"]
            ), where
            names = [r["name"] for r in rows_in(host, "#coming-up")]
            assert set(names) == {"Fuel"}, (where, names)
            fits(harness, host, where)
            keep(host, f"filter-{where.replace(' ', '-')}", full=True)
            host.frame.click("#clear-filter")
            host.settle(200)
            assert host.frame.query_selector("#filter-banner") is None, where
            assert len(suggested(host)) == 4, where
            assert len(host.frame.evaluate(INKS)) > 20, where

        await asyncio.to_thread(
            each, harness, bridge, result, look, widths=(320, 1280), themes=("dark",)
        )


# --- the turn of a month ----------------------------------------------------------


async def test_the_last_day_the_first_day_and_a_new_plan(mcp, seed):
    """December 31: what is left is for today, with no average and no days to
    come. January 1 without a plan: said, with the way to plan it, the rent
    due today above it, nothing carried over silently. Once January is saved
    from December's budgets, its first screen has the whole month, the gift
    that was for December only is gone, and nothing counts as spent. A plan
    begun on December 17 puts no zeros on the dates before it."""
    harness = _harness()

    async def one(scene, look, widths=(320, 390, 1280)) -> None:
        async with drawn(scene, mcp, seed) as (_me, bridge, result):
            month = month_of(result)
            await asyncio.to_thread(
                each,
                harness,
                bridge,
                result,
                lambda host, width, where: look(month, host, width, where),
                widths=widths,
                themes=("light",),
            )

    def last(month, host, width: int, where: str) -> None:
        assert text_of(host, "#money-available") == "€41.20", where
        hero = plain(text_of(host, ".hero"))
        assert "left to spend today, the month’s last day" in hero, (where, hero)
        text = page_text(host)
        assert "days left" not in text and "≈" not in text, (where, text)
        assert "No bills or planned purchases" not in text, (where, text)
        fits(harness, host, where)
        keep(host, f"last-day-{where.replace(' ', '-')}", full=True)
        open_full(host)
        host.frame.click("#calc-toggle")
        host.settle(150)
        assert list(calc_rows(host))[-1] == "= Left to spend", where
        assert host.frame.query_selector("#calc-guide") is None, where
        # what is coming is the next month, one tap away: no advice for days
        # that are not there any more
        coming = plain(text_of(host, "#coming-up"))
        assert "December ends today." in coming, (where, coming)
        assert "Tell MITA about a purchase" not in page_text(host), where
        fits(harness, host, where + ", open")
        host.frame.click("#see-next")
        wait_title(host, "January 2027")
        # nobody owes anything in January and nothing can be recorded there yet:
        # no "0.00", only what to do
        assert host.frame.query_selector(".hero") is None, where
        text = page_text(host)
        assert "January has no saved budget." in text, (where, text)
        assert "0.00" not in text and "this month" not in text, (where, text)
        fits(harness, host, where + ", January")

    def first(month, host, width: int, where: str) -> None:
        assert month["plan_status"] != "generated"
        text = page_text(host)
        assert "January has no saved budget." in text, (where, text)
        assert "Rent payment due today" in text, (where, text)
        assert host.frame.query_selector("#money-available") is None, where
        # nothing is recorded on the first day: the month's bills lead
        owed = sum(D(b["outstanding"]) for b in month["bills"])
        assert plain(text_of(host, ".hero")).strip().split("\n") == [
            said(month, owed),
            "in bills due in January",
            "3 payments · nothing recorded yet",
        ], (where, text_of(host, ".hero"))
        assert "Gallery tickets" not in text, (where, text)
        host.frame.click("#plan-month")
        host.settle(150)
        (asks,) = host.log()["messages"]
        assert "January 2027" in asks["content"]["text"], (where, asks)
        fits(harness, host, where)
        keep(host, f"first-day-{where.replace(' ', '-')}", full=True)
        open_full(host)
        fits(harness, host, where + ", open")

    def saved(month, host, width: int, where: str) -> None:
        s = month["summary"]
        assert text_of(host, "#money-available") == said(month, s["left_to_spend"])
        assert D(s["total_spent"]) == 0 and D(s["left_to_spend"]) == D(
            s["everyday_planned"]
        ), (where, s)
        assert "31 days left" in plain(text_of(host, ".hero")), where
        view_all(host)
        names = [r["name"] for r in suggested(host)]
        assert "Gallery tickets" not in names and "Groceries" in names, names
        assert "less to spend" not in page_text(host), where
        fits(harness, host, where)
        keep(host, f"january-{where.replace(' ', '-')}", full=True)
        open_full(host)
        fits(harness, host, where + ", open")

    def begun(month, host, width: int, where: str) -> None:
        # fuel was planned on December 5 and 12 too, before there was a plan:
        # those dates are empty, not "0.00 spent"
        open_full(host)
        before = [d for d in month["days"] if d["date"] < "2026-12-17"]
        assert [d["planned_scheduled"] for d in before].count("50.00") == 2, where
        figures = host.frame.evaluate(
            "() => [...document.querySelectorAll('.grid .cell[data-date] .amt')]"
            ".map(a => [a.closest('.cell').dataset.date.slice(8), a.textContent])"
        )
        shown = {day: text for day, text in figures if text}
        fifty = "50" if width < 560 else "50.00"
        assert shown == {"19": fifty, "26": fifty}, (where, shown)
        keep(host, f"mid-month-{where.replace(' ', '-')}", full=True)

    await one(scenes.last_day, last)
    await one(scenes.new_month, first)
    await one(scenes.january, saved)
    await one(scenes.mid_month, begun, widths=(390, 1280))


async def test_changing_the_month_keeps_each_month_to_itself(mcp, seed):
    """Next month and the one before, from the card's own data and back: a
    month with no plan has no figure "left", a past one is told as what it was,
    and today is one tap away."""
    harness = _harness()
    async with drawn(scenes.household, mcp, seed) as (_me, bridge, result):
        month = month_of(result)

        def look(host, width: int, where: str) -> None:
            open_full(host)
            host.frame.click("#next-month")
            wait_title(host, "January 2027")
            text = page_text(host)
            assert "January has no saved budget." in text, (where, text)
            assert "left to spend" not in text, (where, text)
            # the first figure is what January waits for, not "0.00 recorded"
            hero = plain(text_of(host, ".hero"))
            assert hero.startswith("$2,105.00\nin bills due in January"), (where, hero)
            assert "Bills in January" in text and "this month" not in text, where
            fits(harness, host, where + ", January")
            host.frame.click("#prev-month")
            wait_title(host, "December 2026")
            host.frame.click("#prev-month")
            wait_title(host, "November 2026")
            text = page_text(host)
            assert "MITA suggests" not in text and "Coming up" not in text, where
            fits(harness, host, where + ", November")
            host.frame.click("#this-month")
            wait_title(host, "December 2026")
            assert text_of(host, "#money-available") == said(
                month, month["summary"]["left_to_spend"]
            ), where
            assert text_of(host, "#day-detail").startswith("Wednesday, December 9")
            fits(harness, host, where)

        await asyncio.to_thread(
            each, harness, bridge, result, look, widths=(390, 1280), themes=("light",)
        )


# --- every width ------------------------------------------------------------------


@pytest.mark.parametrize("name", ("household", "christmas", "short_month"))
async def test_no_width_cuts_anything(mcp, seed, name):
    """320 to 1440 px, the card and the open calendar, all budgets and one sum
    unfolded, a date picked, the average on: nothing cut, nothing over
    anything, no sideways page. The open calendar has one column under 900 px,
    two from 900 and three from 1180."""
    harness = _harness()
    widths = (320, 360, 390, 430, 560, 640, 768, 900, 1024, 1180, 1280, 1440)
    async with drawn(scenes.SCENES[name], mcp, seed) as (me, bridge, result):
        today = me.today.isoformat()

        def look(host, width: int, where: str) -> None:
            fits(harness, host, where)
            view_all(host)
            host.frame.click("#today-suggestions button.srow")
            whole_month(host)
            host.frame.click(f"#mday-{today}")
            host.settle(150)
            fits(harness, host, where + ", unfolded")
            open_full(host)
            columns = host.frame.get_attribute(".board", "data-columns")
            assert columns == ("3" if width >= 1180 else "2" if width >= 900 else "1")
            if name != "short_month":
                host.frame.click("#calc-toggle")
                host.frame.click("#guide-toggle")
            host.settle(200)
            fits(harness, host, where + ", open")

        await asyncio.to_thread(
            each, harness, bridge, result, look, widths=widths, themes=("light",)
        )


# --- the saved image --------------------------------------------------------------


@pytest.mark.parametrize("name", ("christmas", "household"))
async def test_the_image_says_what_the_screen_says(mcp, seed, name):
    """The PNG: the same main figure, spent of planned, each budget with its one
    amount, bills with their date; its budgets add up to the figure on it. The
    average is in it only when the user had it on."""
    harness = _harness()
    async with drawn(scenes.SCENES[name], mcp, seed) as (_me, bridge, result):
        month = month_of(result)
        s = month["summary"]
        amounts = available_of(month)

        def run() -> None:
            with sync_playwright() as p:
                for engine_name in ("chromium", "webkit"):
                    engine = getattr(p, engine_name).launch()
                    try:
                        host = open_card(harness, engine, bridge, result, 390)
                        texts = [plain(f["t"]) for f in export(host)]
                        assert texts.count(said(month, s["left_to_spend"])) == 1, texts
                        for figure in ("total_spent", "total_planned"):
                            assert said(month, s[figure]) in texts, (figure, texts)
                        assert not [t for t in texts if "≈" in t], texts
                        # every date with spending on it to the cent, a rent
                        # of 1,900.00 with groceries of 67.40 too
                        paid = [read(d["spent"]) for d in month["days"] if d["spent"]]
                        for amount in (x for x in paid if x):
                            assert f"{amount:,.2f}" in texts, (amount, texts)
                        # each budget it has room for with its one amount, and
                        # how many more there are: none is left out silently
                        lines = [
                            c for c in month["categories"] if c["group"] != "set_aside"
                        ]
                        listed = [
                            c["category_label"]
                            for c in lines
                            if c["category_label"] in texts
                        ]
                        assert len(listed) == min(8, len(lines)), (listed, texts)
                        if len(lines) > 8:
                            assert f"+ {len(lines) - 8} more in MITA" in texts, texts
                        for label in listed:
                            if label in amounts:
                                left = f"{SIGN[month['currency']]}{read(amounts[label]):,.2f} left of"
                                assert [t for t in texts if t.startswith(left)], (
                                    label,
                                    texts,
                                )
                        no_console_error(host)
                        host.close()
                    finally:
                        engine.close()

        await asyncio.to_thread(run)


async def test_pilot_separates_the_plan_from_checked_cash(mcp, seed, monkeypatch):
    monkeypatch.setenv("MITA_MONEY_ON_HAND", "1")
    harness = _harness()

    @asynccontextmanager
    async def scenario(mcp, seed):
        async with scenes.newcomer(mcp, seed, (2026, 12, 22), income="3000.00") as me:
            await me.budget([("Gallery", "180", [])])
            await me.ask("update_financial_profile", next_income_date="2026-12-26")
            await me.ask(
                "set_money_on_hand",
                amount="125",
                complete=True,
                included_savings="35",
                idempotency_key=scenes.key(),
            )
            yield me

    async with drawn(scenario, mcp, seed) as (_, bridge, result):
        month = month_of(result)
        assert month["cash"]["available"] == "90.00"

        def look(host, width, where):
            hero = plain(text_of(host, ".hero"))
            assert (
                "€125.00 on hand" in hero and "€90.00 available through Dec 25" in hero
            ), (where, hero)
            assert text_of(host, "#money-available") == said(
                month, month["summary"]["left_to_spend"]
            )
            fits(harness, host, where)

        await asyncio.to_thread(
            each, harness, bridge, result, look, widths=(320, 390, 820)
        )

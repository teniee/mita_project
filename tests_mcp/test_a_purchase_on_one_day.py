"""Money for one day ahead, once: the gift for a colleague on December 28.

The single purchase scenario, with what MITA already has: a budget line
for this month only (``only_this_month``) and its day (``spending_patterns``).
No second mechanism. What was missing were the words: MITA called the day "day
28 of each month" and asked for an amount "a month".
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from tests_mcp import calendar_scenes as scenes

D = Decimal
GIFT = "Gift for a colleague"
ON_THE_28TH = {
    "line": GIFT,
    "kind": "planned",
    "frequency": "dates",
    "days_of_month": [28],
}


async def month_of(me, month: int = 12, year: int = 2026) -> dict:
    return await me.ask("get_calendar_month", year=year, month=month)


def day_of(cal: dict, iso: str) -> dict:
    return next(d for d in cal["days"] if d["date"] == iso)


def line_of(cal: dict, name: str = GIFT) -> dict:
    return next(c for c in cal["categories"] if c["category_label"] == name)


async def test_without_an_amount_mita_asks_and_saves_nothing(mcp, seed):
    async with scenes.christmas(mcp, seed) as me:
        before = await month_of(me)
        asked = await me.call(
            "preview_monthly_budget",
            budget_lines=[{"label": GIFT, "only_this_month": True}],
            spending_patterns=[ON_THE_28TH],
        )
        assert asked.is_error
        words = asked.content[0].text
        assert "is for this month only and has no amount yet" in words, words
        assert "Ask the user how much it is" in words, words
        assert "monthly" not in words, words
        assert await month_of(me) == before


async def test_said_as_a_habit_mita_asks_whether_it_is_one(mcp, seed):
    """The words alone do not say "once" or "every month": MITA asks both in
    one question, and never calls it monthly by itself."""
    async with scenes.christmas(mcp, seed) as me:
        kept = await me.ask("save_spending_patterns", patterns=[ON_THE_28TH])
        [asks] = [n for n in kept["notes"] if "Ask once" in n]
        draft = await me.ask("preview_monthly_budget")
        [item] = draft["described_not_budgeted"]
        for said in (asks, item["question"]):
            assert said.startswith(f"{GIFT} (on Dec 28) is not budgeted"), said
            assert "how much is it" in said, said
            assert "for December only or for every month" in said, said
            assert "each month" not in said, said
        # still no plan, and nothing on the date
        assert day_of(await month_of(me), "2026-12-28")["planned_scheduled"] == "0.00"


async def test_a_price_without_a_word_about_january_is_asked_about(mcp, seed):
    async with scenes.christmas(mcp, seed) as me:
        await me.ask(
            "save_spending_patterns",
            patterns=[dict(ON_THE_28TH, typical_amount="50.00")],
        )
        draft = await me.ask("preview_monthly_budget")
        [item] = draft["described_not_budgeted"]
        assert "it comes to €50.00 in December" in item["question"], item
        assert "for December only or for every month" in item["question"], item


async def agreed(me, amount: str) -> dict:
    draft = await me.ask(
        "preview_monthly_budget",
        budget_lines=[{"label": GIFT, "amount": amount, "only_this_month": True}],
        spending_patterns=[ON_THE_28TH],
    )
    await me.ask(
        "save_monthly_budget",
        draft_token=draft["draft_token"],
        **({"preliminary_confirmed": True} if draft.get("save_needs_choice") else {}),
    )
    return draft


async def test_the_gift_is_ahead_on_its_day_and_not_spent(mcp, seed):
    async with scenes.christmas(mcp, seed) as me:
        before = await month_of(me)
        draft = await agreed(me, "50.00")
        # nothing but the gift changes, and it takes money that was in no budget
        assert [c["category_label"] for c in draft["changes"]] == [GIFT]
        assert (
            D(draft["unallocated"]) == D(before["summary"]["income_not_in_plan"]) - 50
        )

        cal = await month_of(me)
        assert cal["summary"]["total_spent"] == before["summary"]["total_spent"]
        assert D(cal["summary"]["left_to_spend"]) == (
            D(before["summary"]["left_to_spend"]) + 50
        )
        gift = line_of(cal)
        assert gift["pattern"] == "only this month, on Dec 28"
        assert (gift["limit"], gift["spent"]) == ("50.00", "0.00")
        [purchase] = gift["purchases"]
        assert (purchase["date"], purchase["planned"], purchase["paid"]) == (
            "2026-12-28", "50.00", "0.00",
        )  # fmt: skip
        day = day_of(cal, "2026-12-28")
        assert day["planned_scheduled"] == "50.00"
        # its share of the €38 the month is short of, like every other budget
        assert D("0") < D(day["still_to_come"]) == D(gift["available"]) < 50
        coming = [e for e in cal["ahead"]["later"] if e["name"] == GIFT]
        assert [e["date"] for e in coming] == ["2026-12-28"]
        for other in cal["days"]:
            if other["date"] != "2026-12-28":
                assert not [
                    p for p in other["purchases"] if p["category"] == gift["category"]
                ]


async def test_a_day_that_passed_is_asked_about_never_booked(mcp, seed):
    async with scenes.christmas(mcp, seed) as me:
        await agreed(me, "50.00")
        spent = (await month_of(me))["summary"]["total_spent"]
        me.on(2026, 12, 29)
        cal = await month_of(me)
        assert cal["summary"]["total_spent"] == spent
        assert line_of(cal)["spent"] == "0.00"
        [row] = [h for h in cal["highlights"] if h["category_label"] == GIFT]
        assert row["kind"] == "not_recorded"
        assert row["question"] == (
            f"Did you buy {GIFT} on Dec 28, or is it still ahead?"
        )
        # recorded a day late: spent once, still planned for the 28th
        await me.spend(date(2026, 12, 29), "50.00", GIFT)
        cal = await month_of(me)
        assert D(cal["summary"]["total_spent"]) == D(spent) + 50
        [purchase] = line_of(cal)["purchases"]
        assert (purchase["date"], purchase["paid"]) == ("2026-12-28", "50.00")
        assert [p["date"] for p in purchase["paid_on"]] == ["2026-12-29"]
        [row] = [h for h in cal["highlights"] if h["category_label"] == GIFT]
        assert (row["amount"], row["question"]) == ("0.00", None), row


async def test_january_does_not_bring_it_back(mcp, seed):
    async with scenes.christmas(mcp, seed) as me:
        # also when the words had been saved as a habit before the answer
        await me.ask("save_spending_patterns", patterns=[ON_THE_28TH])
        await agreed(me, "50.00")
        me.on(2027, 1, 1)
        draft = await me.ask("preview_monthly_budget")
        assert [x["category_label"] for x in draft["carried_over"]["left_out"]] == [
            GIFT
        ]
        assert GIFT not in [x["category_label"] for x in draft["category_allocations"]]
        assert GIFT not in [
            x["category_label"] for x in draft["described_not_budgeted"]
        ]
        assert any(
            f"For December only, so not continued: {GIFT} €50.00" in w
            for w in draft["warnings"]
        ), draft["warnings"]
        await me.ask(
            "save_monthly_budget",
            draft_token=draft["draft_token"],
            **(
                {"preliminary_confirmed": True}
                if draft.get("save_needs_choice")
                else {}
            ),
        )
        cal = await month_of(me, 1, 2027)
        assert GIFT not in [c["category_label"] for c in cal["categories"]]
        assert day_of(cal, "2027-01-28")["planned_scheduled"] == "0.00"

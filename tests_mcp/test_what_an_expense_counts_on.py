"""Which budget an expense comes out of is never a surprise (2.14.0).

A simulated December: €27 at a museum, recorded as Entertainment,
came out of the "Art fair" budget, because that line had been saved as taking
the place of MITA's Entertainment. The rule itself is right for a name of the
same spending ("Petrol" for Fuel) and stays; what was missing is the user's
knowing consent. MITA now says it before the budget is saved, names the budget
with every such expense, shows it in the budget's details, and says how to take
the two apart.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.mcp.queries.same_spending import of_another_name
from app.services.expense_lines import line_map
from tests_mcp import calendar_scenes as scenes
from tests_mcp.calendar_scenes import key

D = Decimal

# a simulated budget, with the occasion saved in Entertainment's place
JOINED = [
    (name, amount, ["entertainment events"] if name == "Art fair" else replaces)
    for name, amount, replaces in scenes.DECEMBER_LINES
]


def person(mcp, seed):
    return scenes.newcomer(
        mcp, seed, (2026, 12, 22), income="2900.00", savings="480.00"
    )


async def line(me, name: str, month=(2026, 12)) -> dict:
    cal = await me.ask("get_calendar_month", year=month[0], month=month[1])
    return next(c for c in cal["categories"] if c["category_label"] == name)


async def left(me) -> str:
    cal = await me.ask("get_calendar_month", year=2026, month=12)
    return cal["summary"]["left_to_spend"]


def about(notes, words: str):
    return [n for n in notes if words in n]


async def test_the_preview_says_what_a_budget_of_another_name_will_take(mcp, seed):
    async with person(mcp, seed) as me:
        draft = await me.budget(JOINED)
        [said] = about(draft["warnings"], "will count on that budget")
        assert "Art fair (Entertainment); Restaurants (Dining out)" in said, said
        # "Fuel", "Groceries", "Clothing" and "Coffee" say it themselves
        for own in ("Fuel (", "Groceries (", "Clothing (", "Coffee ("):
            assert own not in said, said
        assert "replaces []" in said, said  # and the way out

        # said once: the same budgets again bring nothing new
        again = await me.ask(
            "preview_monthly_budget",
            budget_lines=[
                {"label": n, "amount": a, **({"replaces": r} if r else {})}
                for n, a, r in JOINED
            ],
        )
        assert not about(again["warnings"], "will count on that budget")


async def test_an_expense_names_the_budget_it_came_out_of(mcp, seed):
    async with person(mcp, seed) as me:
        await me.budget(JOINED)
        me.on(2026, 12, 24)
        museum = await me.ask(
            "add_transaction",
            amount="27.00",
            category="entertainment",
            merchant="Museum",
            idempotency_key=key(),
        )
        [row] = museum["transactions"]
        assert (row["category_label"], row["counts_on"], row["counts_on_label"]) == (
            "Entertainment", "my:Art fair", "Art fair",
        )  # fmt: skip
        [why] = about(museum["notes"], "counts on the user's Art fair budget")
        assert "taking the place of MITA's Entertainment" in why, why
        assert "label 'Art fair' and replaces []" in why, why

        # where the user looks: the budget says what else counts on it
        budget = await line(me, "Art fair")
        assert (budget["spent"], budget["also_counts"]) == ("27.00", ["Entertainment"])
        assert (await line(me, "Restaurants"))["also_counts"] == ["Dining out"]
        assert (await line(me, "Fuel"))["also_counts"] == []

        # the second one names the budget too, without explaining it again
        cinema = await me.ask(
            "add_transactions",
            expenses=[
                {"amount": "9.00", "category": "entertainment"},
                {"amount": "4.00", "category": "gas"},
                {"amount": "2.00", "category": "gifts"},
            ],
            idempotency_key=key(),
        )
        assert [t["counts_on"] for t in cinema["transactions"]] == [
            "my:Art fair", "my:Fuel", None,
        ]  # fmt: skip
        assert not about(cinema["notes"], "Art fair budget, which")


async def test_fuel_recorded_as_gas_needs_no_explanation(mcp, seed):
    """The useful link stays as it was: one spending under one name."""
    async with person(mcp, seed) as me:
        await me.budget(JOINED)
        out = await me.ask(
            "add_transaction", amount="20.00", category="gas", idempotency_key=key()
        )
        [row] = out["transactions"]
        assert (row["counts_on"], row["counts_on_label"]) == ("my:Fuel", "Fuel")
        assert not about(out["notes"], "taking the place of")
        fuel = await line(me, "Fuel")
        assert (fuel["spent"], fuel["available"]) == ("20.00", "30.00")


async def test_the_two_are_taken_apart_only_by_the_user(mcp, seed):
    async with person(mcp, seed) as me:
        await me.budget(JOINED)
        me.on(2026, 12, 24)
        await me.spend(date(2026, 12, 24), "27.00", "category:entertainment")
        before = await left(me)
        assert (await line(me, "Art fair"))["available"] == "73.00"

        draft = await me.ask(
            "preview_monthly_budget",
            budget_lines=[{"label": "Art fair", "replaces": []}],
        )
        [said] = about(draft["warnings"], "no longer count on that budget")
        assert "Art fair (Entertainment)" in said, said
        # a preview changes nothing yet
        assert (await line(me, "Art fair"))["spent"] == "27.00"

        await me.ask(
            "save_monthly_budget",
            draft_token=draft["draft_token"],
            **(
                {"preliminary_confirmed": True}
                if draft.get("save_needs_choice")
                else {}
            ),
        )
        assert (await line(me, "Art fair"))["spent"] == "0.00"
        apart = await line(me, "Entertainment")
        assert (apart["spent"], apart["limit"]) == ("27.00", "0.00")
        assert await left(me) == before  # the same money, said otherwise

        out = await me.ask(
            "add_transaction",
            amount="5.00",
            category="entertainment",
            idempotency_key=key(),
        )
        assert out["transactions"][0]["counts_on"] is None


async def test_an_occasion_saved_without_a_link_takes_nothing(mcp, seed):
    """What MITA now asks for: "Art fair" is not every evening out."""
    async with scenes.christmas(mcp, seed) as me:
        year = await line(me, "Art fair")
        assert (year["spent"], year["also_counts"]) == ("0.00", [])
        assert (await line(me, "Entertainment"))["spent"] == "27.00"


async def test_a_correction_says_where_the_expense_counts_now(mcp, seed):
    async with person(mcp, seed) as me:
        await me.budget(JOINED)
        row = await me.spend(date(2026, 12, 22), "12.00", "category:other")
        assert row["counts_on"] is None
        moved = await me.ask(
            "update_transaction", ref=row["ref"], category="entertainment"
        )
        assert moved["transaction"]["counts_on"] == "my:Art fair"
        assert about(moved["notes"], "counts on the user's Art fair budget")
        # another amount moves nothing: named, not explained
        cheaper = await me.ask("update_transaction", ref=row["ref"], amount="10.00")
        assert cheaper["transaction"]["counts_on"] == "my:Art fair"
        assert cheaper["notes"] == []
        onto = await me.ask("update_transaction", ref=row["ref"], budget_line="Fuel")
        assert onto["transaction"]["category"] == "my:Fuel"
        assert onto["transaction"]["counts_on"] is None  # recorded on it


async def test_a_bills_payment_counts_on_the_bill_only(mcp, seed):
    async with scenes.newcomer(
        mcp, seed, (2026, 12, 1), income="3100.00", payments="described"
    ) as me:
        await me.bill("Clinic", "40.00", "healthcare", 5)
        await me.budget([("Doctors", "60.00", ["out of pocket medical"])])
        paid = await me.pay("Clinic", date(2026, 12, 1), "40.00")
        assert paid["paid_obligation"]["name"] == "Clinic"
        assert paid["counts_on"] is None
        visit = await me.spend(date(2026, 12, 1), "15.00", "category:healthcare")
        assert visit["counts_on_label"] == "Doctors"


@pytest.mark.parametrize(
    "name, codes, unsaid",
    [
        ("my:Fuel", ["transport gas"], ()),
        ("my:Petrol", ["transport gas"], ("transport gas",)),
        ("my:Food", ["groceries", "dining out"], ()),  # the word covers both
        ("my:Food", ["groceries", "transport gas"], ("transport gas",)),
        ("my:Art fair", ["entertainment events"], ("entertainment events",)),
        ("my:entertainment", ["entertainment events"], ()),
    ],
)
def test_a_name_that_says_it_is_not_explained(name, codes, unsaid):
    assert of_another_name(name, codes) == unsaid


def test_what_counts_here_is_the_ledgers_own_rule():
    """Read from the line's side, never another list: a MITA line the month
    keeps, or that two of the user's lines claim, counts on neither."""
    stored = {
        "my:Art fair": ["entertainment events"],
        "my:Petrol": ["transport gas"],
        "my:Shop": ["groceries"],
        "my:Market": ["groceries"],
        "my:Gone": ["clothing"],
    }
    lines = {"my:Art fair", "my:Petrol", "my:Shop", "my:Market", "transport gas"}
    month = line_map(lines, stored)
    assert month.counted_here == {"my:Art fair": ("entertainment events",)}
    assert month.line_of("entertainment") == "my:Art fair"
    assert month.line_of("gas") == "transport gas"
    assert month.line_of("groceries") == "groceries"
    assert month.line_of("clothing") == "clothing"

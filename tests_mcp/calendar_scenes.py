"""Fictional people and what they did with a month, played through MITA's tools.

One place for the months the tests, the pictures and the local preview show:
the same data, dates and amounts everywhere. Nothing is written past a tool: a
scene previews and saves a budget, records expenses and lets days pass as a
person in ChatGPT would.

``december`` is the art fair example of 2026-12-25: a plan begun on December 22
with eight budgets of the user's own, an easel that cost 3.00 more than its
budget, and no regular payment at all.
"""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any, List, Sequence, Tuple

from tests_mcp.conftest import mcp_client, started, structured

WORKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday"]


def key() -> str:
    return uuid.uuid4().hex


def noon(year: int, month: int, day: int) -> datetime:
    """Noon in Sofia, morning in New York: the same local date in both."""
    return datetime(year, month, day, 13, 0, tzinfo=timezone.utc)


@dataclass
class Scene:
    """One person, and the day it is for them."""

    harness: Any
    user: Any
    token: str
    client: Any  # one open connection: a new service for each call is slow
    today: date

    async def call(self, tool: str, **args):
        return await self.client.call_tool(tool, args)

    async def ask(self, tool: str, **args) -> dict:
        result = await self.call(tool, **args)
        assert not result.is_error, (tool, args, result.content[0].text)
        return structured(result)

    def on(self, year: int, month: int, day: int) -> "Scene":
        """Another day begins for them."""
        self.today = date(year, month, day)
        self.harness.now = noon(year, month, day)
        return self

    async def budget(self, lines: Sequence[Tuple[str, str, List[str]]], **more) -> dict:
        """Preview and save: ``(name, amount, MITA's lines it stands for)``."""
        draft = await self.ask(
            "preview_monthly_budget",
            budget_lines=[
                {"label": n, "amount": a, **({"replaces": r} if r else {})}
                for n, a, r in lines
            ],
            **more,
        )
        saved = await self.ask(
            "save_monthly_budget",
            draft_token=draft["draft_token"],
            **(
                {"preliminary_confirmed": True}
                if draft.get("save_needs_choice")
                else {}
            ),
        )
        assert saved["plan_total"] == draft["plan_total"]
        return draft

    async def spend(self, day: date, amount: str, what: str, **more) -> dict:
        """``what``: a budget line of the user's, or one of MITA's categories
        when it is written as ``category:<code>``."""
        where = (
            {"category": what.split(":", 1)[1]}
            if what.startswith("category:")
            else {"budget_line": what}
        )
        out = await self.ask(
            "add_transaction",
            amount=amount,
            date=day.isoformat(),
            idempotency_key=key(),
            **where,
            **more,
        )
        return out["transactions"][0]

    async def bill(self, name: str, amount: str, category: str, day: int) -> None:
        """A regular payment, saved with its day of the month."""
        await self.ask(
            "add_recurring_expense",
            name=name,
            amount=amount,
            category=category,
            recurrence="monthly",
            day_of_month=day,
            idempotency_key=key(),
        )

    async def pay(self, name: str, day: date, amount: str) -> dict:
        """An expense recorded as the payment of that regular payment."""
        known = await self.ask("get_recurring_expenses")
        bill = next(x for x in known["scheduled_recurring"] if x["merchant"] == name)
        return await self.spend(
            day,
            amount,
            "category:" + bill["category"],
            obligation_ref=bill["obligation_ref"],
            merchant=name,
        )


@asynccontextmanager
async def newcomer(
    mcp,
    seed,
    start: Tuple[int, int, int],
    *,
    income: str,
    currency: str = "EUR",
    tz: str = "Europe/Sofia",
    country: str = "BG",
    savings: str = "0.00",
    household: int = 1,
    payments: str = "none",
    spending: str = "described",
    **profile,
):
    """Somebody who connected MITA in ChatGPT and answered its few questions."""
    user = await seed.user(
        currency=currency, tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    harness = mcp.at(noon(*start))
    token, service = harness.token(user), harness._build()
    async with started(service), mcp_client(service, token) as client:
        me = Scene(harness, user, token, client, date(*start))
        await me.ask(
            "update_financial_profile",
            monthly_net_income=income,
            currency=currency,
            timezone=tz,
            country=country,
            household_size=household,
            monthly_savings_target=savings,
            setup_answers=[
                {"topic": "regular_payments", "answer": payments},
                {"topic": "everyday_spending", "answer": spending},
            ],
            **profile,
        )
        yield me


DECEMBER_LINES = [
    ("Easel", "87.00", []),
    ("Fuel", "50.00", ["transport gas"]),
    ("Art fair", "100.00", []),
    ("Restaurants", "60.00", ["dining out"]),
    ("Groceries", "50.00", ["groceries"]),
    ("Flowers", "25.90", []),
    ("Clothing", "25.00", ["clothing"]),
    ("Coffee", "14.00", ["coffee"]),
]
# On the synthetic account Art fair took the place of MITA's Entertainment too.
LINKED_LINES = [
    (name, amount, ["entertainment events"] if name == "Art fair" else codes)
    for name, amount, codes in DECEMBER_LINES
]
DECEMBER_SPENT = [
    (22, "90.00", "Easel"),
    (22, "50.00", "Fuel"),
    (22, "18.40", "Groceries"),
    (22, "7.90", "Flowers"),
    (22, "2.30", "Coffee"),
    (23, "24.00", "Restaurants"),
    (24, "12.90", "Groceries"),
    (24, "7.90", "Flowers"),
    (24, "2.00", "Coffee"),
]


@asynccontextmanager
async def december(
    mcp,
    seed,
    spent: Sequence[Tuple[int, str, str]] = DECEMBER_SPENT,
    lines: Sequence[Tuple[str, str, List[str]]] = DECEMBER_LINES,
):
    """The art fair example, read on December 24, 2026."""
    async with newcomer(
        mcp, seed, (2026, 12, 22), income="2900.00", savings="480.00"
    ) as me:
        await me.budget(lines)
        me.on(2026, 12, 24)
        for day, amount, what in spent:
            await me.spend(date(2026, 12, day), amount, what)
        yield me


# Christmas Day, the linked budget scenario: what was planned for the 23rd and the
# 24th was paid on the 25th, and a museum evening was recorded as entertainment.
CHRISTMAS_DAYS = [
    {"line": "Easel", "kind": "planned", "frequency": "dates", "days_of_month": [23]},
    {"line": "Fuel", "kind": "planned", "frequency": "dates", "days_of_month": [24]},
]
CHRISTMAS_SPENT = [x for x in DECEMBER_SPENT if x[2] not in ("Easel", "Fuel")] + [
    (24, "27.00", "category:entertainment"),
    (25, "90.00", "Easel"),
    (25, "50.00", "Fuel"),
    (25, "4.30", "Coffee"),
]


@asynccontextmanager
async def christmas(mcp, seed, lines=DECEMBER_LINES):
    """246.70 spent of 411.90 on December 25: 165.20 left for seven days."""
    async with newcomer(
        mcp, seed, (2026, 12, 22), income="2900.00", savings="480.00"
    ) as me:
        await me.budget(lines, spending_patterns=CHRISTMAS_DAYS)
        me.on(2026, 12, 25)
        for day, amount, what in CHRISTMAS_SPENT:
            await me.spend(date(2026, 12, day), amount, what)
        yield me


# An American household that said how it buys: coffee on the way to work, fuel
# on Saturdays, groceries with no days, a gift on one date.
HOUSEHOLD_LINES = [
    ("Groceries", "600.00", ["groceries"]),
    ("Restaurants", "240.00", ["dining out"]),
    ("Fuel", "200.00", ["transport gas"]),
    ("Fun", "150.00", ["entertainment events"]),
    ("Home", "120.00", []),
]
HOUSEHOLD_DAYS = [
    {
        "line": "Fuel",
        "kind": "planned",
        "frequency": "weekdays",
        "weekdays": ["saturday"],
        "typical_amount": "50.00",
    },
    {
        "line": "Coffee",
        "kind": "planned",
        "frequency": "weekdays",
        "weekdays": WORKDAYS,
        "typical_amount": "5.00",
    },
    {
        "line": "Gallery tickets",
        "kind": "planned",
        "frequency": "dates",
        "days_of_month": [20],
    },
]
HOUSEHOLD_SPENT = [
    (1, "62.40", "Groceries", "Trader Joe's"),
    (1, "5.00", "Coffee", "Blue Bottle"),
    (2, "5.00", "Coffee", "Blue Bottle"),
    (3, "5.00", "Coffee", "Blue Bottle"),
    (4, "5.00", "Coffee", "Blue Bottle"),
    (4, "28.00", "Fun", "Cinema"),
    (5, "52.10", "Fuel", "Chevron"),
    (5, "57.90", "Restaurants", "Taqueria"),
    (6, "81.15", "Groceries", "Safeway"),
    (7, "5.00", "Coffee", "Blue Bottle"),
    (8, "5.00", "Coffee", "Blue Bottle"),
    (8, "48.20", "Restaurants", "Noodle House"),
]


@asynccontextmanager
async def household(mcp, seed, car: bool = True):
    """California, $5,200 a month paid on the 15th and the last day; the rent is
    paid, it is Wednesday, December 9. ``car``: $200 kept for the car."""
    async with newcomer(
        mcp,
        seed,
        (2026, 11, 20),
        income="5200.00",
        savings="500.00",
        currency="USD",
        tz="America/Los_Angeles",
        country="US",
        us_state="US-CA",
        household=2,
        payments="described",
        pay_frequency="twice_monthly",
        pay_days=[15, 31],
    ) as me:
        await me.bill("Rent", "1900.00", "rent", 1)
        await me.bill("Phone", "65.00", "utilities", 12)
        await me.bill("Car insurance", "140.00", "insurance", 28)
        me.on(2026, 12, 1)
        lines = [*HOUSEHOLD_LINES]
        if car:
            lines.append(("Car maintenance", "200.00", []))
        draft = await me.ask(
            "preview_monthly_budget",
            budget_lines=[
                *(
                    {"label": n, "amount": a, **({"replaces": r} if r else {})}
                    for n, a, r in lines
                ),
                {"label": "Coffee", "amount_is": "purchases", "replaces": ["coffee"]},
                {
                    "label": "Gallery tickets",
                    "amount": "80.00",
                    "only_this_month": True,
                },
            ],
            spending_patterns=HOUSEHOLD_DAYS,
        )
        await me.ask(
            "save_monthly_budget",
            draft_token=draft["draft_token"],
            **(
                {"preliminary_confirmed": True}
                if draft.get("save_needs_choice")
                else {}
            ),
        )
        await me.pay("Rent", me.today, "1900.00")
        me.on(2026, 12, 9)
        for day, amount, what, shop in HOUSEHOLD_SPENT:
            await me.spend(date(2026, 12, day), amount, what, merchant=shop)
        yield me


@asynccontextmanager
async def flat_tire(mcp, seed, repaired: bool = True):
    """The same household with nothing kept for the car: a $60 repair nobody
    planned."""
    async with household(mcp, seed, car=False) as me:
        if repaired:
            await me.spend(
                me.today, "60.00", "category:transportation", merchant="Tire shop"
            )
        yield me


@asynccontextmanager
async def new_month(mcp, seed):
    """January 1, 2027, with no plan for January yet: MITA never makes one by
    itself. The rent is due today."""
    async with household(mcp, seed) as me:
        me.on(2027, 1, 1)
        yield me


@asynccontextmanager
async def january(mcp, seed):
    """The same morning, once January is previewed from December's budgets and
    saved: the gift was for December only, and nothing is spent yet."""
    async with new_month(mcp, seed) as me:
        await me.budget([])
        yield me


@asynccontextmanager
async def mid_month(mcp, seed):
    """A first plan made on Thursday, December 17: two of the four Saturdays
    for fuel are gone, and MITA does not know whether that fuel was bought."""
    async with newcomer(
        mcp,
        seed,
        (2026, 12, 17),
        income="3900.00",
        savings="300.00",
        currency="USD",
        tz="America/New_York",
        country="US",
        us_state="US-NY",
    ) as me:
        await me.budget(
            [
                ("Groceries", "300.00", ["groceries"]),
                ("Fuel", "200.00", ["transport gas"]),
                ("Car maintenance", "200.00", []),
            ],
            spending_patterns=[HOUSEHOLD_DAYS[0]],
        )
        yield me


@asynccontextmanager
async def last_day(mcp, seed):
    """December 31 with 41.20 left of the art fair example."""
    async with december(mcp, seed) as me:
        me.on(2026, 12, 31)
        for day, amount, what in (
            (26, "18.70", "Groceries"),
            (27, "36.00", "Restaurants"),
            (29, "90.60", "Art fair"),
            (30, "10.00", "Clothing"),
        ):
            await me.spend(date(2026, 12, day), amount, what)
        yield me


@asynccontextmanager
async def short_month(mcp, seed):
    """The rent is overdue, the electricity is due today, and what is left does
    not cover them."""
    async with newcomer(
        mcp,
        seed,
        (2026, 12, 1),
        income="1500.00",
        savings="100.00",
        payments="described",
    ) as me:
        await me.bill("Rent", "650.00", "rent", 10)
        await me.bill("Electricity", "85.00", "utilities", 14)
        await me.bill("Internet", "30.00", "utilities", 18)
        await me.budget(
            [
                ("Groceries", "320.00", ["groceries"]),
                ("Transport", "90.00", ["transport public"]),
                ("Going out", "120.00", ["dining out"]),
            ]
        )
        me.on(2026, 12, 14)
        for day, amount, what in (
            (3, "96.40", "Groceries"),
            (5, "64.00", "Going out"),
            (8, "112.90", "Groceries"),
            (9, "30.00", "Transport"),
            (11, "78.00", "Going out"),
            (12, "420.00", "category:shopping"),
        ):
            await me.spend(date(2026, 12, day), amount, what)
        yield me


@asynccontextmanager
async def no_plan(mcp, seed):
    """Somebody who records expenses and has not made a budget yet."""
    async with newcomer(
        mcp, seed, (2026, 12, 8), income="2100.00", spending="described"
    ) as me:
        for day, amount, what in (
            (2, "34.20", "category:groceries"),
            (4, "6.80", "category:dining"),
            (6, "42.50", "category:dining"),
        ):
            await me.spend(date(2026, 12, day), amount, what)
        yield me


# Every month above by name, for the pictures and the preview.
SCENES = {
    "december": december,
    "christmas": christmas,
    "household": household,
    "before_tire": lambda mcp, seed: flat_tire(mcp, seed, repaired=False),
    "flat_tire": flat_tire,
    "mid_month": mid_month,
    "new_month": new_month,
    "january": january,
    "last_day": last_day,
    "short_month": short_month,
    "no_plan": no_plan,
}

"""Whatever a person does, every answer about the month agrees to the cent (2.13.2).

The owner's demand of 2026-12-23: the budget, the calendar, the history, the
summary and the tools' answers agree to the cent. The tests beside this one
play chosen cases. Here three fictional people do thirty-six things each, in an
order their seed fixes: buy, pay a bill or a part of it, correct, move and
delete an expense, describe what they buy on any schedule, change the budget,
let days pass, go over from November to December 2026. After every step

* ``look`` compares the status, the forecast, the calendar, the stored plan and
  the mobile app's figures, and what each budget can still spend with the
  suggestions, the periods, the dates and the first screen;
* the summary, the breakdown, the history, the list of expenses and the answer
  of the write itself are compared with a book the test keeps for itself: in
  total, in number and line by line;
* the plan's total and each budget's limit are the saved ones, an expense the
  budget has no line for is ``unplanned``, and no line is called an old
  budget's;
* what MITA says can be spent today is the calendar's money, never more;
* every preview holds whatever was described, asks about it or names it among
  what no money was left for.

At the end every expense is deleted, and each line holds what was saved.

MITA 2.13.1 fails all three: the first expense its budget has no line for is
called an old budget's.
"""

from __future__ import annotations

import json
import random
from calendar import monthrange
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.mcp.categories import label
from app.services.core.engine.user_budget_lines import ENGINE_BUCKETS
from tests_mcp.conftest import make_settings, mcp_client, started
from tests_mcp.test_described_spending import (
    NO_FIGURE,
    SCHEDULES,
    call,
    key,
    on,
    person,
    preview,
    save,
    where_is,
)
from tests_mcp.test_money_consistency import look
from tests_mcp.test_unplanned_spending import OLD_LAYOUT

D = Decimal
YEAR, NOVEMBER, DECEMBER = 2026, 11, 12
# {seed: (monthly income, rent, savings)}: an ordinary budget, a wide one and a
# tight one. Of thirty-two orders tried these three hold together all a month
# can bring: coffee and flights budgeted and bought, bills paid whole and in
# parts, lines overspent, taken out, asked about or left without money, fuel
# recorded as MITA's and on the user's own line, expenses changed and deleted
# in a month that is over.
PEOPLE = {
    28: ("3600.00", "1250.00", "400.00"),
    32: ("5200.00", "1400.00", "0.00"),
    18: ("1900.00", "1250.00", "300.00"),
}
# with a line of MITA's (some only in a budget that has money for it), and
# without any; fuel twice, as the one a line of the user's own may stand for
CATEGORIES = [
    "groceries",
    "dining",
    "gas",
    "gas",
    "public_transport",
    "entertainment",
    "healthcare",
    "clothing",
    "transportation",
    "travel",
    "shopping",
    "utilities",
    "subscriptions",
    "other",
]
# {a line of the user's own: MITA's line it takes the place of}
OWN_LINES = {
    "Cat food": [],
    "Fuel": ["transport gas"],
    "Piano lessons": [],
    "Tobacco": [],
}
# {a saved payment's own line in the calendar: its category everywhere else}
PAYMENTS = {"Rent": "Rent", "Netflix": "Subscriptions"}
AMOUNTS = ["0.01", "5.00", "7.77", "12.34", "33.33", "60.00", "250.00"]
PRICES = ["0.99", "4.75", "5.00", "12.30", "33.33"]


@pytest.fixture
def settings():
    return make_settings(tool_calls_per_minute=100_000)


@dataclass
class Expense:
    day: date
    amount: Decimal
    pays_a_bill: bool


@asynccontextmanager
async def one_connection(harness, token):
    """``harness.call`` over one open connection; ``harness.now`` still sets
    the day. A new service for every call would take most of the time."""
    service = harness._build()
    async with started(service), mcp_client(service, token) as client:

        async def send(_token, tool, arguments=None):
            return await client.call_tool(tool, arguments or {})

        yield SimpleNamespace(call=send)


def by_name(rows, field="total"):
    """``{the name the user reads: the money}`` of the lines that have any."""
    found = {}
    for row in rows:
        name, amount = row["category_label"], D(row[field])
        # the calendar tells two lines of one name apart: "Fuel (gas)"
        name = name.removesuffix(f" ({row['category']})")
        if row["category"].startswith("bill:"):
            name = PAYMENTS[name]
        if amount:
            found[name] = found.get(name, D(0)) + amount
    return found


class Life:
    """One person, and the book of what they really did."""

    def __init__(self, harness, m, token, user, connection, rng):
        self.harness, self.m, self.token = harness, m, token
        self.user, self.connection, self.rng = user, connection, rng
        self.today = harness.now.date()
        self.book = {}  # {ref: Expense}
        self.described = {}  # {a line they said how they buy: was a price said}
        self.saved = {}  # {month: ({line: amount}, the plan's total)}
        self.done = []

    async def say(self, tool, **arguments):
        self.done.append((self.today.isoformat(), tool, arguments))
        return await call(self.m, self.token, tool, arguments)

    def go_to(self, day):
        self.today = day
        self.harness.now = on(day.year, day.month, day.day)

    def lines(self, month):
        """The lines an expense can be recorded on by their name."""
        budget, _total = self.saved[month]
        return [x for x in budget if x.startswith("my:") or x in NO_FIGURE]

    def some_day(self):
        return self.today.replace(day=self.rng.randint(1, self.today.day))

    def write_down(self, out):
        """The write's own answer, into the book: it names the month's total."""
        for t in out.get("transactions") or [out["transaction"]]:
            self.book[t["ref"]] = Expense(
                date.fromisoformat(t["date"]),
                D(t["amount"]),
                t["paid_obligation"] is not None,
            )
        assert out["month_to_date_spent"] == self.spent(self.today.month)

    def spent(self, month):
        amounts = [e.amount for e in self.book.values() if e.day.month == month]
        return format(sum(amounts, D("0.00")), ".2f")

    # --- what a person does ---

    async def buy(self):
        own = self.lines(self.today.month)
        if own and self.rng.random() < 0.4:
            where = {"budget_line": label(self.rng.choice(own))}
        else:
            where = {"category": self.rng.choice(CATEGORIES)}
        amount, day = self.rng.choice(AMOUNTS), self.some_day()
        out = await self.say(
            "add_transaction",
            amount=amount,
            date=day.isoformat(),
            idempotency_key=key(),
            **where,
        )
        [t] = out["transactions"]
        assert (t["amount"], t["date"]) == (amount, day.isoformat())
        self.write_down(out)

    async def pay_a_bill(self):
        month = await self.say("get_calendar_month")
        unpaid = [b for b in month["bills"] if b["state"] != "paid"]
        if not unpaid:
            return await self.buy()
        bill = self.rng.choice(unpaid)
        out = await self.say(
            "add_transaction",
            amount=self.rng.choice([bill["outstanding"], "10.00"]),
            obligation_ref=bill["obligation_ref"],
            date=self.some_day().isoformat(),
            idempotency_key=key(),
        )
        self.write_down(out)

    async def correct(self):
        if not self.book:
            return await self.buy()
        ref = self.rng.choice(list(self.book))
        was = self.book[ref]
        day = self.some_day()
        changes = [{"amount": self.rng.choice(AMOUNTS)}]
        if not was.pays_a_bill:
            category = {"category": self.rng.choice(CATEGORIES)}
            changes += [category, {"date": day.isoformat()}]
            changes += [{**changes[0], **category, "date": day.isoformat()}]
            if own := self.lines(was.day.month):
                changes += [{"budget_line": label(self.rng.choice(own))}]
        self.write_down(
            await self.say("update_transaction", ref=ref, **self.rng.choice(changes))
        )
        return was.day.month

    async def delete(self):
        if not self.book:
            return await self.buy()
        ref = self.rng.choice(list(self.book))
        return await self.take_back(ref)

    async def take_back(self, ref):
        was = self.book.pop(ref)
        out = await self.say("delete_transaction", ref=ref)
        assert (out["status"], D(out["transaction"]["amount"])) == (
            "deleted",
            was.amount,
        )
        assert out["month_to_date_spent"] == self.spent(self.today.month)
        return was.day.month

    async def describe(self):
        theirs = [x for x in OWN_LINES if not OWN_LINES[x]]
        # coffee and flights twice: the two lines that could disappear
        name = self.rng.choice([*sorted(ENGINE_BUCKETS), *sorted(NO_FIGURE), *theirs])
        pattern, _purchases = self.rng.choice(list(SCHEDULES.values()))
        words = dict(pattern, line=name)
        if pattern["kind"] == "planned" and self.rng.random() < 0.6:
            words["typical_amount"] = self.rng.choice(PRICES)
        out = await self.say("save_spending_patterns", patterns=[words])
        [kept] = out["saved"]  # on their own Fuel line, when it is the fuel
        self.described[kept["category"]] = "typical_amount" in words

    async def change_the_budget(self, *, keep=True):
        month, more, gone = self.today.month, {}, set()
        own = [x for x in self.lines(month) if x.startswith("my:")]
        if self.rng.random() < 0.5:
            name = self.rng.choice([*OWN_LINES, "Fuel"])
            more["budget_lines"] = [
                {
                    "label": name,
                    "amount": self.rng.choice(["15.00", "45.00", "80.55"]),
                    "replaces": OWN_LINES[name],
                }
            ]
        elif own and self.rng.random() < 0.5:
            gone = {self.rng.choice(own)}
            more["remove_lines"] = [label(x) for x in gone]
        self.done.append((self.today.isoformat(), "preview", more))
        draft = await preview(self.m, self.token, **more)
        # what they said of MITA's Fuel counts for their own Fuel while it is there
        theirs = {x for c in draft["category_allocations"] for x in c["replaces"]}
        expected = self.described.keys() - gone - theirs
        silent = {x for x in expected if where_is(draft, x) is None}
        assert not silent, ("described, and not a word about it", silent, self.done)
        for item in draft.get("described_not_budgeted") or []:
            # a price and a purchase this month are all a line of MITA's needs
            line = item["category"]
            priced = self.described[line] and line in ENGINE_BUCKETS
            assert not (priced and item["purchases"]), (item, self.done)
        if keep:
            await self.keep(draft)
            for line in gone:
                self.described.pop(line, None)

    async def only_ask(self):
        await self.change_the_budget(keep=False)

    async def keep(self, draft):
        saved = await save(self.m, self.token, draft)
        assert saved["plan_total"] == draft["plan_total"]
        budget = {
            c["category"]: D(c["amount"])
            for c in draft["category_allocations"]
            if D(c["amount"])
        }
        self.saved[self.today.month] = (budget, draft["plan_total"])

    async def let_days_pass(self):
        later = self.today + timedelta(days=self.rng.randint(1, 4))
        if later.month == self.today.month:
            self.go_to(later)

    async def step(self):
        things = {
            self.buy: 10,
            self.pay_a_bill: 4,
            self.correct: 6,
            self.delete: 3,
            self.describe: 5,
            self.change_the_budget: 4,
            self.only_ask: 1,
            self.let_days_pass: 3,
        }
        [thing] = self.rng.choices(list(things), list(things.values()))
        # MITA tells "taken out" from "described again" by which came later
        self.harness.now += timedelta(minutes=1)
        touched = await thing()
        await self.agree(self.today.month)
        if touched and touched != self.today.month:
            await self.agree(touched)

    # --- what MITA says ---

    async def agree(self, month):
        """The month on every surface, against the book."""
        done = self.done[-6:]
        seen = await look(
            self.m,
            self.token,
            self.connection,
            self.user,
            month=month,
            today=self.today,
        )
        last = date(YEAR, month, monthrange(YEAR, month)[1])
        span = {
            "start_date": date(YEAR, month, 1).isoformat(),
            "end_date": min(self.today, last).isoformat(),
        }
        args = {"year": YEAR, "month": month}
        summary = await call(self.m, self.token, "get_financial_summary", args)
        breakdown = await call(self.m, self.token, "get_spending_breakdown", span)
        listed = await call(self.m, self.token, "list_transactions", span)
        history = await call(self.m, self.token, "get_spending_history", {"months": 2})
        assert not listed["has_more"]
        [past] = [x for x in history["months"] if x["month"] == f"{YEAR}-{month:02d}"]
        count = len([e for e in self.book.values() if e.day.month == month])
        surfaces = {
            "summary": (summary["spent_total"], summary["transaction_count"]),
            "breakdown": (breakdown["total_spent"], breakdown["transaction_count"]),
            "history": (past["total_spent"], past["transaction_count"]),
            "list": (listed["matching_total"], listed["matching_count"]),
            "calendar": (seen.summary["total_spent"], count),
        }
        assert surfaces == dict.fromkeys(surfaces, (self.spent(month), count)), done
        if month == self.today.month:
            assert (history["current_month_to_date"] or "0.00") == self.spent(month)

        # row by row, then with the calendar under the names a person reads. Not
        # by code: the history names a spending the same in all its months
        breakdown_rows, history_rows = (
            sorted((c["category_label"], c["total"], c["transaction_count"]) for c in x)
            for x in (breakdown["categories"], past["categories"])
        )
        assert breakdown_rows == history_rows, done
        lines = by_name(seen.cal["categories"], "spent")
        assert lines == by_name(breakdown["categories"]), done
        assert lines == by_name(past["categories"]), done
        assert lines == by_name(listed["transactions"], "amount"), done
        assert summary["top_categories"] == breakdown["categories"][:3], done

        budget, total = self.saved[month]
        assert (summary["planned_total"], seen.summary["total_planned"]) == (
            total,
            total,
        ), done
        assert summary["remaining_total"] == seen.summary["total_remaining"], done
        calendar, status = (
            {
                c["category"]: (c["planned"], c["spent"], c["source"])
                for c in rows
                if D(c["planned"]) or D(c["spent"])
            }
            for rows in (seen.cal["categories"], seen.status["categories"])
        )
        assert calendar == status, done

        # what the budget has no line for is called that, never an old budget
        everyday = [c for c in seen.cal["categories"] if c["group"] == "everyday"]
        kinds = {c["category"]: c["spending_type"] for c in everyday}
        assert {x for x, kind in kinds.items() if kind == "unplanned"} == {
            c["category"]
            for c in everyday
            if D(c["spent"]) and c["category"] not in budget
        }, (kinds, done)
        assert "legacy" not in kinds.values(), (kinds, done)
        # what was saved stays the limit, whatever is spent, here or elsewhere
        limits = {c["category"]: D(c["limit"]) for c in everyday if D(c["limit"])}
        assert limits == budget, done
        now = await call(self.m, self.token, "get_spending_now")
        if month == self.today.month:
            self.today_is_the_same_money(now, seen, done)
        said = json.dumps([now, seen.cal, seen.view, seen.status, seen.forecast])
        assert OLD_LAYOUT not in said, done
        return seen

    @staticmethod
    def today_is_the_same_money(now, seen, done):
        """``get_spending_now`` beside the calendar of the same month."""
        left = D(seen.summary["left_to_spend"])
        has = {c["category"]: c["available"] for c in seen.cal["categories"]}
        assert D(now["left_to_spend_this_month"]) == left, done
        assert now["spent_this_month"] == seen.summary["total_spent"], done
        for x in now["items"]:
            assert 0 <= D(x["amount"]) <= D(has[x["line"]]), (x, done)
            if x["line_left_this_month"] is not None:
                assert x["line_left_this_month"] == has[x["line"]], (x, done)
        for x in now["no_dates"]:
            assert D(x["remaining"]) <= D(has[x["line"]]), (x, done)
        offered = sum((D(x["amount"]) for x in now["items"]), D(0))
        assert D(now["available_now"]) <= offered <= max(D(0), left), done


@pytest.mark.parametrize("number", sorted(PEOPLE))
async def test_every_answer_agrees_whatever_the_person_does(
    mcp, seed, connection, number
):
    rng = random.Random(number)
    income, rent, savings = PEOPLE[number]
    harness, token, user = await person(
        mcp,
        seed,
        income=income,
        rent=rent,
        savings=savings,
        start=on(YEAR, NOVEMBER, rng.randint(1, 12)),
    )
    async with one_connection(harness, token) as m:
        me = Life(harness, m, token, user, connection, rng)
        await me.say(
            "add_recurring_expense",
            name="Netflix",
            amount="15.00",
            category="subscriptions",
            recurrence="monthly",
            day_of_month=20,
            idempotency_key=key(),
        )
        await me.keep(await preview(m, token))
        for _ in range(20):
            await me.step()

        me.go_to(date(YEAR, DECEMBER, rng.randint(1, 10)))
        await me.agree(NOVEMBER)  # an ended month reads the same
        await me.keep(await preview(m, token))
        for _ in range(16):
            await me.step()

        for ref in list(me.book):
            await me.take_back(ref)
        for month, (budget, _total) in me.saved.items():
            seen = await me.agree(month)
            assert {
                c["category"]: D(c["planned"])
                for c in seen.cal["categories"]
                if c["group"] == "everyday" and D(c["planned"])
            } == budget, month

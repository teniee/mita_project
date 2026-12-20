"""A saved payment starts on its first due date (owner decisions of
2026-11-29 on MB-1, ME-2 and ME-3, docs/chatgpt-app/month-end-2.11.0.md).

MB-1. On 29 November the acceptance's five monthly bills were saved: phone
45 on the 5th, car loan 270 on the 15th, home insurance 120 on the 20th,
laptop loan 70 on the 25th, rent 600 on the 31st. ChatGPT answered that the
first four are next due in December — yet MITA held all five in November
(1,105.00) while the calendar drew only the rent. The owner's rule: an
obligation starts with its actual first due date; a bill first due in
December never consumes November's budget and is never "overdue" in
November because its day of the month has passed. Every surface — the
budget preview, the forecast (ChatGPT's and the mobile app's), the calendar,
``get_recurring_expenses`` and payment linking — reads one rule
(``monthly_obligations.due_dates_in_month``), so they agree.

ME-3. A recurring payment's "next due date" is its next real date on or after
today, from its own rule and requested day — never the first date once that
has passed. The stored row is not rewritten.

ME-2. On a month's last day no day is left after today: the average a day for
the days ahead cannot be calculated. It is not applicable (null), never 0.00,
and what is left today is given apart.

Figures by hand (income 3,200; savings 500; seven lines, 1,115.00):
* saved on 29 November: November holds the rent only (600.00, the 30th); the
  plan is 1,115 + 600 + 500 = 2,215.00, unallocated 985.00 (before: 1,105.00
  held, 2,720.00 planned, 480.00 unallocated); left to spend 1,115.00.
* December holds all five, 1,105.00, on 5, 15, 20, 25 and 31 December.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import text

from app.services.core.engine.budget_forecast_engine import (
    DailyPlanData,
    compute_forecast,
)
from app.services.monthly_obligations import (
    APP_ORIGIN,
    CHATGPT_ORIGIN,
    UNKNOWN_ORIGIN,
    due_dates_in_month,
)
from tests_mcp.conftest import structured

D = Decimal
TZ = "Europe/Sofia"
BILLS = [
    ("Phone", 45, "utilities", 5),
    ("Car loan", 270, "transportation", 15),
    ("Home insurance", 120, "insurance", 20),
    ("Laptop loan", 70, "other", 25),
    ("Rent", 600, "rent", 31),
]
LINES = [
    {"label": "Groceries", "amount": 320},
    {"label": "Car maintenance", "amount": 200},
    {"label": "Entertainment", "amount": 100},
    {"label": "Restaurants", "amount": 100},
    {"label": "Coffee", "amount": 45},
    {"label": "Fuel", "amount": 200},
    {"label": "Clothing", "amount": 150},
]


def noon(day: int, month: int = 11, year: int = 2026) -> datetime:
    """Noon in Sofia (10:00 UTC in winter)."""
    return datetime(year, month, day, 10, 0, tzinfo=timezone.utc)


def key() -> str:
    return uuid.uuid4().hex


class Account:
    def __init__(self, mcp, user, when: datetime):
        self.mcp, self.user = mcp, user
        self.at(when)

    def at(self, when: datetime) -> "Account":
        self.m = self.mcp.at(when)
        self.token = self.m.token(self.user)
        return self

    async def raw(self, tool, args=None):
        return await self.m.call(self.token, tool, args or {})

    async def __call__(self, tool, args=None):
        result = await self.raw(tool, args)
        assert not result.is_error, (tool, result.content[0].text[:400])
        return structured(result)


async def onboarded(mcp, seed, when: datetime, bills=BILLS) -> Account:
    user = await seed.user(income="0", onboarded=False, name=None, country="ZZ")
    a = Account(mcp, user, when)
    await a(
        "update_financial_profile",
        {
            "monthly_net_income": 3200,
            "currency": "EUR",
            "timezone": TZ,
            "household_size": 1,
            "monthly_savings_target": 500,
            "setup_answers": [{"topic": "everyday_spending", "answer": "described"}],
        },
    )
    for name, amount, category, day in bills:
        await a(
            "add_recurring_expense",
            {
                "name": name,
                "amount": amount,
                "category": category,
                "recurrence": "monthly",
                "day_of_month": day,
                "idempotency_key": key(),
            },
        )
    return a


async def saved_budget(a: Account, month: str) -> dict:
    draft = await a("preview_monthly_budget", {"month": month, "budget_lines": LINES})
    saved = await a(
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    assert saved["status"] in ("saved", "replaced")
    return draft


async def refs(a: Account) -> dict:
    listed = await a("get_recurring_expenses")
    return {r["merchant"]: r for r in listed["scheduled_recurring"]}


def active(draft: dict) -> set:
    return {(f["name"], d) for f in draft["fixed_obligations"] for d in f["due_dates"]}


# --- MB-1: the first due date -------------------------------------------------


async def test_a_bill_saved_after_its_day_starts_on_its_first_date(mcp, seed):
    a = await onboarded(mcp, seed, noon(29))
    recurring = await refs(a)
    assert {m: r["due_date"] for m, r in recurring.items()} == {
        "Phone": "2026-12-05",
        "Car loan": "2026-12-15",
        "Home insurance": "2026-12-20",
        "Laptop loan": "2026-12-25",
        "Rent": "2026-11-30",
    }
    # the budget preview: November holds the rent only
    draft = await saved_budget(a, "2026-11")
    assert active(draft) == {("Rent", "2026-11-30")}
    assert draft["fixed_obligations_total"] == "600.00"
    assert draft["plan_total"] == "2215.00"
    assert draft["unallocated"] == "985.00"
    # said, never hidden: the four are saved and start in December
    assert (
        "Saved regular payments first due after 2026-11 are not in it: Phone "
        "(first due 2026-12-05), Car loan (first due 2026-12-15), Home insurance "
        "(first due 2026-12-20), Laptop loan (first due 2026-12-25)."
    ) in draft["assumptions"]
    assert not any("No regular payments" in w for w in draft["warnings"])
    # get_recurring_expenses: no November date for the four
    recurring = await refs(a)
    assert {m: r["due_this_month"] for m, r in recurring.items()} == {
        "Phone": [],
        "Car loan": [],
        "Home insurance": [],
        "Laptop loan": [],
        "Rent": [
            {
                "due_date": "2026-11-30",
                "amount": "600.00",
                "paid": "0.00",
                "outstanding": "600.00",
            }
        ],
    }
    # the forecast and the calendar hold and draw the same one bill
    forecast = await a("get_budget_forecast")
    assert forecast["commitments_reserved"] == "600.00"
    assert forecast["total_planned"] == "2215.00"
    calendar = await a("get_calendar_month", {"year": 2026, "month": 11})
    assert [(b["name"], b["date"], b["state"]) for b in calendar["bills"]] == [
        ("Rent", "2026-11-30", "upcoming")
    ]
    assert calendar["summary"]["commitments_reserved"] == "600.00"
    assert calendar["summary"]["left_to_spend"] == "1115.00"
    commitments = [
        c["category_label"]
        for c in calendar["categories"]
        if c["group"] == "commitment"
    ]
    assert commitments == ["Rent"]
    # December: all five, on their own dates
    december = await a("get_calendar_month", {"year": 2026, "month": 12})
    assert [(b["name"], b["date"]) for b in december["bills"]] == [
        ("Phone", "2026-12-05"),
        ("Car loan", "2026-12-15"),
        ("Home insurance", "2026-12-20"),
        ("Laptop loan", "2026-12-25"),
        ("Rent", "2026-12-31"),
    ]
    a.at(noon(1, 12))
    december_draft = await a(
        "preview_monthly_budget", {"month": "2026-12", "budget_lines": LINES}
    )
    assert december_draft["fixed_obligations_total"] == "1105.00"
    assert active(december_draft) == {
        ("Phone", "2026-12-05"),
        ("Car loan", "2026-12-15"),
        ("Home insurance", "2026-12-20"),
        ("Laptop loan", "2026-12-25"),
        ("Rent", "2026-12-31"),
    }


async def test_a_bill_saved_on_or_before_its_day_counts_this_month(mcp, seed):
    """Saved before its day (the 10th for the 12th) or on it (the 15th for the
    15th): this month's date is its first date."""
    before = await onboarded(
        mcp, seed, noon(10), bills=[("Internet", 30, "utilities", 12)]
    )
    on_day = await onboarded(
        mcp, seed, noon(15), bills=[("Car loan", 270, "transportation", 15)]
    )
    for a, name, due in (
        (before, "Internet", "2026-11-12"),
        (on_day, "Car loan", "2026-11-15"),
    ):
        item = (await refs(a))[name]
        assert item["due_date"] == due
        assert [d["due_date"] for d in item["due_this_month"]] == [due]
        draft = await saved_budget(a, "2026-11")
        assert active(draft) == {(name, due)}


async def test_a_weekly_bill_counts_from_its_first_weekday(mcp, seed):
    """'Every Wednesday', saved on Thursday 12 November: first due Wednesday
    18 November, so November holds the 18th and the 25th — not the 4th or
    the 11th, which came before it."""
    user = await seed.user(income="0", onboarded=False, name=None, country="ZZ")
    a = Account(mcp, user, noon(12))
    await a(
        "update_financial_profile",
        {"monthly_net_income": 3200, "currency": "EUR", "timezone": TZ},
    )
    await a(
        "add_recurring_expense",
        {
            "name": "Cleaner",
            "amount": 25,
            "category": "other",
            "recurrence": "weekly",
            "weekday": "wednesday",
            "idempotency_key": key(),
        },
    )
    item = (await refs(a))["Cleaner"]
    assert item["due_date"] == "2026-11-18"
    assert [d["due_date"] for d in item["due_this_month"]] == [
        "2026-11-18",
        "2026-11-25",
    ]


async def test_a_payment_before_the_first_date_is_never_linked_by_itself(mcp, seed):
    """On 29 November "I paid the car loan, 270", and "I already paid it on the
    15th": the car loan is first due 15 December, so neither expense may pay
    that date by itself — either may have paid a November loan MITA never
    held (independent review of MB-1: linked by default it marked 15 December
    paid while it was not). MITA refuses and asks; 15 November is refused as
    a date before the first. An explicit first date is a genuine early
    payment; within the first date's own month an early payment needs no
    date; partial payments add up on the one date."""
    a = await onboarded(mcp, seed, noon(29))
    await saved_budget(a, "2026-11")
    car = (await refs(a))["Car loan"]["obligation_ref"]
    for when in (None, "2026-11-15"):  # today, and back-dated to November
        args = {"amount": "270.00", "obligation_ref": car, "idempotency_key": key()}
        if when:
            args["date"] = when
        refused = await a.raw("add_transaction", args)
        assert refused.is_error, when
        text_ = refused.content[0].text
        assert "Car loan is first due on 2026-12-15 in MITA" in text_, text_
        assert "Ask the user" in text_ and "obligation_due_date 2026-12-15" in text_
    wrong = await a.raw(
        "add_transaction",
        {
            "amount": "270.00",
            "obligation_ref": car,
            "obligation_due_date": "2026-11-15",
            "idempotency_key": key(),
        },
    )
    assert wrong.is_error
    assert "2026-11-15 is before the first due date of Car loan (2026-12-15)" in (
        wrong.content[0].text
    )
    assert (await a("list_transactions"))["transactions"] == []  # nothing written
    first = await a(
        "add_transaction",
        {
            "amount": "100.00",
            "obligation_ref": car,
            "obligation_due_date": "2026-12-15",
            "idempotency_key": key(),
        },
    )
    assert first["transactions"][0]["paid_obligation"]["due_date"] == "2026-12-15"
    november = await a("get_budget_forecast")
    assert november["commitments_reserved"] == "600.00"  # the rent; nothing else
    a.at(noon(2, 12))  # in the first date's month: plainly an early payment
    second = await a(
        "add_transaction",
        {"amount": "170.00", "obligation_ref": car, "idempotency_key": key()},
    )
    assert second["transactions"][0]["paid_obligation"]["due_date"] == "2026-12-15"
    item = (await refs(a))["Car loan"]
    assert item["due_this_month"] == [
        {
            "due_date": "2026-12-15",
            "amount": "270.00",
            "paid": "270.00",
            "outstanding": "0.00",
        }
    ]
    december = await a("get_calendar_month", {"year": 2026, "month": 12})
    states = {b["name"]: b["state"] for b in december["bills"]}
    assert states["Car loan"] == "paid"


async def test_a_weekly_payment_before_its_first_weekday_is_never_linked(mcp, seed):
    """ "Every Wednesday", saved on Thursday 12 November (first due the 18th): a
    payment dated Wednesday the 11th is not the 18th's."""
    user = await seed.user(income="0", onboarded=False, name=None, country="ZZ")
    a = Account(mcp, user, noon(12))
    await a(
        "update_financial_profile",
        {"monthly_net_income": 3200, "currency": "EUR", "timezone": TZ},
    )
    await a(
        "add_recurring_expense",
        {
            "name": "Cleaner",
            "amount": 25,
            "category": "other",
            "recurrence": "weekly",
            "weekday": "wednesday",
            "idempotency_key": key(),
        },
    )
    cleaner = (await refs(a))["Cleaner"]["obligation_ref"]
    refused = await a.raw(
        "add_transaction",
        {
            "amount": "25.00",
            "obligation_ref": cleaner,
            "date": "2026-11-11",
            "idempotency_key": key(),
        },
    )
    assert refused.is_error
    assert "Cleaner is first due on 2026-11-18" in refused.content[0].text


async def test_a_plan_saved_under_the_old_rule_holds_only_active_bills(
    mcp, seed, connection
):
    """A November plan laid out when the four bills counted in November (the
    rule before this fix) keeps its layout — no silent rewrite. Its lines
    for dates the bills never had hold nothing (the rule for a bill no
    longer due: its money is free), so the forecast holds the rent only;
    the calendar, the recurring tool and linking agree. Saving the month
    again lays it out afresh."""
    a = await onboarded(mcp, seed, noon(2))  # every November date still ahead
    draft = await saved_budget(a, "2026-11")
    assert draft["fixed_obligations_total"] == "1105.00"
    # As if saved on 29 November under the old rule: first dates in December.
    for name, first in (
        ("Phone", date(2026, 12, 5)),
        ("Car loan", date(2026, 12, 15)),
        ("Home insurance", date(2026, 12, 20)),
        ("Laptop loan", date(2026, 12, 25)),
    ):
        await connection.execute(
            text(
                "UPDATE scheduled_expenses SET scheduled_date = :d "
                "WHERE user_id = :u AND merchant = :n"
            ),
            {"d": first, "u": a.user.id, "n": name},
        )
    a.at(noon(29))
    forecast = await a("get_budget_forecast")
    assert forecast["total_planned"] == "2720.00"  # the stored layout, unchanged
    assert forecast["commitments_reserved"] == "600.00"
    calendar = await a("get_calendar_month", {"year": 2026, "month": 11})
    assert [b["name"] for b in calendar["bills"]] == ["Rent"]
    assert calendar["summary"]["commitments_reserved"] == "600.00"
    assert {m: r["due_this_month"] for m, r in (await refs(a)).items()}["Phone"] == []
    again = await saved_budget(a, "2026-11")
    assert again["fixed_obligations_total"] == "600.00"
    assert (await a("get_budget_forecast"))["total_planned"] == "2215.00"


async def test_a_legacy_plan_holds_no_bill_before_its_first_date(mcp, seed):
    """A plan saved before bills had lines of their own (category rows): the
    car loan saved on 29 November is first due 15 December, so November's
    transport money is everyday money, not a bill held back."""
    user = await seed.user(income="3200.00", country="BG", tz=TZ, currency="EUR")
    for day in range(1, 31):
        await seed.plan(
            user,
            date(2026, 11, day),
            {"groceries": "10.00", "transportation": "9.00"},
            stale_spent="0.00",
        )
    await seed.scheduled(
        user,
        category="transportation",
        amount=D("270.00"),
        scheduled_date=date(2026, 12, 15),
        recurrence="monthly",
        day_of_month=15,
        origin=CHATGPT_ORIGIN,
        merchant="Car loan",
    )
    a = Account(mcp, user, noon(29))
    forecast = await a("get_budget_forecast")
    assert forecast["commitments_reserved"] == "0.00"
    assert forecast["total_planned"] == "570.00"


def test_the_rule_starts_every_origin_at_its_first_date():
    """``due_dates_in_month``: a payment never counts before its first date,
    whoever saved it (app, ChatGPT, unknown); the requested day is kept
    across 28-, 29-, 30- and 31-day months."""
    for origin in (APP_ORIGIN, CHATGPT_ORIGIN, UNKNOWN_ORIGIN, None):
        first = date(2026, 12, 15)
        assert due_dates_in_month(first, "monthly", 2026, 11, 15, origin) == []
        assert due_dates_in_month(first, "monthly", 2026, 12, 15, origin) == [first]
        assert due_dates_in_month(first, "monthly", 2027, 1, 15, origin) == [
            date(2027, 1, 15)
        ]
        # "the 31st", first due 30 November: every month on its last day or the 31st
        nov30 = date(2026, 11, 30)
        months = [(2026, 11), (2026, 12), (2027, 2), (2027, 4), (2028, 2)]
        assert [
            due_dates_in_month(nov30, "monthly", y, m, 31, origin) for y, m in months
        ] == [
            [date(2026, 11, 30)],
            [date(2026, 12, 31)],
            [date(2027, 2, 28)],
            [date(2027, 4, 30)],
            [date(2028, 2, 29)],
        ]
        # "the 29th" saved on 30 January 2027: first due 28 February
        feb28 = date(2027, 2, 28)
        assert due_dates_in_month(feb28, "monthly", 2027, 1, 29, origin) == []
        assert due_dates_in_month(feb28, "monthly", 2027, 2, 29, origin) == [feb28]
        assert due_dates_in_month(feb28, "monthly", 2027, 3, 29, origin) == [
            date(2027, 3, 29)
        ]
        # weekly, first due Wednesday 18 November
        weekly = due_dates_in_month(
            date(2026, 11, 18), "weekly", 2026, 11, None, origin
        )
        assert weekly == [date(2026, 11, 18), date(2026, 11, 25)]


# --- ME-3: the next due date ----------------------------------------------------


def test_the_next_due_date_is_the_next_real_one():
    from app.services.monthly_obligations import next_due_on_or_after

    nov30 = date(2026, 11, 30)  # "the 31st", first due 30 November
    cases = [
        (nov30, "monthly", 31, date(2026, 11, 29), date(2026, 11, 30)),
        (nov30, "monthly", 31, date(2026, 11, 30), date(2026, 11, 30)),
        (nov30, "monthly", 31, date(2026, 12, 1), date(2026, 12, 31)),
        (nov30, "monthly", 31, date(2027, 2, 1), date(2027, 2, 28)),
        (nov30, "monthly", 31, date(2027, 3, 1), date(2027, 3, 31)),
        (date(2026, 12, 5), "monthly", 5, date(2026, 12, 6), date(2027, 1, 5)),
        (date(2026, 12, 5), "monthly", 5, date(2026, 11, 29), date(2026, 12, 5)),
        (date(2026, 11, 18), "weekly", None, date(2026, 11, 19), date(2026, 11, 25)),
        (date(2026, 11, 25), "weekly", None, date(2026, 11, 26), date(2026, 12, 2)),
        (date(2026, 11, 3), None, None, date(2026, 11, 29), date(2026, 11, 3)),
    ]
    for first, rule, day, today, expected in cases:
        assert (
            next_due_on_or_after(first, rule, today, day, CHATGPT_ORIGIN) == expected
        ), (first, rule, day, today)


async def test_get_recurring_expenses_names_the_next_real_date(mcp, seed, connection):
    """Saved on 29 November, read on 1 and 6 December and on 1 February:
    each payment's next date moves with time, from its own rule and day —
    while the stored first date stays as it was saved."""
    a = await onboarded(mcp, seed, noon(29))
    expected = {
        noon(1, 12): {"Rent": "2026-12-31", "Phone": "2026-12-05"},
        noon(6, 12): {"Rent": "2026-12-31", "Phone": "2027-01-05"},
        noon(1, 2, 2027): {"Rent": "2027-02-28", "Phone": "2027-02-05"},
    }
    for when, dates in expected.items():
        a.at(when)
        listed = {m: r["due_date"] for m, r in (await refs(a)).items()}
        assert {m: listed[m] for m in dates} == dates, when
    stored = (
        await connection.execute(
            text(
                "SELECT merchant, scheduled_date, day_of_month FROM scheduled_expenses "
                "WHERE user_id = :u ORDER BY merchant"
            ),
            {"u": a.user.id},
        )
    ).all()
    assert {m: (d, day) for m, d, day in stored}["Rent"] == (date(2026, 11, 30), 31)


# --- ME-2: the last day of a month ----------------------------------------------


def test_the_engine_has_no_average_a_day_when_no_day_is_left():
    plans = [
        DailyPlanData(
            date=date(2026, 11, d),
            category="groceries",
            planned_amount=D("10.00"),
            spent_amount=D("0.00"),
        )
        for d in range(1, 31)
    ]
    last = compute_forecast(plans, [], 2026, 11, today=date(2026, 11, 30))
    assert last.days_remaining == 0
    assert last.safe_daily_limit is None
    assert last.left_to_spend == D("300.00")
    assert last.to_dict()["safe_daily_limit"] is None
    assert last.to_dict()["left_to_spend"] == 300.0
    eve = compute_forecast(plans, [], 2026, 11, today=date(2026, 11, 29))
    assert eve.safe_daily_limit == D("300.00") and eve.left_to_spend == D("300.00")
    past = compute_forecast(plans, [], 2026, 11, today=date(2026, 12, 1))
    assert past.safe_daily_limit is None


async def test_the_last_day_shows_what_is_left_today_never_0_a_day(mcp, seed):
    a = await onboarded(mcp, seed, noon(29))
    await saved_budget(a, "2026-11")
    a.at(noon(30))
    forecast = await a("get_budget_forecast")
    assert forecast["days_remaining"] == 0
    assert forecast["safe_daily_limit"] is None
    assert forecast["left_to_spend"] == "1115.00"
    calendar = await a("get_calendar_month", {"year": 2026, "month": 11})
    summary = calendar["summary"]
    assert summary["average_per_day"] is None
    assert summary["left_to_spend"] == "1115.00"
    # no average a day unless asked (owner brief 2026-12-20, §1); asked, the
    # flexible budgets' average for today alone is what they hold, never
    # more than what is left today
    assert summary["flexible_per_day"] is None
    asked = await a(
        "get_calendar_month", {"year": 2026, "month": 11, "include_averages": True}
    )
    assert asked["summary"]["flexible_per_day"] == "1115.00"
    assert asked["summary"]["flexible_per_day_capped"] is False
    shown = await a.raw("show_financial_calendar", {"year": 2026, "month": 11})
    assert "last day of the month" in shown.content[0].text
    assert "1115.00 left today" in shown.content[0].text


async def test_saving_a_bill_after_its_day_says_when_it_starts(mcp, seed):
    """ChatGPT's answer says what every figure does: a bill saved after its day
    is held from its first due date, not this month (MB-1)."""
    user = await seed.user(income="0", onboarded=False, name=None, country="ZZ")
    a = Account(mcp, user, noon(29))
    await a(
        "update_financial_profile",
        {"monthly_net_income": 3200, "currency": "EUR", "timezone": TZ},
    )
    notes = {}
    for name, day in (("Phone", 5), ("Rent", 31)):
        saved = await a(
            "add_recurring_expense",
            {
                "name": name,
                "amount": 45,
                "category": "utilities",
                "recurrence": "monthly",
                "day_of_month": day,
                "idempotency_key": key(),
            },
        )
        notes[name] = saved["notes"]
    assert (
        "Its day this month has passed: MITA counts it from its first due date, "
        "2026-12-05, and holds nothing of it this month."
    ) in notes["Phone"]
    assert not any("has passed" in n for n in notes["Rent"])  # due 30 Nov

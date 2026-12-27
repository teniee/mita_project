"""What a US person actually said about spending, end to end (owner brief
2026-12-20, §3). Each case SENDS what the person said — a count a month, named
days, nothing, a monthly limit only — and checks what MITA stored, then the
dates or periods it gives the line: one or the other, never both for the same
money; a stated count is never passed off as days the user named; the dates
MITA proposed are labelled as its own.

Fictional household: California, USD, Los Angeles time, $5,200 a month after
tax, $500 savings, one person, no regular payments, a Fuel line of $200 the
user set (it replaces MITA's fuel line). December 2026 begins on a Tuesday:
its Saturdays are the 5th, 12th, 19th and 26th.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import text

from tests_mcp.conftest import structured

D = Decimal
NOV_10 = datetime(2026, 11, 10, 18, 0, tzinfo=timezone.utc)
PROFILE = {
    "monthly_net_income": "5200.00",
    "currency": "USD",
    "timezone": "America/Los_Angeles",
    "household_size": 1,
    "monthly_savings_target": "500.00",
    "country": "US",
    "us_state": "US-CA",
    "household_gross_annual_income": "78000",
}
FUEL = {"label": "Fuel", "amount": "200.00", "replaces": ["transport gas"]}
WEEKS = [
    ("2026-12-01", "2026-12-07"),
    ("2026-12-08", "2026-12-14"),
    ("2026-12-15", "2026-12-21"),
    ("2026-12-22", "2026-12-31"),
]


def dec(day: int) -> datetime:
    return datetime(2026, 12, day, 18, 0, tzinfo=timezone.utc)  # 10:00 in LA


def key() -> str:
    return str(uuid.uuid4())


async def call(m, token, tool, arguments=None):
    result = await m.call(token, tool, arguments or {})
    assert not result.is_error, result.content[0].text
    return structured(result)


async def person(mcp, seed, **profile):
    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    m = mcp.at(NOV_10)
    token = m.token(user)
    await call(m, token, "update_financial_profile", {**PROFILE, **profile})
    await call(
        m,
        token,
        "update_financial_profile",
        {
            "setup_answers": [
                {"topic": "regular_payments", "answer": "none"},
                {"topic": "everyday_spending", "answer": "described"},
            ]
        },
    )
    return user


async def saved(mcp, seed, user, day, pattern=None, lines=(FUEL,)):
    """December previewed and saved on ``day`` with the user's words."""
    m = mcp.at(dec(day))
    token = m.token(user)
    arguments = {"budget_lines": [dict(line) for line in lines]}
    if pattern is not None:
        arguments["spending_patterns"] = [dict(pattern, line="Fuel")]
    draft = await call(m, token, "preview_monthly_budget", arguments)
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})
    return m, token, draft


def fuel_of(payload) -> dict:
    found = [
        line
        for line in payload.get("category_allocations") or payload["categories"]
        if line["category"] == "my:Fuel"
    ]
    assert len(found) == 1, found
    return found[0]


def periods(month, line="my:Fuel"):
    return [
        w for w in (month["windows"] or {"items": []})["items"] if w["line"] == line
    ]


def suggested(month, line="my:Fuel"):
    return [
        (d["date"], i["amount"], i["source"])
        for d in month["suggestions"]["days"]
        for i in d["items"]
        if i["category"] == line
    ]


async def stored_pattern(connection, user):
    row = (
        await connection.execute(
            text(
                "SELECT kind, frequency, weekdays, days_of_month, times_per_month, "
                "source FROM spending_patterns WHERE user_id = :u AND "
                "line_key = 'my:Fuel'"
            ),
            {"u": user.id},
        )
    ).one()
    return (
        row.kind,
        row.frequency,
        list(row.weekdays or []),
        list(row.days_of_month or []),
        row.times_per_month,
        row.source,
    )


# --- a count a month, named days, nothing said, a limit only --------------------

COUNTS = {
    2: [("2026-12-08", "100.00"), ("2026-12-24", "100.00")],
    4: [
        ("2026-12-04", "50.00"),
        ("2026-12-12", "50.00"),
        ("2026-12-20", "50.00"),
        ("2026-12-28", "50.00"),
    ],
    6: [
        ("2026-12-03", "33.34"),
        ("2026-12-08", "33.34"),
        ("2026-12-13", "33.33"),
        ("2026-12-19", "33.33"),
        ("2026-12-24", "33.33"),
        ("2026-12-29", "33.33"),
    ],
}


@pytest.mark.parametrize("times", [2, 4, 6])
async def test_a_count_a_month_gets_dates_mita_proposes(mcp, seed, connection, times):
    """ "I fill up {times} times a month": MITA stores the count — no day the
    user did not name — and proposes that many dates, labelled as its own,
    the $200 split exactly over them; no periods for the same money."""
    user = await person(mcp, seed)
    pattern = {"kind": "planned", "frequency": "times_per_month"}
    pattern["times_per_month"] = times
    m, token, draft = await saved(mcp, seed, user, 1, pattern)
    assert await stored_pattern(connection, user) == (
        "planned",
        "times_per_month",
        [],
        [],
        times,
        "user_confirmed",
    )
    line = fuel_of(draft)
    assert (line["spending_type"], line["pattern"], line["purchase_dates_stated"]) == (
        "planned",
        f"{times} times a month (dates proposed by MITA)",
        False,
    )
    assert [(p["date"], p["amount"], p["proposed"]) for p in line["purchases"]] == [
        (day, amount, True) for day, amount in COUNTS[times]
    ]
    assert sum(D(p["amount"]) for p in line["purchases"]) == D("200.00")
    month = await call(m, token, "get_calendar_month")
    assert periods(month) == []  # dated: never periods as well
    assert suggested(month) == [
        (day, amount, "proposed") for day, amount in COUNTS[times]
    ]
    assert "my:Fuel" not in month["windows"]["limit_only"]
    # what the model reads says whose dates they are
    shown = (await m.call(token, "show_financial_calendar", {})).content[0].text
    assert "for Fuel through" not in shown
    assert "on a day you named" not in shown


async def test_named_saturdays_are_the_users_days(mcp, seed, connection):
    user = await person(mcp, seed)
    pattern = {"kind": "planned", "frequency": "weekly", "weekdays": ["saturday"]}
    m, token, draft = await saved(mcp, seed, user, 1, pattern)
    assert await stored_pattern(connection, user) == (
        "planned",
        "weekly",
        [5],
        [],
        None,
        "user_confirmed",
    )
    line = fuel_of(draft)
    assert (line["pattern"], line["purchase_dates_stated"]) == ("every Saturday", True)
    saturdays = ["2026-12-05", "2026-12-12", "2026-12-19", "2026-12-26"]
    assert [(p["date"], p["amount"], p["proposed"]) for p in line["purchases"]] == [
        (day, "50.00", False) for day in saturdays
    ]
    month = await call(m, token, "get_calendar_month")
    assert periods(month) == []
    assert suggested(month) == [(day, "50.00", "stated") for day in saturdays]


async def test_nothing_said_gets_periods_mita_proposes(mcp, seed, connection):
    user = await person(mcp, seed)
    m, token, draft = await saved(mcp, seed, user, 1)
    assert (
        await connection.execute(
            text("SELECT count(*) FROM spending_patterns WHERE user_id = :u"),
            {"u": user.id},
        )
    ).scalar() == 0  # nothing said, nothing stored
    line = fuel_of(draft)
    assert (line["spending_type"], line["purchases"], line["per_day"]) == (
        "flexible",
        [],
        None,
    )
    month = await call(m, token, "get_calendar_month")
    assert suggested(month) == []  # no date for it
    assert [
        (w["local_start"], w["local_end"], w["original_allocation"], w["source"])
        for w in periods(month)
    ] == [(a, b, "50.00", "mita_proposal") for a, b in WEEKS]
    now = await call(m, token, "get_spending_now")
    assert (
        "MITA suggests $50.00 for Fuel through Dec 7. Your monthly Fuel limit is $200.00."
        in now["say"]
    )


async def test_a_monthly_limit_only_has_no_dates_and_no_periods(mcp, seed):
    user = await person(mcp, seed)
    m, token, _draft = await saved(mcp, seed, user, 1)
    await call(
        m, token, "set_spending_windows", {"line": "Fuel", "decision": "limit_only"}
    )
    month = await call(m, token, "get_calendar_month")
    assert periods(month) == [] and suggested(month) == []
    assert month["windows"]["limit_only"] == ["my:Fuel"]
    now = await call(m, token, "get_spending_now")
    assert (
        "Fuel: a monthly limit with no dates, as you chose — $200.00 left this "
        "month." in now["say"]
    )
    assert [(x["line"], x["remaining"], x["reason"]) for x in now["no_dates"]] == [
        ("my:Fuel", "200.00", "limit_only")
    ]


# --- a count said mid-month: the whole month or that many more? ----------------


async def test_four_times_a_month_said_on_the_18th_is_asked_once(mcp, seed):
    """Saved on Dec 18, "four times a month" could mean the whole month (two
    of MITA's dates have passed) or four more. Before the save the preview
    asks; after it the calendar holds the passed dates' $100 — never moved
    onto the dates ahead by itself — and asks once. Recording the earlier
    purchases answers it; so does saving the days still ahead."""
    user = await person(mcp, seed)
    pattern = {"kind": "planned", "frequency": "times_per_month", "times_per_month": 4}
    m, token, draft = await saved(mcp, seed, user, 18, pattern)
    asked = [w for w in draft["warnings"] if w.startswith("Fuel: 2 of its 4")]
    assert asked == [
        "Fuel: 2 of its 4 purchase dates this month (Dec 4 and Dec 12) are before "
        "today, when this plan would begin: dates MITA proposed, not purchases. "
        "Ask once before saving: were those "
        "purchases made (record them), or are all of them still ahead (agree the "
        "days ahead and preview again with them as the user's days)? MITA never "
        "moves their money onto the dates ahead by itself."
    ]
    month = await call(m, token, "get_calendar_month")
    assert suggested(month) == [
        ("2026-12-20", "50.00", "proposed"),
        ("2026-12-28", "50.00", "proposed"),
    ]
    [held] = [x for x in month["suggestions"]["lines"] if x["category"] == "my:Fuel"]
    assert (held["held"], held["held_reason"], held["remaining"]) == (
        "100.00",
        "before_plan_start",
        "200.00",
    )
    question = (
        "Fuel: this month's plan began on Dec 18, after 2 of its 4 purchase dates "
        "(Dec 4 and Dec 12). MITA does not know whether those purchases were "
        "made, so $100.00 is held for them and never moved onto the dates ahead "
        "by MITA. Ask once: if they were made, record them; if not, agree which "
        "days are still ahead and save them as the user's days."
    )
    now = await call(m, token, "get_spending_now")
    assert question in now["question"] and question in now["say"]
    assert periods(month) == []  # dated: never periods as well

    # they were made: recorded, the question is gone, $100 left for two dates
    for day in ("2026-12-04", "2026-12-12"):
        await call(
            m,
            token,
            "add_transaction",
            {
                "amount": "50.00",
                "budget_line": "Fuel",
                "date": day,
                "idempotency_key": key(),
            },
        )
    month = await call(m, token, "get_calendar_month")
    assert suggested(month) == [
        ("2026-12-20", "50.00", "proposed"),
        ("2026-12-28", "50.00", "proposed"),
    ]
    [line] = [x for x in month["suggestions"]["lines"] if x["category"] == "my:Fuel"]
    assert (line["held"], line["held_reason"], line["remaining"]) == (
        "0.00",
        None,
        "100.00",
    )
    now = await call(m, token, "get_spending_now")
    assert "plan began on Dec 18, after" not in (now["question"] or "")


async def test_one_date_before_the_plan_is_asked_about_in_the_singular(mcp, seed):
    """Twice a month said on the 18th: one of MITA's two dates (the 8th) has
    passed — one purchase, said as one."""
    user = await person(mcp, seed)
    pattern = {"kind": "planned", "frequency": "times_per_month", "times_per_month": 2}
    m, token, draft = await saved(mcp, seed, user, 18, pattern)
    assert [w for w in draft["warnings"] if w.startswith("Fuel: 1 of its 2")] == [
        "Fuel: 1 of its 2 purchase dates this month (Dec 8) is before today, when "
        "this plan would begin: a date MITA proposed, not a purchase. "
        "Ask once before saving: was that purchase made "
        "(record it), or are all of them still ahead (agree the days ahead and "
        "preview again with them as the user's days)? MITA never moves its money "
        "onto the dates ahead by itself."
    ]
    month = await call(m, token, "get_calendar_month")
    assert suggested(month) == [("2026-12-24", "100.00", "proposed")]
    now = await call(m, token, "get_spending_now")
    assert (
        "Fuel: this month's plan began on Dec 18, after 1 of its 2 purchase dates "
        "(Dec 8). MITA does not know whether that purchase was made, so $100.00 "
        "is held for it and never moved onto the dates ahead by MITA. Ask once: "
        "if it was made, record it; if not, agree which days are still ahead and "
        "save them as the user's days."
    ) in now["question"]


async def test_four_more_from_the_18th_are_the_users_days(mcp, seed):
    """The other answer: four purchases still ahead. The user agrees the
    days; saved as their days, the line has no date before the plan began,
    so nothing is held and nothing is asked."""
    user = await person(mcp, seed)
    m, token, _draft = await saved(
        mcp,
        seed,
        user,
        18,
        {"kind": "planned", "frequency": "dates", "days_of_month": [19, 23, 27, 31]},
    )
    month = await call(m, token, "get_calendar_month")
    assert suggested(month) == [
        (f"2026-12-{day}", "50.00", "stated") for day in (19, 23, 27, 31)
    ]
    [line] = [x for x in month["suggestions"]["lines"] if x["category"] == "my:Fuel"]
    assert (line["held"], line["held_reason"]) == ("0.00", None)
    now = await call(m, token, "get_spending_now")
    assert "plan began on Dec 18, after" not in (now["question"] or "")


# --- the user's own split, an expense, its change and its deletion -------------


async def test_a_custom_40_65_45_50_split_and_a_42_expense(mcp, seed):
    """$40 / $65 / $45 / $50 kept exactly. A $42 expense on Dec 3 leaves $158
    for the month ($2 beyond the first period comes out of the next one);
    changed to $45, $155; deleted, $200 and the split as the user set it.
    Every surface says the same: the current period, the monthly remainder,
    the forecast, the summary and the component's month."""
    user = await person(mcp, seed)
    m, token, _draft = await saved(mcp, seed, user, 1)
    own = [
        {"start": a, "end": b, "amount": amount}
        for (a, b), amount in zip(WEEKS, ("40.00", "65.00", "45.00", "50.00"))
    ]
    await call(
        m,
        token,
        "set_spending_windows",
        {"line": "Fuel", "decision": "change", "windows": own},
    )
    m = mcp.at(dec(3))
    token = m.token(user)

    async def surfaces():
        month = await call(m, token, "get_calendar_month")
        shown = await m.call(token, "show_financial_calendar", {})
        component = shown.meta["mita/calendar"]["month"]
        assert component["windows"] == month["windows"]  # what is drawn
        forecast = await call(m, token, "get_budget_forecast")
        now = await call(m, token, "get_spending_now")
        [fuel] = [c for c in month["categories"] if c["category"] == "my:Fuel"]
        assert month["summary"]["left_to_spend"] == forecast["left_to_spend"]
        assert now["left_to_spend_this_month"] == forecast["left_to_spend"]
        [current] = [i for i in now["items"] if i["line"] == "my:Fuel"]
        assert current["line_left_this_month"] == fuel["remaining"]
        return (
            [w["remaining"] for w in periods(month)],
            fuel["remaining"],
            current["amount"],
            D(forecast["left_to_spend"]),
        )

    before = await surfaces()
    assert before[:3] == (["40.00", "65.00", "45.00", "50.00"], "200.00", "40.00")
    added = await call(
        m,
        token,
        "add_transaction",
        {
            "amount": "42.00",
            "budget_line": "Fuel",
            "date": "2026-12-03",
            "idempotency_key": key(),
        },
    )
    ref = added["transactions"][0]["ref"]
    after = await surfaces()
    # the $2 beyond the first period comes out of the open periods in
    # proportion to what they hold (65 : 45 : 50, to the cent by largest
    # remainder: 0.81 + 0.56 + 0.63) — the engine's rule, pinned in
    # test_spending_windows.test_overspending_comes_out_of_held_money_then_open_windows
    assert after[:3] == (["0.00", "64.19", "44.44", "49.37"], "158.00", "0.00")
    assert before[3] - after[3] == D("42.00")

    await call(m, token, "update_transaction", {"ref": ref, "amount": "45.00"})
    changed = await surfaces()
    # $5 beyond: 2.03 + 1.41 + 1.56
    assert changed[:3] == (["0.00", "62.97", "43.59", "48.44"], "155.00", "0.00")
    assert before[3] - changed[3] == D("45.00")

    await call(m, token, "delete_transaction", {"ref": ref})
    assert await surfaces() == before


async def test_199_99_is_split_to_the_cent(mcp, seed):
    user = await person(mcp, seed)
    line = dict(FUEL, amount="199.99")
    m, token, _draft = await saved(mcp, seed, user, 1, lines=(line,))
    month = await call(m, token, "get_calendar_month")
    found = [w["original_allocation"] for w in periods(month)]
    assert found == ["50.00", "50.00", "50.00", "49.99"]
    assert sum(D(x) for x in found) == D("199.99")


# --- earlier spending, cash, paydays, bills and savings ------------------------


async def test_spending_before_the_plan_began_counts_and_is_not_asked_again(mcp, seed):
    user = await person(mcp, seed)
    m = mcp.at(dec(10))
    token = m.token(user)
    await call(
        m,
        token,
        "add_transaction",
        {
            "amount": "30.00",
            "category": "gas",
            "date": "2026-12-10",
            "idempotency_key": key(),
        },
    )
    m, token, _draft = await saved(mcp, seed, user, 18)
    month = await call(m, token, "get_calendar_month")
    fuel = periods(month)
    assert [(w["local_start"], w["local_end"]) for w in fuel] == [
        ("2026-12-18", "2026-12-24"),
        ("2026-12-25", "2026-12-31"),
    ]
    # $30 recorded on the 10th counts: $170 left, in the open periods
    assert sum(D(w["remaining"]) for w in fuel) == D("170.00")
    [line] = [x for x in month["windows"]["lines"] if x["line"] == "my:Fuel"]
    assert line["spent_before_start"] == "30.00"
    assert month["windows"]["earlier_spending_question"] is None


async def test_no_bank_balance_and_no_paycheck_counted_before_it_arrives(mcp, seed):
    user = await person(mcp, seed, pay_frequency="twice_monthly", pay_days=[1, 15])
    m, token, _draft = await saved(mcp, seed, user, 3)
    now = await call(m, token, "get_spending_now")
    assert now["balance_known"] is False
    assert "MITA does not see a bank balance" in now["basis"]
    # what is available is the plan's money, never income or a balance
    assert D(now["available_now"]) == sum(D(i["amount"]) for i in now["items"])
    assert "paycheck" not in " ".join(now["say"]).lower()
    forecast = await call(m, token, "get_budget_forecast")
    assert now["left_to_spend_this_month"] == forecast["left_to_spend"]


async def test_paid_twice_a_month_a_period_per_paycheck(mcp, seed):
    """Dining out a few times a month, paid on the 1st and the 15th: one
    period per paycheck, each until the next payday (the first from the day
    the plan began, the 3rd); the 14th is in the first, the 15th starts the
    second."""
    user = await person(mcp, seed, pay_frequency="twice_monthly", pay_days=[1, 15])
    dining = {"label": "Dining out", "amount": "120.00", "replaces": ["dining out"]}
    m, token, _draft = await saved(mcp, seed, user, 3, lines=(FUEL, dining))
    month = await call(m, token, "get_calendar_month")
    out = periods(month, "my:Dining out")
    assert [
        (
            w["local_start"],
            w["local_end"],
            w["original_allocation"],
            w["rationale_code"],
        )
        for w in out
    ] == [
        ("2026-12-03", "2026-12-14", "60.00", "until_next_payday"),
        ("2026-12-15", "2026-12-31", "60.00", "until_next_payday"),
    ]
    for day, expected in ((14, "2026-12-14"), (15, "2026-12-31")):
        at = mcp.at(dec(day))
        now = await call(at, at.token(user), "get_spending_now")
        [item] = [i for i in now["items"] if i["line"] == "my:Dining out"]
        assert item["until"] == expected


async def test_paid_weekly_spending_kind_decides(mcp, seed):
    """Weekly pay has no day of the month: the kind of spending decides, as
    for anyone with no paydays — Fuel in weekly periods (a labelled
    fallback, never presented as the user's)."""
    user = await person(mcp, seed, pay_frequency="weekly")
    m, token, _draft = await saved(mcp, seed, user, 1)
    month = await call(m, token, "get_calendar_month")
    assert [
        (w["local_start"], w["local_end"], w["source"], w["rationale_code"])
        for w in periods(month)
    ] == [(a, b, "mita_proposal", "weekly_staple") for a, b in WEEKS]


async def test_bills_and_savings_come_first(mcp, seed):
    """A $4,300 rent due on the 20th and $500 of savings leave the $400 of
    the user's lines; $150 spent on something no line holds leaves $250 safe
    to spend. The periods hold only that, say why, and never the rent's or
    the savings' money."""
    user = await person(mcp, seed)
    early = mcp.at(dec(1))
    await call(
        early,
        early.token(user),
        "add_recurring_expense",
        {
            "name": "Rent",
            "amount": "4300.00",
            "category": "rent",
            "recurrence": "monthly",
            "day_of_month": 20,
            "idempotency_key": key(),
        },
    )
    # a payment saved after "none": the topic is partly known until the user
    # says the rent is all (§2) — they do
    await call(
        early,
        early.token(user),
        "update_financial_profile",
        {"setup_answers": [{"topic": "regular_payments", "answer": "described"}]},
    )
    groceries = {"label": "Groceries", "amount": "200.00", "replaces": ["groceries"]}
    m, token, _draft = await saved(mcp, seed, user, 1, lines=(FUEL, groceries))
    await call(
        m,
        token,
        "add_transaction",
        {
            "amount": "150.00",
            "category": "entertainment",
            "date": "2026-12-01",
            "idempotency_key": key(),
        },
    )
    forecast = await call(m, token, "get_budget_forecast")
    assert (forecast["commitments_reserved"], forecast["savings_set_aside"]) == (
        "4300.00",
        "500.00",
    )
    assert forecast["left_to_spend"] == "250.00"
    month = await call(m, token, "get_calendar_month")
    in_periods = sum(
        (D(x["available_in_windows"]) for x in month["windows"]["lines"]), D("0")
    )
    withheld = sum((D(x["withheld"]) for x in month["windows"]["lines"]), D("0"))
    assert in_periods <= D("250.00") and withheld > 0
    now = await call(m, token, "get_spending_now")
    assert D(now["available_now"]) <= D("250.00")
    # the entertainment nobody budgeted is what took it, not the rent or the
    # savings, which the plan holds in full: the reason names it, once
    reasons = [s for s in now["say"] if "less to spend" in s]
    assert reasons == [month["summary"]["used_elsewhere_say"]], now["say"]
    assert [c["code"] for c in month["summary"]["used_elsewhere_because"]] == [
        "no_budget"
    ]
    assert "Entertainment ($150.00) was in no budget" in reasons[0]


# --- the engine's rule for dates before the plan began ---------------------------


def test_the_engine_holds_dates_before_the_plan_and_keeps_them_under_a_cap():
    """Pure ``spending_rhythm``: Saturdays 5/12/19/26 at $50, the plan begun
    on the 18th, nothing recorded before it — $100 held, $50 on each date
    ahead, conserved to the cent. Recorded spending before the start lifts
    the hold. Under a cap the held share keeps its reason. Whatever the dates
    that passed did not use never makes a Saturday ahead dearer than $50."""
    from datetime import date

    from app.services.core.engine import spending_rhythm as rhythm

    saturdays = tuple(date(2026, 12, d) for d in (5, 12, 19, 26))
    stored = tuple((d, D("50.00")) for d in saturdays)
    item = rhythm.LineInput(
        "my:Fuel",
        D("200.00"),
        D("0.00"),
        purchase_dates=saturdays,
        purchase_amounts=stored,
        started=date(2026, 12, 18),
    )
    found = rhythm.line_suggestions(item, 2026, 12, date(2026, 12, 18))
    assert [(o.day.day, o.amount) for o in found.opportunities] == [
        (19, D("50.00")),
        (26, D("50.00")),
    ]
    assert (found.held, found.held_reason) == (D("100.00"), "before_plan_start")
    assert sum((o.amount for o in found.opportunities), found.held) == D("200.00")
    # recorded before the start: the user answered — nothing to ask about; the
    # $50 the other date before it did not use is on no date
    spent = rhythm.LineInput(
        "my:Fuel",
        D("200.00"),
        D("50.00"),
        purchase_dates=saturdays,
        purchase_amounts=stored,
        started=date(2026, 12, 18),
        spent_before_start=D("50.00"),
    )
    found = rhythm.line_suggestions(spent, 2026, 12, date(2026, 12, 18))
    assert (found.held, found.held_reason) == (D("50.00"), "not_used")
    assert [o.amount for o in found.opportunities] == [D("50.00"), D("50.00")]
    # a plan from the 1st (no start), two Saturdays passed with nothing
    # recorded: until 2.13.2 the two ahead became $100 each
    from_first = rhythm.line_suggestions(
        rhythm.LineInput(
            "my:Fuel",
            D("200.00"),
            D("0.00"),
            purchase_dates=saturdays,
            purchase_amounts=stored,
        ),
        2026,
        12,
        date(2026, 12, 18),
    )
    assert (from_first.held, from_first.held_reason) == (D("100.00"), "not_used")
    assert [o.amount for o in from_first.opportunities] == [D("50.00"), D("50.00")]
    # only $120 safe to spend: the held share keeps its reason, to the cent
    capped = rhythm.month_suggestions([item], 2026, 12, date(2026, 12, 18), D("120.00"))
    [line] = capped.lines
    assert line.held_reason == "before_plan_start"
    assert sum((o.amount for o in line.opportunities), line.held) == D("120.00")
    assert (line.held, line.withheld) == (D("60.00"), D("80.00"))

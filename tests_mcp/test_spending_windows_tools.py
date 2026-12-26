"""Spending windows through the real tools (owner brief 2026-12-18, §7.6-§7.8;
evidence C1-C6). The engine's figures are pinned in
``test_spending_windows.py``; this file drives the same figures through
``get_calendar_month``, ``get_spending_now`` and ``set_spending_windows`` on a
fictional account: €2,500 a month after tax, two people, €400 savings, Sofia,
no regular payments, a Fuel line of €200 and a Groceries line of €400 the
user set, nothing said about how often they buy either.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import text

from tests_mcp.conftest import structured

D = Decimal
NOV_10 = datetime(2026, 11, 10, 10, 0, tzinfo=timezone.utc)
SOFIA = "Europe/Sofia"
PROFILE = {
    "monthly_net_income": "2500.00",
    "currency": "EUR",
    "timezone": SOFIA,
    "household_size": 2,
    "monthly_savings_target": "400.00",
}
WEEKS = [
    ("2026-12-01", "2026-12-07"),
    ("2026-12-08", "2026-12-14"),
    ("2026-12-15", "2026-12-21"),
    ("2026-12-22", "2026-12-31"),
]


def dec(day: int) -> datetime:
    return datetime(2026, 12, day, 10, 0, tzinfo=timezone.utc)  # 12:00 in Sofia


def key() -> str:
    return str(uuid.uuid4())


async def call(m, token, tool, arguments=None):
    result = await m.call(token, tool, arguments or {})
    assert not result.is_error, result.content[0].text
    return structured(result)


async def refused(m, token, tool, arguments) -> str:
    result = await m.call(token, tool, arguments)
    assert result.is_error, structured(result)
    return result.content[0].text


async def planned_user(mcp, seed, fuel="200.00", groceries="400.00", day=1):
    """Profile stated in November; December previewed and saved on ``day``."""
    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    m = mcp.at(NOV_10)
    token = m.token(user)
    await call(m, token, "update_financial_profile", dict(PROFILE))
    await call(
        m,
        token,
        "update_financial_profile",
        {"setup_answers": [{"topic": "regular_payments", "answer": "none"}]},
    )
    m = mcp.at(dec(day))
    token = m.token(user)
    await save_plan(m, token, fuel, groceries)
    return user, m, token


async def save_plan(m, token, fuel, groceries):
    draft = await call(
        m,
        token,
        "preview_monthly_budget",
        {
            "budget_lines": [
                {"label": "Fuel", "amount": fuel, "replaces": ["transport gas"]},
                {"label": "Groceries", "amount": groceries, "replaces": ["groceries"]},
            ]
        },
    )
    await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )


def of(windows, line):
    return [w for w in windows["items"] if w["line"] == line]


def line_of(windows, line):
    [found] = [x for x in windows["lines"] if x["line"] == line]
    return found


def shape(items):
    return [
        (w["local_start"], w["local_end"], w["original_allocation"], w["remaining"])
        for w in items
    ]


async def windows_of(m, token):
    return (await call(m, token, "get_calendar_month"))["windows"]


# --- C1: no history, nothing stated → MITA proposes, labelled -----------------


async def test_fuel_four_times_a_month_is_four_weekly_periods(mcp, seed):
    _user, m, token = await planned_user(mcp, seed)
    windows = await windows_of(m, token)
    fuel = of(windows, "my:Fuel")
    assert shape(fuel) == [(a, b, "50.00", "50.00") for a, b in WEEKS]
    for w in fuel:
        assert (w["status"], w["source"], w["confidence"]) == (
            "proposed",
            "mita_proposal",
            "low",
        )
        assert w["rationale_code"] == "weekly_staple"
        assert w["currency"] == "EUR"
        assert w["limiting_factor"] == "line_share"
    assert [w["active_today"] for w in fuel] == [True, False, False, False]
    line = line_of(windows, "my:Fuel")
    assert (line["planned"], line["remaining"], line["available_in_windows"]) == (
        "200.00",
        "200.00",
        "200.00",
    )
    assert (line["held"], line["withheld"], line["over_by"]) == ("0.00", "0.00", "0.00")
    assert line["question"].startswith("MITA suggests splitting Fuel into 4 weekly")
    groceries = of(windows, "my:Groceries")
    assert shape(groceries) == [(a, b, "100.00", "100.00") for a, b in WEEKS]
    assert windows["generated_as_of"] == "2026-12-01"
    assert windows["plan_revision"].startswith("rev_")
    # never 200 ÷ 31 = 6.45 anywhere in the periods
    assert "6.45" not in str(windows)


# --- C2: one expense moves only its own period and its line -------------------


async def test_an_expense_and_its_change_and_its_deletion(mcp, seed):
    _user, m, token = await planned_user(mcp, seed)
    m = mcp.at(dec(3))
    token = m.token(_user)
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
    windows = await windows_of(m, token)
    fuel = of(windows, "my:Fuel")
    assert [w["remaining"] for w in fuel] == ["8.00", "50.00", "50.00", "50.00"]
    assert fuel[0]["spent_in_window"] == "42.00"
    assert fuel[0]["limiting_factor"] == "spent_in_window"
    assert line_of(windows, "my:Fuel")["remaining"] == "158.00"

    await call(m, token, "update_transaction", {"ref": ref, "amount": "45.00"})
    windows = await windows_of(m, token)
    assert [w["remaining"] for w in of(windows, "my:Fuel")] == [
        "5.00",
        "50.00",
        "50.00",
        "50.00",
    ]
    assert line_of(windows, "my:Fuel")["remaining"] == "155.00"

    await call(m, token, "delete_transaction", {"ref": ref})
    windows = await windows_of(m, token)
    assert [w["remaining"] for w in of(windows, "my:Fuel")] == ["50.00"] * 4
    assert line_of(windows, "my:Fuel")["remaining"] == "200.00"


# --- C3: the user's own periods, checked to the cent --------------------------


async def test_the_users_own_periods_are_kept_exactly(mcp, seed, connection):
    user, m, token = await planned_user(mcp, seed)
    own = [
        {"start": a, "end": b, "amount": amount}
        for (a, b), amount in zip(WEEKS, ("40.00", "65.00", "45.00", "50.00"))
    ]
    saved = await call(
        m,
        token,
        "set_spending_windows",
        {"line": "Fuel", "decision": "change", "windows": own},
    )
    assert saved["status"] == "saved" and saved["line"] == "my:Fuel"
    assert [w["original_allocation"] for w in saved["windows"]] == [
        "40.00",
        "65.00",
        "45.00",
        "50.00",
    ]
    for w in saved["windows"]:
        assert (w["status"], w["source"], w["confidence"]) == (
            "changed",
            "user_changed",
            "user_set",
        )
    again = await call(
        m,
        token,
        "set_spending_windows",
        {"line": "Fuel", "decision": "change", "windows": own},
    )
    assert again["status"] == "unchanged"
    windows = await windows_of(m, token)
    assert line_of(windows, "my:Fuel")["decision"] == "changed"
    assert [w["remaining"] for w in of(windows, "my:Fuel")] == [
        "40.00",
        "65.00",
        "45.00",
        "50.00",
    ]
    # the plan's money is untouched
    status = await call(m, token, "get_budget_status")
    fuel_line = [c for c in status["categories"] if c["category"] == "my:Fuel"]
    assert fuel_line[0]["planned"] == "200.00"

    wrong = [dict(w) for w in own]
    wrong[3]["amount"] = "49.99"
    text_ = await refused(
        m,
        token,
        "set_spending_windows",
        {"line": "Fuel", "decision": "change", "windows": wrong},
    )
    assert "add up to 199.99" in text_ and "200.00" in text_
    overlap = [dict(w) for w in own]
    overlap[1]["start"] = "2026-12-07"
    text_ = await refused(
        m,
        token,
        "set_spending_windows",
        {"line": "Fuel", "decision": "change", "windows": overlap},
    )
    assert "overlap" in text_
    outside = [dict(w) for w in own]
    outside[3]["end"] = "2027-01-02"
    text_ = await refused(
        m,
        token,
        "set_spending_windows",
        {"line": "Fuel", "decision": "change", "windows": outside},
    )
    assert "outside the month" in text_
    rows = (
        await connection.execute(
            text(
                "SELECT line, decision, plan_revision FROM mcp_window_decisions "
                "WHERE user_id = :u"
            ),
            {"u": user.id},
        )
    ).all()
    assert [(r.line, r.decision) for r in rows] == [("my:Fuel", "changed")]
    assert rows[0].plan_revision == windows["plan_revision"]


# --- C4: a limit with no dates, a rejection — respected, never re-proposed ----


async def test_limit_only_and_reject_are_respected(mcp, seed):
    user, m, token = await planned_user(mcp, seed)
    await call(
        m,
        token,
        "set_spending_windows",
        {"line": "Groceries", "decision": "limit_only"},
    )
    await call(m, token, "set_spending_windows", {"line": "Fuel", "decision": "reject"})
    for day in (1, 9):  # the answer holds on later days of the month
        m = mcp.at(dec(day))
        token = m.token(user)
        windows = await windows_of(m, token)
        assert of(windows, "my:Groceries") == [] and of(windows, "my:Fuel") == []
        assert "my:Groceries" in windows["limit_only"]
        assert "my:Fuel" in windows["rejected"]
        now = await call(m, token, "get_spending_now")
        reasons = {x["line"]: (x["reason"], x["remaining"]) for x in now["no_dates"]}
        assert reasons["my:Groceries"] == ("limit_only", "400.00")
        assert reasons["my:Fuel"] == ("periods_rejected", "200.00")
        assert all(i["line"] not in ("my:Fuel", "my:Groceries") for i in now["items"])
    reset = await call(
        m, token, "set_spending_windows", {"line": "Fuel", "decision": "reset"}
    )
    assert reset["status"] == "reset"
    windows = await windows_of(m, token)
    assert [w["status"] for w in of(windows, "my:Fuel")] == [
        "closed",
        "proposed",
        "proposed",
        "proposed",
    ]
    nothing = await call(
        m, token, "set_spending_windows", {"line": "Fuel", "decision": "reset"}
    )
    assert nothing["status"] == "unchanged"


# --- C5: reading changes nothing; a plan change re-proposes ---------------------


async def test_a_read_writes_nothing_and_is_deterministic(mcp, seed, connection):
    user, m, token = await planned_user(mcp, seed)
    first = await windows_of(m, token)
    second = await windows_of(m, token)
    assert first == second
    now_1 = await call(m, token, "get_spending_now")
    now_2 = await call(m, token, "get_spending_now")
    assert now_1 == now_2
    count = (
        await connection.execute(
            text("SELECT count(*) FROM mcp_window_decisions WHERE user_id = :u"),
            {"u": user.id},
        )
    ).scalar_one()
    assert count == 0


async def test_own_periods_that_no_longer_fit_the_plan_are_proposed_again(mcp, seed):
    _user, m, token = await planned_user(mcp, seed)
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
    before = (await windows_of(m, token))["plan_revision"]
    await save_plan(m, token, "240.00", "400.00")
    windows = await windows_of(m, token)
    assert windows["plan_revision"] != before
    line = line_of(windows, "my:Fuel")
    assert line["stale_decision"] is True and line["decision"] is None
    assert shape(of(windows, "my:Fuel")) == [(a, b, "60.00", "60.00") for a, b in WEEKS]
    assert {w["source"] for w in of(windows, "my:Fuel")} == {"mita_proposal"}


# --- C6: "how much can I spend today?" — one answer ------------------------------


async def test_one_answer_for_today(mcp, seed):
    _user, m, token = await planned_user(mcp, seed)
    now = await call(m, token, "get_spending_now")
    assert now["date"] == "2026-12-01" and now["plan_status"] == "generated"
    fuel = [i for i in now["items"] if i["line"] == "my:Fuel"]
    assert [(i["kind"], i["amount"], i["until"], i["source"]) for i in fuel] == [
        ("window", "50.00", "2026-12-07", "mita_proposal")
    ]
    assert D(now["available_now"]) == sum(D(i["amount"]) for i in now["items"])
    forecast = await call(m, token, "get_budget_forecast")
    # no average a day unless the user asks for one (owner brief 2026-12-20,
    # §1); asked, it is a separate reference: the forecast's own figure and
    # divisor, never part of available_now
    assert now["average"] is None
    asked = await call(m, token, "get_spending_now", {"include_average": True})
    assert asked["available_now"] == now["available_now"]
    assert asked["average"]["amount"] == forecast["safe_daily_limit"]
    assert asked["average"]["days"] == 30
    assert (asked["average"]["from_date"], asked["average"]["to_date"]) == (
        "2026-12-02",
        "2026-12-31",
    )
    assert now["left_to_spend_this_month"] == forecast["left_to_spend"]
    assert now["balance_known"] is False
    assert "bank balance" in now["basis"]
    windows = await windows_of(m, token)
    assert now["available_now"] == windows["available_today"]


async def test_money_left_in_an_ended_period_is_asked_about(mcp, seed):
    """A plan saved on the 1st, read on the 18th: the first two weeks have
    ended. What they held is not assumed still on hand: held, and asked
    about. (Changed deliberately, owner brief 2026-12-19, §3: this was a plan
    SAVED on the 18th, whose periods now start on the 18th — no money is
    locked in a period that ended before the plan existed; see
    test_a_plan_created_on_december_18.)"""
    user, _m, _token = await planned_user(mcp, seed, day=1)
    m = mcp.at(dec(18))
    token = m.token(user)
    windows = await windows_of(m, token)
    fuel = of(windows, "my:Fuel")
    assert [w["status"] for w in fuel] == ["closed", "closed", "proposed", "proposed"]
    assert [w["remaining"] for w in fuel] == ["0.00", "0.00", "50.00", "50.00"]
    line = line_of(windows, "my:Fuel")
    assert (line["held"], line["available_in_windows"]) == ("100.00", "100.00")
    now = await call(m, token, "get_spending_now")
    assert D(now["held_from_ended_periods"]) >= D("100.00")
    assert "left from periods that ended" in now["question"]
    assert "Fuel" in now["question"]


async def test_the_last_period_has_one_amount_everywhere(mcp, seed):
    """A plan of the 1st, read on Dec 22: Dec 22-31 is the month's last period.
    Until 2.13.2 Fuel had 50.00 in it "through Dec 31" and 158.00 left through
    Dec 31. Now one amount in every answer, and what earlier weeks left is
    asked about once: MITA does not know whether it was spent."""
    user, m, token = await planned_user(mcp, seed, day=1)
    await call(
        mcp.at(dec(2)),
        token,
        "add_transaction",
        {
            "amount": "42.00",
            "category": "gas",
            "merchant": "Shell",
            "idempotency_key": key(),
        },
    )
    m = mcp.at(dec(22))
    token = m.token(user)
    month = await call(m, token, "get_calendar_month")
    [category] = [c for c in month["categories"] if c["category"] == "my:Fuel"]
    assert category["available"] == "158.00"
    fuel = of(month["windows"], "my:Fuel")
    assert [w["remaining"] for w in fuel] == ["0.00", "0.00", "0.00", "158.00"]
    line = line_of(month["windows"], "my:Fuel")
    assert (line["held"], line["from_ended_periods"]) == ("0.00", "108.00")
    assert line["question"] == ""  # nothing is left to split
    [row] = [h for h in month["highlights"] if h["category"] == "my:Fuel"]
    assert (row["amount"], row["when"]) == ("158.00", "left")
    now = await call(m, token, "get_spending_now")
    [item] = [i for i in now["items"] if i["line"] == "my:Fuel"]
    assert (item["amount"], item["line_left_this_month"]) == ("158.00", "158.00")
    # what the answer adds up is all there is: nothing left aside
    assert now["held_from_ended_periods"] == "0.00"
    parts = D(now["available_now"]) + sum(D(x["remaining"]) for x in now["no_dates"])
    assert parts == D(now["left_to_spend_this_month"])
    assert "of what is left was not spent in the periods that ended" in now["question"]
    said = " ".join(now["say"])
    assert "Fuel €158.00" in said and "€50.00" not in said, said
    asks = "ask whether any of it was spent without recording it"
    assert said.count(asks) == 1, said
    assert month["today_summary"] == now["say"]


async def test_a_day_between_the_users_own_periods(mcp, seed):
    """The user's own dates, Dec 1-9 and Dec 21-31: on the 15th no period is
    open. The budget is said with its next one, never as money for today."""
    user, m, token = await planned_user(mcp, seed, day=1)
    await call(
        m,
        token,
        "set_spending_windows",
        {
            "line": "Fuel",
            "decision": "change",
            "windows": [
                {"start": "2026-12-01", "end": "2026-12-09", "amount": "50.00"},
                {"start": "2026-12-21", "end": "2026-12-31", "amount": "150.00"},
            ],
        },
    )
    m = mcp.at(dec(15))
    token = m.token(user)
    month = await call(m, token, "get_calendar_month")
    [row] = [h for h in month["highlights"] if h["category"] == "my:Fuel"]
    assert (row["amount"], row["when"], row["date"], row["until"]) == (
        "150.00",
        "from Dec 21",
        "2026-12-21",
        "2026-12-31",
    )
    line = line_of(month["windows"], "my:Fuel")
    assert (line["held"], line["from_ended_periods"]) == ("50.00", "0.00")


async def test_without_a_plan_nothing_is_left_only_spent(mcp, seed):
    user = await seed.user(tz=SOFIA, currency="EUR", income="2500.00", onboarded=True)
    await seed.txn(user, "12.50", "groceries", dec(1), currency="EUR")
    m = mcp.at(dec(1))
    now = await call(m, m.token(user), "get_spending_now")
    assert now["plan_status"] == "not_generated"
    assert now["available_now"] is None and now["left_to_spend_this_month"] is None
    assert now["spent_today"] == "12.50"
    assert now["average"] is None and now["items"] == []
    assert "budget" in now["question"]


async def test_refusals(mcp, seed):
    _user, m, token = await planned_user(mcp, seed)
    text_ = await refused(
        m, token, "set_spending_windows", {"line": "Yachts", "decision": "accept"}
    )
    assert "No everyday budget line called 'Yachts'" in text_
    text_ = await refused(
        m,
        token,
        "set_spending_windows",
        {"line": "Fuel", "decision": "accept", "year": 2026, "month": 11},
    )
    assert "That month has ended" in text_
    text_ = await refused(
        m, token, "set_spending_windows", {"line": "Fuel", "decision": "change"}
    )
    assert "change needs the user's periods" in text_
    accepted = await call(
        m, token, "set_spending_windows", {"line": "Fuel", "decision": "accept"}
    )
    assert {w["status"] for w in accepted["windows"]} == {"accepted"}
    assert {w["source"] for w in accepted["windows"]} == {"mita_proposal"}


# --- a plan created on December 18 (owner brief 2026-12-19, §3) ---------------


async def test_a_plan_created_on_december_18(mcp, seed):
    """No period before the plan existed (nothing locked in one), earlier
    spending kept, and one question about what went unrecorded — never the
    assumption that the month's money is all still there."""
    user, m, token = await planned_user(mcp, seed, day=18)
    windows = await windows_of(m, token)
    assert windows["plan_started_on"] == "2026-12-18"
    fuel = of(windows, "my:Fuel")
    assert shape(fuel) == [
        ("2026-12-18", "2026-12-24", "100.00", "100.00"),
        ("2026-12-25", "2026-12-31", "100.00", "100.00"),
    ]
    assert {w["status"] for w in fuel} == {"proposed"}
    line = line_of(windows, "my:Fuel")
    assert (line["held"], line["spent_before_start"]) == ("0.00", "0.00")
    asked = windows["earlier_spending_question"]
    assert asked.startswith(
        "This month's plan began on Dec 18. If you already spent on "
    ) and asked.endswith(
        " this month before that without recording it, tell me roughly how much "
        "and I'll record it, so the periods hold only what is left."
    )
    # every line still on MITA's proposal, the user's and MITA's own
    assert "Fuel" in asked and "Groceries" in asked
    now = await call(m, token, "get_spending_now")
    assert now["plan_started_on"] == "2026-12-18"
    assert now["held_from_ended_periods"] == "0.00"
    found = {i["line"]: (i["amount"], i["until"]) for i in now["items"]}
    assert found["my:Fuel"] == ("100.00", "2026-12-24")
    assert found["my:Groceries"] == ("200.00", "2026-12-24")
    # every period open today, MITA's lines too, and nothing else
    assert {i["kind"] for i in now["items"]} == {"window"}
    assert D(now["available_now"]) == sum(D(i["amount"]) for i in now["items"])
    assert "began on Dec 18" in now["question"]

    # the user answers: 60.00 of fuel on the 5th, recorded — it counts
    await call(
        m,
        token,
        "add_transaction",
        {
            "amount": "60.00",
            "budget_line": "Fuel",
            "date": "2026-12-05",
            "idempotency_key": key(),
        },
    )
    windows = await windows_of(m, token)
    assert [w["remaining"] for w in of(windows, "my:Fuel")] == ["70.00", "70.00"]
    line = line_of(windows, "my:Fuel")
    assert (line["spent_before_start"], line["remaining"]) == ("60.00", "140.00")
    # asked only about what is still unknown
    assert "Groceries" in windows["earlier_spending_question"]
    assert "Fuel" not in windows["earlier_spending_question"]

    # saving the month again later keeps the day it began
    m20 = mcp.at(dec(20))
    t20 = m20.token(user)
    await save_plan(m20, t20, "220.00", "400.00")
    windows = await windows_of(m20, t20)
    assert windows["plan_started_on"] == "2026-12-18"
    assert [w["local_start"] for w in of(windows, "my:Fuel")] == [
        "2026-12-18",
        "2026-12-25",
    ]


# --- after every change, every surface says the same --------------------------


async def surfaces(m, token):
    status = await call(m, token, "get_budget_status")
    forecast = await call(m, token, "get_budget_forecast")
    summary = await call(m, token, "get_financial_summary")
    month = await call(m, token, "get_calendar_month")
    now = await call(m, token, "get_spending_now")
    [fuel] = [c for c in status["categories"] if c["category"] == "my:Fuel"]
    [cal_fuel] = [c for c in month["categories"] if c["category"] == "my:Fuel"]
    return status, forecast, summary, month, now, fuel, cal_fuel


async def test_every_surface_agrees_after_each_change(mcp, seed):
    """Preview, saved plan, status, forecast, summary, calendar and
    spending-now after an expense of 42.00, its change to 45.00 and its
    deletion (brief §7.7): 158.00, 155.00, 200.00 everywhere."""
    user, m, token = await planned_user(mcp, seed)
    m = mcp.at(dec(3))
    token = m.token(user)
    # the preview of the same lines is the saved plan
    draft = await call(
        m,
        token,
        "preview_monthly_budget",
        {
            "budget_lines": [
                {"label": "Fuel", "amount": "200.00", "replaces": ["transport gas"]},
                {"label": "Groceries", "amount": "400.00", "replaces": ["groceries"]},
            ]
        },
    )
    previewed = {a["category"]: a["amount"] for a in draft["category_allocations"]}
    status = await call(m, token, "get_budget_status")
    assert status["total_planned"] == draft["plan_total"]
    assert previewed["my:Fuel"] == "200.00"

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
    for change, spent, left, first in (
        (None, "42.00", "158.00", "8.00"),
        ({"amount": "45.00"}, "45.00", "155.00", "5.00"),
        ("delete", "0.00", "200.00", "50.00"),
    ):
        if change == "delete":
            await call(m, token, "delete_transaction", {"ref": ref})
        elif change:
            await call(m, token, "update_transaction", {"ref": ref, **change})
        status, forecast, summary, month, now, fuel, cal_fuel = await surfaces(m, token)
        where = (spent, left)
        # the line: status, calendar, periods
        assert (fuel["planned"], fuel["spent"], fuel["remaining"]) == (
            "200.00",
            spent,
            left,
        ), where
        assert (cal_fuel["planned"], cal_fuel["spent"]) == ("200.00", spent), where
        line = line_of(month["windows"], "my:Fuel")
        assert (line["spent"], line["remaining"]) == (spent, left), where
        assert of(month["windows"], "my:Fuel")[0]["remaining"] == first, where
        # the month: summary, status, forecast, calendar, spending-now
        assert summary["spent_total"] == status["total_spent"] == spent, where
        assert (
            forecast["left_to_spend"]
            == month["summary"]["left_to_spend"]
            == now["left_to_spend_this_month"]
        ), where
        assert now["spent_this_month"] == spent, where
        today_fuel = [i for i in now["items"] if i["line"] == "my:Fuel"]
        assert [i["amount"] for i in today_fuel] == [first], where
        assert "6.45" not in str(now), where


async def test_no_plan_and_360_spent(mcp, seed):
    """No saved plan, 360.00 recorded: spending is a fact, what is left is
    unknown — never a false deficit (owner brief 2026-12-19, §3)."""
    user = await seed.user(currency="USD", tz="UTC", income=None, country="ZZ")
    m = mcp.at(NOV_10)
    token = m.token(user)
    await call(m, token, "update_financial_profile", dict(PROFILE))
    m = mcp.at(dec(10))
    token = m.token(user)
    for amount, day in (("200.00", "2026-12-02"), ("160.00", "2026-12-09")):
        await call(
            m,
            token,
            "add_transaction",
            {
                "amount": amount,
                "category": "groceries",
                "date": day,
                "idempotency_key": key(),
            },
        )
    now = await call(m, token, "get_spending_now")
    assert (now["plan_status"], now["spent_this_month"]) == ("not_generated", "360.00")
    assert now["available_now"] is None
    assert now["left_to_spend_this_month"] is None
    status = await call(m, token, "get_budget_status")
    assert status["total_spent"] == "360.00"
    assert status["total_planned"] is None and status["total_remaining"] is None
    summary = await call(m, token, "get_financial_summary")
    assert summary["spent_total"] == "360.00"
    assert "-360" not in str((now, status, summary))

"""The calendar, the month's data and "how much can I spend today?" say the
same thing (owner brief 2026-12-20, §1).

Reproduced first on ``2ee310b4``: a household in California saves on
December 1 a Fuel line of $200 with no purchase dates; MITA proposes four
weekly periods of $50 (the first open through Dec 7) and nothing is
recorded. ``show_financial_calendar`` then told the model "MITA suggests
nothing for today" and "No date yet for Fuel … ask how often", while
``get_spending_now`` listed the open period: ``_suggestion_sentences`` read
the dated suggestions and ignored the periods. It also said the calendar
"is on screen", which the server cannot know.

The answer is one set of sentences (``app/mcp/today_words.py``), the same in
the calendar's text, ``get_calendar_month.today_summary`` and
``get_spending_now.say``: "MITA suggests $50.00 for Fuel through Dec 7. Your
monthly Fuel limit is $200.00." — never $50 for today alone, never added to
the $200, never $200 ÷ 31 = $6.45.

Also here: the owner's empty-looking month on synthetic data (a legacy plan
with no start stamp, an overdue bill nobody confirmed, nothing recorded,
seven budgets with no days and two reserves), opened mid-month and saved
mid-month, and the states a calendar must tell apart (no plan, a plan with
nothing recorded, monthly limits only).

Fictional accounts only.
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Dict, List

from sqlalchemy import text

from app.services.core.engine.calendar_engine import split_amount_exactly
from tests_mcp.conftest import structured

D = Decimal
NOV_10 = datetime(2026, 11, 10, 18, 0, tzinfo=timezone.utc)
LA = "America/Los_Angeles"
US_PROFILE = {
    "monthly_net_income": "5200.00",
    "currency": "USD",
    "timezone": LA,
    "household_size": 1,
    "monthly_savings_target": "500.00",
    "country": "US",
    "us_state": "US-CA",
    "household_gross_annual_income": "78000.00",
}
FUEL = "my:Fuel"
# $200 ÷ 31 and $200 ÷ 30: the even split that must never be said
EVEN_SPLIT = re.compile(r"\b6\.4[5-6]\b|\b6\.6[67]\b")


def la(day: int, hour: int = 10) -> datetime:
    """``hour`` o'clock in Los Angeles on that day of December 2026."""
    return datetime(2026, 12, day, hour + 8, 0, tzinfo=timezone.utc)


def key() -> str:
    return str(uuid.uuid4())


def usd(value: str) -> str:
    return f"${Decimal(value):,.2f}"


def us_day(iso: str) -> str:
    day = date.fromisoformat(iso)
    return f"{day:%b} {day.day}"


async def call(m, token, tool, arguments=None):
    result = await m.call(token, tool, arguments or {})
    assert not result.is_error, result.content[0].text
    return structured(result)


async def text_and_data(m, token, tool, arguments=None):
    result = await m.call(token, tool, arguments or {})
    assert not result.is_error, result.content[0].text
    return result.content[0].text, structured(result)


async def us_user(mcp, seed, *, fuel: str = "200.00", day: int = 1):
    """A Californian household (fictional): profile in November, December's
    plan with only a Fuel line of their own saved on ``day``."""
    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    m = mcp.at(NOV_10)
    token = m.token(user)
    await call(m, token, "update_financial_profile", dict(US_PROFILE))
    await call(
        m,
        token,
        "update_financial_profile",
        {"setup_answers": [{"topic": "regular_payments", "answer": "none"}]},
    )
    m = mcp.at(la(day))
    token = m.token(user)
    draft = await call(
        m,
        token,
        "preview_monthly_budget",
        {
            "budget_lines": [
                {"label": "Fuel", "amount": fuel, "replaces": ["transport gas"]}
            ]
        },
    )
    await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    return user, m, token


def open_windows(month: dict) -> List[dict]:
    windows = month["windows"]
    return [
        w for w in windows["items"] if w["active_today"] and w["status"] != "closed"
    ]


def expected_period_sentence(window: dict, line: dict) -> str:
    name = window["line_label"]
    head = (
        f"MITA suggests {usd(window['remaining'])} for {name} through "
        f"{us_day(window['local_end'])}"
    )
    assert D(window["remaining"]) > 0, window  # an empty one is said apart
    tail = f"Your monthly {name} limit is {usd(line['planned'])}"
    if D(line["spent"]) > 0:
        tail += f", {usd(line['remaining'])} left this month"
    return f"{head}. {tail}."


def line_of(month: dict, key_: str) -> dict:
    [found] = [x for x in month["windows"]["lines"] if x["line"] == key_]
    return found


def is_split(month: dict, line: str) -> bool:
    """More than one period: a single one to the month's end is no split of a
    budget, it is what is left of it (2.14.0)."""
    return len([w for w in month["windows"]["items"] if w["line"] == line]) > 1


def assert_said(month: dict, said: List[str]) -> None:
    """Every period open today is said, from the same figures: a real split by
    its own sentence, and the budgets with one amount for all the rest of the
    month together, once."""
    rest = [w for w in open_windows(month) if not is_split(month, w["line"])]
    for w in open_windows(month):
        if w not in rest:
            sentence = expected_period_sentence(w, line_of(month, w["line"]))
            assert said.count(sentence) == 1, (w, said)
    if rest:
        [together] = [s for s in said if s.startswith("Left through Dec 31: ")]
        for w in rest:
            assert f"{w['line_label']} {usd(w['remaining'])}" in together, (w, said)
        total = sum((D(w["remaining"]) for w in rest), D("0"))
        assert len(rest) == 1 or together.endswith(f" — {usd(str(total))} in all.")
        # and never as a period somebody would have to accept
        for w in rest:
            assert line_of(month, w["line"])["question"] == ""


# --- the reproduction: Dec 1, Fuel $200, an open proposed $50 period ---------


async def test_an_open_period_is_what_mita_suggests_today(mcp, seed):
    _user, m, token = await us_user(mcp, seed)
    month = await call(m, token, "get_calendar_month")
    [fuel] = [w for w in open_windows(month) if w["line"] == FUEL]
    assert (fuel["local_start"], fuel["local_end"], fuel["remaining"]) == (
        "2026-12-01",
        "2026-12-07",
        "50.00",
    )
    assert (fuel["status"], fuel["source"]) == ("proposed", "mita_proposal")
    good = "MITA suggests $50.00 for Fuel through Dec 7. Your monthly Fuel limit is $200.00."

    text, view = await text_and_data(m, token, "show_financial_calendar")
    assert good in text, text
    assert "nothing for today" not in text.lower(), text
    assert not re.search(r"No date yet for[^.]*Fuel", text), text
    # the server cannot know the host drew it
    assert "on screen" not in text and "on screen" not in view["shown"], text
    assert_said(month, month["today_summary"])

    now = await call(m, token, "get_spending_now")
    assert good in now["say"], now["say"]
    [item] = [i for i in now["items"] if i["line"] == FUEL]
    assert (item["kind"], item["amount"], item["until"]) == (
        "window",
        "50.00",
        "2026-12-07",
    )
    assert (item["period"], item["line_planned"], item["line_left_this_month"]) == (
        "proposed",
        "200.00",
        "200.00",
    )
    # one set of sentences everywhere
    assert month["today_summary"] == now["say"]
    joined = " ".join(now["say"])
    assert joined in text, (joined, text)


async def test_no_even_split_in_any_default_answer(mcp, seed):
    """The $200 / 31 trap: no default answer carries $6.45 a day (or any
    other budget divided by days) — text, structured data or the widget's
    view; an average only when the user asks for one."""
    _user, m, token = await us_user(mcp, seed)
    seen = []
    for tool, args in (
        ("show_financial_calendar", {}),
        ("get_calendar_month", {}),
        ("get_spending_now", {}),
        ("preview_monthly_budget", {}),
    ):
        text, data = await text_and_data(m, token, tool, args)
        seen.append((tool, text, data))
        assert not EVEN_SPLIT.search(text), (tool, text)
        assert not EVEN_SPLIT.search(str(data)), (tool, EVEN_SPLIT.search(str(data)))
    month = seen[1][2]
    for line in month["categories"]:
        assert line["planned_per_day"] is None, line
        assert line["left_per_day"] is None, line
    assert month["summary"]["flexible_per_day"] is None
    assert month["summary"]["average_per_day"] is None
    assert month["averages"] == "omitted"
    assert seen[2][2]["average"] is None
    # asked for: the averages, said to be averages, with their own divisors
    asked = await call(m, token, "get_calendar_month", {"include_averages": True})
    assert asked["averages"] == "included"
    [fuel_line] = [c for c in asked["categories"] if c["category"] == FUEL]
    assert fuel_line["left_per_day"] == "6.45"  # 200.00 ÷ 31, asked for
    now = await call(m, token, "get_spending_now", {"include_average": True})
    assert now["average"] is not None and now["average"]["days"] == 30


async def test_each_kind_of_line_is_said_as_what_it_is(mcp, seed):
    _user, m, token = await us_user(mcp, seed)

    async def say():
        return (await call(m, token, "get_spending_now"))["say"]

    # an expense in the open period: what is left in it, and in the month
    await call(
        m,
        token,
        "add_transaction",
        {
            "amount": "42.00",
            "budget_line": "Fuel",
            "date": "2026-12-01",
            "idempotency_key": key(),
        },
    )
    assert (
        "MITA suggests $8.00 for Fuel through Dec 7. Your monthly Fuel limit is "
        "$200.00, $158.00 left this month."
    ) in await say()
    # kept: the user accepted MITA's periods
    await call(
        m,
        token,
        "set_spending_windows",
        {
            "line": "Fuel",
            "decision": "accept",
        },
    )
    assert (
        "$8.00 left for Fuel through Dec 7, in MITA's period you kept. Your "
        "monthly Fuel limit is $200.00, $158.00 left this month."
    ) in await say()

    # own: their own periods
    await call(
        m,
        token,
        "set_spending_windows",
        {
            "line": "Fuel",
            "decision": "change",
            "windows": [
                {"start": "2026-12-01", "end": "2026-12-07", "amount": "40.00"},
                {"start": "2026-12-08", "end": "2026-12-14", "amount": "65.00"},
                {"start": "2026-12-15", "end": "2026-12-21", "amount": "45.00"},
                {"start": "2026-12-22", "end": "2026-12-31", "amount": "50.00"},
            ],
        },
    )
    said = await say()
    assert any(
        s.startswith(
            "Nothing is left for Fuel through Dec 7 ($2.00 spent beyond its share)"
        )
        for s in said
    ), said

    # a monthly limit with no dates, as they chose
    await call(
        m,
        token,
        "set_spending_windows",
        {
            "line": "Fuel",
            "decision": "limit_only",
        },
    )
    said = await say()
    assert (
        "Fuel: a monthly limit with no dates, as you chose — $158.00 left this month."
        in said
    ), said
    assert not [s for s in said if "for Fuel through" in s], said

    # rejected periods
    await call(
        m,
        token,
        "set_spending_windows",
        {
            "line": "Fuel",
            "decision": "reject",
        },
    )
    said = await say()
    assert (
        "Fuel: no periods this month, as you chose — $158.00 left this month." in said
    ), said


async def test_a_period_that_ended_is_held_and_the_next_one_is_said(mcp, seed):
    user, m, token = await us_user(mcp, seed)
    m = mcp.at(la(9))
    token = m.token(user)
    text, _view = await text_and_data(m, token, "show_financial_calendar")
    now = await call(m, token, "get_spending_now")
    said = now["say"]
    assert (
        "MITA suggests $50.00 for Fuel through Dec 14. Your monthly Fuel limit is $200.00."
        in said
    ), said
    held = [s for s in said if "left from periods that ended" in s]
    assert held and "Fuel" in held[0] and "is held" in held[0], said
    nxt = [s for s in said if s.startswith("Next: from Dec 15")]
    assert nxt and "Fuel $50.00 until Dec 21" in nxt[0], said
    assert " ".join(said) in text


# --- the owner's empty-looking month, on synthetic data ----------------------

SEVEN = {  # MITA's lines with no days named: routine and occasional
    "groceries",
    "transport gas",
    "transport public",
    "dining out",
    "entertainment events",
    "hobbies",
    "clothing",
}
RESERVES = {"out of pocket medical", "insurance medical"}


async def owner_like_user(mcp, seed, connection):
    """The owner's December, on a fictional account: a plan saved before 2.12
    stamped the day a plan began (so no start stamp), MITA's seven everyday
    lines with no days named and its two reserves, one saved payment nobody
    confirmed (origin unknown, first due Dec 5, never paid) and nothing
    recorded."""
    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    m = mcp.at(NOV_10)
    token = m.token(user)
    await call(m, token, "update_financial_profile", dict(US_PROFILE))
    await seed.scheduled(
        user,
        category="rent",
        amount=D("700.00"),
        scheduled_date=date(2026, 12, 5),
        recurrence="monthly",
        origin="unknown",
        day_of_month=5,
    )
    m = mcp.at(la(1))
    token = m.token(user)
    await call(
        m,
        token,
        "update_financial_profile",
        {
            "setup_answers": [
                {"topic": "regular_payments", "answer": "described"},
                {"topic": "everyday_spending", "answer": "skipped"},
            ]
        },
    )
    draft = await call(m, token, "preview_monthly_budget")
    await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    # saved before 2.12: no row says when the plan began
    await connection.execute(
        text(
            "UPDATE daily_plan SET plan_json = plan_json - :key "
            "WHERE user_id = :u AND plan_json ? :key"
        ),
        {"u": user.id, "key": "_mita_plan_saved_on_v1"},
    )
    return user


async def test_the_owners_empty_looking_month_opened_mid_month(mcp, seed, connection):
    """Opened on Dec 18 with no start stamp: periods from the 1st, the two
    that ended hold their money (never assumed on hand), the open ones are
    said with each budget's monthly limit, the reserves and the overdue bill
    are named, and why nothing has a date — never a daily entry."""
    user = await owner_like_user(mcp, seed, connection)
    m = mcp.at(la(18))
    token = m.token(user)
    month = await call(m, token, "get_calendar_month")
    assert month["plan_status"] == "generated"
    kinds = {c["category"]: c["spending_type"] for c in month["categories"]}
    assert {k: kinds[k] for k in SEVEN | RESERVES} == {
        k: "flexible" for k in SEVEN | RESERVES
    }, kinds
    assert month["windows"]["plan_started_on"] is None
    opened = open_windows(month)
    assert {w["line"] for w in opened} >= {"groceries", "dining out"}, opened
    text, _view = await text_and_data(m, token, "show_financial_calendar")
    now = await call(m, token, "get_spending_now")
    said = now["say"]
    assert_said(month, said)
    # two weekly periods ended with nothing recorded: their money is held,
    # never assumed on hand, and the sentence names the budgets
    ended = [line for line in month["windows"]["lines"] if D(line["held"]) > 0]
    held_total = sum((D(line["held"]) for line in ended), D("0"))
    assert {line["line"] for line in ended} == {
        "groceries",
        "transport gas",
        "transport public",
    }
    [held] = [s for s in said if "left from periods that ended" in s]
    assert held.startswith(usd(str(held_total))), (held, held_total)
    assert any("kept as a reserve with no date" in s for s in said), said
    # enough money after the bill and the savings: nothing withheld, so no
    # sentence about it
    assert month["summary"]["used_elsewhere"] == "0.00"
    assert month["summary"]["used_elsewhere_say"] is None
    assert not [s for s in said if "less to spend" in s], said
    assert any(s.startswith("No purchase has a date this month") for s in said), said
    assert any(s.startswith("Next: from Dec 22") for s in said), said
    assert "nothing for today" not in text.lower()
    # the bill nobody confirmed is overdue and named, never paid
    assert "was due 2026-12-05, not paid in MITA" in text, text
    assert month["today_summary"] == said
    assert " ".join(said) in text
    # never a daily entry: no date of the month carries a budget's share
    for day in month["days"]:
        if day["date"] > month["today"]:
            assert day["planned_scheduled"] == "0.00", day
    assert not EVEN_SPLIT.search(text)


async def test_the_same_month_saved_mid_month(mcp, seed, connection):
    """Saved again on Dec 18: periods start that day (18–24, 25–31 for a
    weekly budget), nothing is held from a period before the plan existed,
    and MITA asks once about earlier spending."""
    user = await owner_like_user(mcp, seed, connection)
    # the plan is saved again on Dec 18 (no plan existed in ChatGPT before:
    # remove the old rows the way a first save on the 18th would find none)
    await connection.execute(
        text("DELETE FROM daily_plan WHERE user_id = :u"), {"u": user.id}
    )
    m = mcp.at(la(18))
    token = m.token(user)
    draft = await call(m, token, "preview_monthly_budget")
    await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    month = await call(m, token, "get_calendar_month")
    windows = month["windows"]
    assert windows["plan_started_on"] == "2026-12-18"
    routine = [w for w in windows["items"] if w["rationale_code"] == "weekly_staple"]
    assert routine and {(w["local_start"], w["local_end"]) for w in routine} == {
        ("2026-12-18", "2026-12-24"),
        ("2026-12-25", "2026-12-31"),
    }
    assert all(D(line["held"]) == 0 for line in windows["lines"])
    now = await call(m, token, "get_spending_now")
    assert not [s for s in now["say"] if "left from periods that ended" in s]
    assert windows["earlier_spending_question"]
    assert month["today_summary"] == now["say"]


async def test_bills_first_shrink_the_periods_and_it_is_said(mcp, seed):
    """A saved payment the plan does not hold leaves less to spend than the
    budgets show: the periods give way (``withheld``) and the answer says
    so once, with the cause and MITA's own figures."""
    user, m, token = await us_user(mcp, seed)
    await seed.scheduled(
        user,
        category="rent",
        amount=D("2000.00"),
        scheduled_date=date(2026, 12, 20),
        recurrence="monthly",
        origin="chatgpt",
        day_of_month=20,
    )
    month = await call(m, token, "get_calendar_month")
    withheld = sum((D(x["withheld"]) for x in month["windows"]["lines"]), D("0"))
    assert withheld > 0
    [fuel] = [w for w in open_windows(month) if w["line"] == FUEL]
    assert D(fuel["remaining"]) < D("50.00")
    assert fuel["limiting_factor"] == "bills_and_savings_first"
    said = (await call(m, token, "get_spending_now"))["say"]
    # the periods' part is within what every budget gives (reserves give too)
    assert withheld <= D(month["summary"]["used_elsewhere"]) == D("2000.00")
    [cause] = month["summary"]["used_elsewhere_because"]
    assert (cause["code"], cause["amount"]) == ("bills", "2000.00")
    [rent] = cause["lines"]
    assert (rent["category_label"], rent["amount"]) == ("Rent", "2000.00")
    reason = (
        "Rent needs $2,000.00 more than planned, so your budgets have $2,000.00 "
        "less to spend."
    )
    assert said.count(reason) == 1, said
    assert month["summary"]["used_elsewhere_say"] == reason
    assert_said(month, said)


async def test_a_legacy_layout_is_never_also_split_into_periods(mcp, seed):
    """A month laid out before line kinds existed (the app's onboarding, a
    rollover of such a month) keeps its stored amount on every date — the
    calendar has always drawn it. Its lines never get periods as well: the
    same money twice."""
    user = await seed.user(currency="USD", tz=LA, income="5200.00", country="US")
    days = [date(2026, 12, d) for d in range(1, 32)]
    lines = {"groceries": "420.00", "dining out": "210.00"}
    per_day: Dict[date, Dict[str, str]] = {d: {} for d in days}
    for category, amount in lines.items():
        for d, part in zip(days, split_amount_exactly(D(amount), len(days))):
            per_day[d][category] = str(part)
    for d in days:
        await seed.plan(user, d, per_day[d], stale_spent="0.00")
    m = mcp.at(la(18))
    token = m.token(user)
    month = await call(m, token, "get_calendar_month")
    laid = {
        c["category"] for c in month["categories"] if c["spending_type"] == "legacy"
    }
    assert laid == set(lines)
    assert month["windows"]["items"] == [] and month["windows"]["lines"] == []
    said = (await call(m, token, "get_spending_now"))["say"]
    assert any("laid out before MITA asked how you spend" in s for s in said), said
    assert not [s for s in said if s.startswith("No date yet")], said
    assert not [s for s in said if " through " in s], said


async def test_the_states_a_calendar_tells_apart(mcp, seed):
    """No plan; a plan with nothing recorded; monthly limits only."""
    user = await seed.user(currency="USD", tz=LA, income="5200.00", country="US")
    m = mcp.at(la(10))
    token = m.token(user)
    text, view = await text_and_data(m, token, "show_financial_calendar")
    assert "no saved plan" in text and view["plan_status"] == "not_generated"
    now = await call(m, token, "get_spending_now")
    assert now["available_now"] is None and now["say"] == []
    month = await call(m, token, "get_calendar_month")
    assert month["today_summary"] is None

    _user, m2, token2 = await us_user(mcp, seed)
    month = await call(m2, token2, "get_calendar_month")
    assert month["summary"]["total_spent"] == "0.00"
    for line in month["windows"]["lines"]:
        await call(
            m2,
            token2,
            "set_spending_windows",
            {"line": line["line"], "decision": "limit_only"},
        )
    said = (await call(m2, token2, "get_spending_now"))["say"]
    assert any(
        s == "Nothing is dated today and no period is open today." for s in said
    ), said
    assert all(
        "a monthly limit with no dates, as you chose" in s
        for s in said
        if s.startswith(("Fuel:", "Groceries:"))
    ), said


def test_dates_ahead_never_carry_a_share():
    """Sanity of the fixture: the legacy layout spreads every budget over
    every date — exactly what the calendar must never show as a date's
    amount."""
    parts = split_amount_exactly(D("200.00"), 31)
    assert sum(parts) == D("200.00") and parts[0] in (D("6.45"), D("6.46"))
    assert timedelta(days=1)

"""One purchase, one line (owner brief 2026-12-22, §3A).

A household said "coffee every day, fuel about once a week" and later set its
own lines for the same spending. MITA then held two records of one purchase:
the pattern on its own line, hidden behind the user's, and the user's line.
Found by following one statement through every surface:

* ``get_setup_status`` listed the hidden line as a second line of the plan;
* a user line dated by the pattern it takes over was "flexible" there, and its
  MITA-proposed dates were "days the user named" in the calendar;
* "coffee every day", said by MITA's name for a line the user calls something
  else, was kept on the hidden line and never reached the user's own;
* a limit with no dates, chosen later, lost to the older schedule at the next
  preview;
* "once a week, on Saturday or Sunday" dated both days.

One rule for every surface now (``spending_patterns.line_patterns``): the
user's own line speaks for the spending; what they said for the MITA line it
replaces is kept for it only while they said nothing else; the later choice
wins; what is unclear is one question.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.services.core.engine.spending_schedule import (
    SpendingPattern,
    dates_are_stated,
    describe,
    purchase_dates,
)
from tests_mcp.test_us_spending_cases import call, dec, person

D = Decimal
DAILY = {"kind": "planned", "frequency": "daily"}
ABOUT_WEEKLY = {"kind": "planned", "frequency": "weekly"}
FLEXIBLE = {"kind": "flexible"}
WEEKEND = {
    "kind": "planned",
    "frequency": "weekly",
    "weekdays": ["saturday", "sunday"],
}
NAMES = [("Coffee", "Fuel"), ("Кофе", "Бензин"), ("Morning espresso", "Gas station")]


def lines_for(coffee, fuel):
    return [
        {"label": coffee, "amount": "62.00", "replaces": ["coffee"]},
        {"label": fuel, "amount": "50.00", "replaces": ["transport gas"]},
    ]


async def save_plan(m, token, **arguments):
    draft = await call(m, token, "preview_monthly_budget", arguments)
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})
    return draft


def first_of_december(mcp, user):
    m = mcp.at(datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc))
    return m, m.token(user)


def setup_line(status, line):
    found = [x for x in status["spending"]["lines"] if x["category"] == line]
    assert len(found) == 1, status["spending"]["lines"]
    return found[0]


def of(payload, line):
    rows = payload.get("category_allocations") or payload["categories"]
    found = [x for x in rows if x["category"] == line]
    assert len(found) == 1, found
    return found[0]


# --- the pattern said for MITA's line, the money on the user's own ----------------


@pytest.mark.parametrize("coffee, fuel", NAMES)
@pytest.mark.parametrize("order", ["patterns_first", "lines_first"])
async def test_one_purchase_is_one_line_everywhere(mcp, seed, coffee, fuel, order):
    """Whatever the user calls the lines and whatever came first, every
    surface shows the user's two lines, once, with the schedule they gave."""
    user = await person(mcp, seed)
    m, token = first_of_december(mcp, user)
    said = {
        "patterns": [
            dict(DAILY, line="coffee"),
            dict(ABOUT_WEEKLY, line="transport gas"),
        ]
    }
    mine, gas = f"my:{coffee}", f"my:{fuel}"
    if order == "patterns_first":
        await call(m, token, "save_spending_patterns", said)
        draft = await save_plan(m, token, budget_lines=lines_for(coffee, fuel))
    else:
        await save_plan(m, token, budget_lines=lines_for(coffee, fuel))
        kept = await call(m, token, "save_spending_patterns", said)
        # kept on the user's own lines, and the saved plan is to be reviewed
        assert [s["category"] for s in kept["saved"]] == [mine, gas]
        assert [s["category_label"] for s in kept["saved"]] == [coffee, fuel]
        assert kept["plans_to_review"] == ["2026-12"]
        draft = await save_plan(m, token, month="2026-12")
    assert of(draft, mine)["pattern"] == "every day"
    assert of(draft, gas)["pattern"] == "about once a week (dates proposed by MITA)"

    status = await call(m, token, "get_setup_status")
    assert [x["category"] for x in status["spending"]["lines"]] == [mine, gas]
    assert setup_line(status, mine)["pattern"] == "every day"
    assert setup_line(status, mine)["pattern_stated"] is True
    assert setup_line(status, gas)["spending_type"] == "planned"
    assert status["spending"]["lines_without_pattern"] == []

    month = await call(m, token, "get_calendar_month")
    assert of(month, mine)["pattern"] == "every day"
    assert of(month, mine)["purchase_dates_stated"] is True
    line = of(month, gas)
    # MITA's dates for "about once a week" are never the user's days
    assert line["pattern"] == "about once a week (dates proposed by MITA)"
    assert line["purchase_dates_stated"] is False
    assert all(p["proposed"] for p in line["purchases"])
    cadence = {x["category"]: x["cadence"] for x in month["suggestions"]["lines"]}
    assert cadence[gas]["source"] == "proposed"
    assert cadence[mine]["source"] == "stated"

    now = await call(m, token, "get_spending_now")
    assert [i["line"] for i in now["items"]] == [mine]
    assert "coffee" not in {i["line"] for i in now["items"] + now["no_dates"]}


@pytest.mark.parametrize("order", ["mita_name_first", "own_choice_first"])
async def test_the_later_choice_wins_whatever_name_was_used(mcp, seed, order):
    """The user's own line set to "no dates" after "coffee every day" stays a
    limit; "coffee every day" said after it, by MITA's name, is a new choice
    for the user's line, never lost on the hidden one."""
    user = await person(mcp, seed)
    m, token = first_of_december(mcp, user)
    if order == "mita_name_first":
        await call(
            m,
            token,
            "save_spending_patterns",
            {"patterns": [dict(DAILY, line="coffee")]},
        )
        await save_plan(
            m,
            token,
            budget_lines=lines_for("Кофе", "Бензин"),
            spending_patterns=[dict(FLEXIBLE, line="Кофе")],
        )
        expected = "flexible (no purchase dates)"
    else:
        await save_plan(
            m,
            token,
            budget_lines=lines_for("Кофе", "Бензин"),
            spending_patterns=[dict(FLEXIBLE, line="Кофе")],
        )
        await call(
            m,
            token,
            "save_spending_patterns",
            {"patterns": [dict(DAILY, line="coffee")]},
        )
        expected = "every day"
    draft = await call(m, token, "preview_monthly_budget", {"month": "2026-12"})
    assert of(draft, "my:Кофе")["pattern"] == expected
    status = await call(m, token, "get_setup_status")
    assert [x["category"] for x in status["spending"]["lines"]] == [
        "my:Кофе",
        "my:Бензин",
    ]
    assert setup_line(status, "my:Кофе")["pattern"] == expected


async def test_a_pattern_in_a_preview_reaches_the_users_own_line(mcp, seed):
    """The same in the preview itself: "coffee" is the user's Кофе."""
    user = await person(mcp, seed)
    m, token = first_of_december(mcp, user)
    await save_plan(
        m,
        token,
        budget_lines=lines_for("Кофе", "Бензин"),
        spending_patterns=[dict(FLEXIBLE, line="Кофе")],
    )
    draft = await call(
        m,
        token,
        "preview_monthly_budget",
        {"spending_patterns": [dict(DAILY, line="coffee")]},
    )
    assert of(draft, "my:Кофе")["pattern"] == "every day"
    assert [c["category"] for c in draft["schedule_changes"]] == ["my:Кофе"]


async def test_a_limit_with_no_dates_is_not_undone_by_an_older_schedule(mcp, seed):
    """ "Coffee every day" was said on the 1st and never applied; on the 3rd
    the user chose a monthly limit with no dates. Adding a Gifts line on the
    5th does not bring the schedule back — nor does January."""
    user = await person(mcp, seed)
    m, token = first_of_december(mcp, user)
    await save_plan(m, token, budget_lines=lines_for("Coffee", "Fuel"))
    await call(
        m, token, "save_spending_patterns", {"patterns": [dict(DAILY, line="Coffee")]}
    )
    m = mcp.at(dec(3))
    token = m.token(user)
    await call(
        m, token, "set_spending_windows", {"line": "Coffee", "decision": "limit_only"}
    )
    m = mcp.at(dec(5))
    token = m.token(user)
    draft = await save_plan(
        m, token, budget_lines=[{"label": "Gifts", "amount": "40.00"}]
    )
    assert of(draft, "my:Coffee")["spending_type"] == "flexible"
    assert draft["schedule_changes"] == []
    month = await call(m, token, "get_calendar_month")
    assert month["windows"]["limit_only"] == ["my:Coffee"]
    assert of(month, "my:Coffee")["purchases"] == []
    january = await call(m, token, "preview_monthly_budget", {"month": "2027-01"})
    assert of(january, "my:Coffee")["spending_type"] == "flexible"
    # said once, with how to change it
    told = [w for w in january["warnings"] if w.startswith("Coffee:")]
    assert len(told) == 1 and "every day" in told[0]

    # asked for again, it is the later choice
    again = await call(
        m,
        token,
        "preview_monthly_budget",
        {"month": "2026-12", "spending_patterns": [dict(DAILY, line="Coffee")]},
    )
    assert of(again, "my:Coffee")["pattern"] == "every day"


@pytest.mark.parametrize("where", ["save_spending_patterns", "preview"])
async def test_the_same_schedule_said_again_is_the_later_choice(mcp, seed, where):
    """ "Every day" (never applied), then "just a limit", then "every day"
    again, in the same words: the schedule stands from then on — in this
    month's plan, in a later preview and in January."""
    user = await person(mcp, seed)
    m, token = first_of_december(mcp, user)
    await save_plan(m, token, budget_lines=lines_for("Coffee", "Fuel"))
    every_day = [dict(DAILY, line="Coffee")]
    await call(m, token, "save_spending_patterns", {"patterns": every_day})
    m = mcp.at(dec(3))
    token = m.token(user)
    await call(
        m, token, "set_spending_windows", {"line": "Coffee", "decision": "limit_only"}
    )
    m = mcp.at(dec(5))
    token = m.token(user)
    if where == "preview":
        await save_plan(m, token, month="2026-12", spending_patterns=every_day)
    else:
        await call(m, token, "save_spending_patterns", {"patterns": every_day})
        await save_plan(m, token, month="2026-12")
    m = mcp.at(dec(6))
    token = m.token(user)
    for month in ("2026-12", "2027-01"):
        draft = await call(m, token, "preview_monthly_budget", {"month": month})
        assert of(draft, "my:Coffee")["pattern"] == "every day", month
        assert not any("later answer" in w for w in draft["warnings"])
    shown = of(await call(m, token, "get_calendar_month"), "my:Coffee")
    assert (shown["pattern"], shown["spending_type"]) == ("every day", "planned")


async def test_refusing_periods_does_not_undo_a_schedule(mcp, seed):
    """ "No periods for coffee, please" is not "no dates for coffee": the
    days the user gave earlier are used at the next preview."""
    user = await person(mcp, seed)
    m, token = first_of_december(mcp, user)
    await save_plan(m, token, budget_lines=lines_for("Coffee", "Fuel"))
    await call(
        m, token, "save_spending_patterns", {"patterns": [dict(DAILY, line="Coffee")]}
    )
    m = mcp.at(dec(3))
    token = m.token(user)
    await call(
        m, token, "set_spending_windows", {"line": "Coffee", "decision": "reject"}
    )
    draft = await call(m, token, "preview_monthly_budget", {"month": "2026-12"})
    assert of(draft, "my:Coffee")["pattern"] == "every day"


async def test_a_limit_chosen_for_mitas_line_follows_the_users_own(mcp, seed):
    """ "Groceries every day" (never applied) and then "just a limit" were both
    said about MITA's Groceries line; the user's own Продукты takes its place
    with the later one."""
    user = await person(mcp, seed)
    m, token = first_of_december(mcp, user)
    await save_plan(m, token, spending_patterns=[dict(FLEXIBLE, line="groceries")])
    await call(
        m,
        token,
        "save_spending_patterns",
        {"patterns": [dict(DAILY, line="groceries")]},
    )
    m = mcp.at(dec(3))
    token = m.token(user)
    await call(
        m,
        token,
        "set_spending_windows",
        {"line": "groceries", "decision": "limit_only"},
    )
    own = {"label": "Продукты", "amount": "300.00", "replaces": ["groceries"]}
    draft = await call(
        m,
        token,
        "preview_monthly_budget",
        {"month": "2026-12", "budget_lines": [own]},
    )
    assert of(draft, "my:Продукты")["spending_type"] == "flexible"
    told = [w for w in draft["warnings"] if w.startswith("Продукты:")]
    assert len(told) == 1 and "every day" in told[0]


# --- what is unclear is one question ----------------------------------------------


async def test_two_schedules_behind_one_line_are_one_question(mcp, seed):
    """ "Bus every day" and "fuel about once a week", then one line for both:
    MITA does not pick; the line has no dates until the user says."""
    user = await person(mcp, seed)
    m, token = first_of_december(mcp, user)
    await call(
        m,
        token,
        "save_spending_patterns",
        {
            "patterns": [
                dict(DAILY, line="transport public"),
                dict(ABOUT_WEEKLY, line="transport gas"),
            ]
        },
    )
    draft = await call(
        m,
        token,
        "preview_monthly_budget",
        {
            "budget_lines": [
                {
                    "label": "Getting around",
                    "amount": "90.00",
                    "replaces": ["transport gas", "transport public"],
                }
            ]
        },
    )
    line = of(draft, "my:Getting around")
    assert line["spending_type"] == "flexible" and line["purchases"] == []
    asked = [w for w in draft["warnings"] if w.startswith("Getting around:")]
    assert len(asked) == 1
    assert "every day" in asked[0] and "about once a week" in asked[0]
    assert asked[0].count("?") == 1


@pytest.mark.parametrize(
    "said, words, asked",
    [
        # the same named day for both parts: both are bought on it
        (
            {"kind": "planned", "frequency": "weekly", "weekdays": ["wednesday"]},
            "every Wednesday",
            0,
        ),
        # one number of purchases is not a number for each part
        (ABOUT_WEEKLY, None, 1),
    ],
)
async def test_one_mita_line_split_into_two_of_the_users(mcp, seed, said, words, asked):
    """Groceries, then the user's own Produce and Meat instead: Groceries is
    no line of its own anywhere, and the preview, setup and the calendar say
    the same about the two."""
    user = await person(mcp, seed)
    m, token = first_of_december(mcp, user)
    await call(
        m,
        token,
        "save_spending_patterns",
        {"patterns": [dict(said, line="groceries", typical_amount="75.00")]},
    )
    own = [
        {"label": "Produce", "amount": "100.00", "replaces": ["groceries"]},
        {"label": "Meat", "amount": "80.00", "replaces": ["groceries"]},
    ]
    draft = await save_plan(m, token, budget_lines=own)
    status = await call(m, token, "get_setup_status")
    month = await call(m, token, "get_calendar_month")
    assert "groceries" not in [x["category"] for x in status["spending"]["lines"]]
    for name in ("Produce", "Meat"):
        line = f"my:{name}"
        questions = [w for w in draft["warnings"] if w.startswith(f"{name}:")]
        assert len(questions) == asked
        assert all(q.count("?") == 1 and "about once a week" in q for q in questions)
        # $75 was for the whole shop, not for each part
        assert of(draft, line)["typical_amount"] is None
        if words is None:
            assert of(draft, line)["spending_type"] == "flexible"
            assert setup_line(status, line)["pattern_stated"] is False
            assert of(month, line)["purchases"] == []
        else:
            assert of(draft, line)["pattern"] == words
            assert setup_line(status, line)["pattern"] == words
            assert of(month, line)["pattern"] == words
    # "groceries every Friday" now: which of the two is the user's to say
    result = await m.call(
        token,
        "save_spending_patterns",
        {
            "patterns": [
                {
                    "line": "groceries",
                    "kind": "planned",
                    "frequency": "weekly",
                    "weekdays": ["friday"],
                }
            ]
        },
    )
    assert result.is_error and "more than one" in result.content[0].text


async def test_an_older_hidden_statement_that_is_newer_is_asked_about(
    mcp, seed, connection
):
    """Accounts from before this rule can hold "coffee every day" on the
    hidden line, said AFTER the user's own line was set to no dates. The own
    line stands, and the preview asks once which is right."""
    from sqlalchemy import text

    user = await person(mcp, seed)
    m, token = first_of_december(mcp, user)
    await save_plan(
        m,
        token,
        budget_lines=lines_for("Кофе", "Бензин"),
        spending_patterns=[dict(FLEXIBLE, line="Кофе")],
    )
    await connection.execute(
        text(
            "INSERT INTO spending_patterns (user_id, line_key, kind, frequency, "
            "weekdays, days_of_month, source, confirmed_at, created_at, updated_at) "
            "VALUES (:u, 'coffee', 'planned', 'daily', '[]', '[]', "
            "'user_confirmed', :at, :at, :at)"
        ),
        {"u": user.id, "at": dec(4)},
    )
    await connection.commit()
    m = mcp.at(dec(5))
    token = m.token(user)
    draft = await call(m, token, "preview_monthly_budget", {"month": "2026-12"})
    assert of(draft, "my:Кофе")["spending_type"] == "flexible"
    asked = [w for w in draft["warnings"] if w.startswith("Кофе:")]
    assert len(asked) == 1 and asked[0].count("?") == 1
    assert "every day" in asked[0]
    status = await call(m, token, "get_setup_status")
    assert "coffee" not in [x["category"] for x in status["spending"]["lines"]]


# --- once a week, on Saturday or Sunday -------------------------------------------


def test_saturday_or_sunday_is_one_purchase_a_weekend():
    """One purchase each weekend, in every month of six years: never both
    days, no weekend counted twice across a month's end or left out."""
    pattern = SpendingPattern("planned", "weekly", weekdays=(5, 6)).validated()
    assert (pattern.frequency, pattern.weekdays) == ("weekly", (5, 6))
    weekends = set()
    for year in range(2026, 2032):
        for month in range(1, 13):
            for day in purchase_dates(pattern, year, month):
                assert day.weekday() in (5, 6)
                week = day.isocalendar()[:2]
                assert week not in weekends
                weekends.add(week)
    assert len(weekends) in (313, 314)  # every weekend of the six years
    assert dates_are_stated(pattern) is False  # the day is MITA's proposal
    assert describe(pattern) == (
        "once a week, on Saturday or Sunday (MITA proposes Sunday)"
    )
    # a purchase on each of several days is another thing, as before
    both = SpendingPattern("planned", "weekdays", weekdays=(5, 6))
    assert len(purchase_dates(both, 2026, 12)) == 8
    assert dates_are_stated(both) is True


async def test_saturday_or_sunday_is_asked_and_never_dated_twice(mcp, seed):
    user = await person(mcp, seed)
    m, token = first_of_december(mcp, user)
    kept = await call(
        m, token, "save_spending_patterns", {"patterns": [dict(WEEKEND, line="Fuel")]}
    )
    row = kept["saved"][0]
    assert row["pattern"] == "once a week, on Saturday or Sunday (MITA proposes Sunday)"
    assert row["purchase_dates_stated"] is False
    assert row["next_purchases"] == [
        "2026-12-06",
        "2026-12-13",
        "2026-12-20",
        "2026-12-27",
    ]
    asked = [n for n in kept["notes"] if "Saturday or Sunday" in n]
    assert len(asked) == 1 and asked[0].count("?") == 1

    draft = await call(
        m,
        token,
        "preview_monthly_budget",
        {
            "budget_lines": lines_for("Coffee", "Fuel")[1:],
            "spending_patterns": [dict(WEEKEND, line="Fuel")],
        },
    )
    fuel = of(draft, "my:Fuel")
    assert [(p["date"], p["amount"], p["proposed"]) for p in fuel["purchases"]] == [
        ("2026-12-06", "12.50", True),
        ("2026-12-13", "12.50", True),
        ("2026-12-20", "12.50", True),
        ("2026-12-27", "12.50", True),
    ]
    asked = [w for w in draft["warnings"] if "Saturday or Sunday" in w]
    assert len(asked) == 1 and asked[0].count("?") == 1
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})

    month = await call(m, token, "get_calendar_month")
    line = of(month, "my:Fuel")
    assert line["purchase_dates_stated"] is False
    assert {p["date"][-2:] for p in line["purchases"]} == {"06", "13", "20", "27"}

    # bought on the Saturday: that weekend is done, the Sunday asks for nothing
    m = mcp.at(dec(5))
    await call(
        m,
        m.token(user),
        "add_transaction",
        {
            "amount": "12.50",
            "category": "gas",
            "idempotency_key": "weekend-saturday-1",
        },
    )
    month = await call(m, m.token(user), "get_calendar_month")
    line = of(month, "my:Fuel")
    assert (line["spent"], line["remaining"]) == ("12.50", "37.50")
    total = sum(
        D(i["amount"])
        for d in month["suggestions"]["days"]
        for i in d["items"]
        if i["category"] == "my:Fuel"
    )
    assert total == D("37.50")

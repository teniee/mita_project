"""What a preview says when only WHEN money is spent changes (owner brief
2026-12-22, §2).

Found on staging: a saved plan with no regular payment in December, a flexible
Fuel line of $50 the user set, and a preview whose one change was "four times
a month". The amount stayed $50, ``changes`` was rightly empty — and the
preview explained the difference with "each saved bill is planned in full on
its due date (the saved plan spread some of them over other dates)", although
there was no bill at all. The other half: Coffee turned from a limit with no
dates into a purchase every day, with the same money on every date, and the
preview said nothing.

A preview now names the line whose schedule differs, what about it differs
(its kind, how often, its dates — or a bill's due dates) and that the amount
is the same; it gives no cause its data does not show. ``changes`` stays the
list of money changes only.

Fictional household: California, USD, Los Angeles, $5,200 a month after tax,
$500 savings, one person. The clock is fixed on December 22, 2026.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from tests_mcp.test_us_spending_cases import call, dec, key, person

D = Decimal
FUEL_50 = {"label": "Fuel", "amount": "50.00", "replaces": ["transport gas"]}
COFFEE_62 = {"label": "Coffee", "amount": "62.00", "replaces": ["coffee"]}
FOUR_TIMES = {"kind": "planned", "frequency": "times_per_month", "times_per_month": 4}
SATURDAYS = {"kind": "planned", "frequency": "weekly", "weekdays": ["saturday"]}
SUNDAYS = {"kind": "planned", "frequency": "weekly", "weekdays": ["sunday"]}
DAILY = {"kind": "planned", "frequency": "daily"}
# words only a preview with a bill whose dates really differ may use
BILL_WORDS = ("bill", "due date", "regular payment", "spread")


async def save_plan(m, token, **arguments):
    draft = await call(m, token, "preview_monthly_budget", arguments)
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})
    return draft


async def preview(m, token, **arguments):
    return await call(
        m, token, "preview_monthly_budget", {"month": "2026-12", **arguments}
    )


def schedule_of(draft, line):
    found = [c for c in draft["schedule_changes"] if c["category"] == line]
    assert len(found) == 1, draft["schedule_changes"]
    return found[0]


def says(draft) -> str:
    return " ".join(
        draft["warnings"] + [c["summary"] for c in draft["schedule_changes"]]
    )


def no_bill_is_blamed(draft):
    for text in draft["warnings"] + [c["summary"] for c in draft["schedule_changes"]]:
        lowered = text.lower()
        assert not any(word in lowered for word in BILL_WORDS), text


# --- the staging case -----------------------------------------------------------


async def test_a_new_schedule_is_named_and_no_bill_is_blamed(mcp, seed):
    """Fuel $50, a limit with no dates → four times a month. No bill exists:
    none is mentioned; the line, its schedule and its unchanged amount are."""
    user = await person(mcp, seed)
    m = mcp.at(dec(22))
    token = m.token(user)
    await save_plan(m, token, budget_lines=[FUEL_50])

    draft = await preview(m, token, spending_patterns=[dict(FOUR_TIMES, line="Fuel")])
    assert draft["fixed_obligations_total"] == "0.00"
    assert draft["changes"] == []  # money only, and no money changed
    no_bill_is_blamed(draft)

    change = schedule_of(draft, "my:Fuel")
    assert change["changed"] == ["line_type", "frequency", "dates"]
    assert change["amount"] == "50.00" and change["amount_unchanged"] is True
    assert change["before"] == {
        "spending_type": "flexible",
        "how": "a monthly limit with no purchase dates",
        "dates": [],
    }
    assert change["after"]["spending_type"] == "planned"
    assert change["after"]["how"] == "4 times a month (dates proposed by MITA)"
    fuel = next(c for c in draft["category_allocations"] if c["category"] == "my:Fuel")
    assert change["after"]["dates"] == [p["date"] for p in fuel["purchases"]]
    assert len(change["after"]["dates"]) == 4

    # said in words, once, with the amount kept
    told = [w for w in draft["warnings"] if w.startswith("Fuel: the monthly amount")]
    assert told == [change["summary"]]
    assert "stays $50.00" in change["summary"]
    assert "4 times a month" in change["summary"]


async def test_the_unchanged_preview_says_nothing_about_a_schedule(mcp, seed):
    user = await person(mcp, seed)
    m = mcp.at(dec(22))
    token = m.token(user)
    await save_plan(
        m,
        token,
        budget_lines=[FUEL_50],
        spending_patterns=[dict(SATURDAYS, line="Fuel")],
    )
    draft = await preview(m, token)
    assert draft["changes"] == [] and draft["schedule_changes"] == []
    assert draft["warnings"] == [
        "A plan for 2026-12 is already saved; saving this one replaces it, "
        "including days already past."
    ]


async def test_coffee_from_a_limit_to_every_day_is_said_with_equal_money(
    mcp, seed, connection
):
    """$62 as a limit and $62 as a purchase every day hold the same $2.00 on
    the same 31 dates: only the line's kind differs — and it is said."""
    user = await person(mcp, seed)
    m = mcp.at(datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc))
    token = m.token(user)
    await save_plan(m, token, budget_lines=[COFFEE_62])
    stored = await rows_of(connection, user, "my:Coffee")

    draft = await preview(m, token, spending_patterns=[dict(DAILY, line="Coffee")])
    assert draft["changes"] == []
    no_bill_is_blamed(draft)
    coffee = next(
        c for c in draft["category_allocations"] if c["category"] == "my:Coffee"
    )
    # the same money on the same dates as the plan already holds
    assert [(p["date"], p["amount"]) for p in coffee["purchases"]] == stored
    change = schedule_of(draft, "my:Coffee")
    assert change["changed"] == ["line_type", "frequency", "dates"]
    assert change["amount_unchanged"] is True
    assert change["after"]["how"] == "every day"
    assert "stays $62.00" in change["summary"] and "every day" in change["summary"]
    # and back: from every day to a limit with no dates
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})
    back = await preview(
        m, token, spending_patterns=[{"line": "Coffee", "kind": "flexible"}]
    )
    change = schedule_of(back, "my:Coffee")
    assert change["before"]["how"] == "every day"
    assert change["after"]["how"] == "a monthly limit with no purchase dates"
    assert change["after"]["dates"] == []
    assert back["changes"] == []


async def test_other_days_and_another_frequency_are_told_apart(mcp, seed):
    """Saturdays → Sundays: the dates and the days change, the kind does not.
    MITA's four dates → the same four dates named by the user: how often is
    said changes, no date moves."""
    user = await person(mcp, seed)
    m = mcp.at(datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc))
    token = m.token(user)
    await save_plan(
        m,
        token,
        budget_lines=[FUEL_50],
        spending_patterns=[dict(SATURDAYS, line="Fuel")],
    )
    draft = await preview(m, token, spending_patterns=[dict(SUNDAYS, line="Fuel")])
    change = schedule_of(draft, "my:Fuel")
    assert change["changed"] == ["frequency", "dates"]
    assert change["before"]["how"] == "every Saturday"
    assert change["before"]["dates"] == [
        "2026-12-05",
        "2026-12-12",
        "2026-12-19",
        "2026-12-26",
    ]
    assert change["after"]["how"] == "every Sunday"
    assert "Dec 5, Dec 12, Dec 19 and Dec 26" in change["summary"]
    assert "Dec 6, Dec 13, Dec 20 and Dec 27" in change["summary"]
    no_bill_is_blamed(draft)

    await save_plan(m, token, spending_patterns=[dict(FOUR_TIMES, line="Fuel")])
    month = await call(m, token, "get_calendar_month")
    fuel = next(c for c in month["categories"] if c["category"] == "my:Fuel")
    dates = [p["date"] for p in fuel["purchases"]]
    named = await preview(
        m,
        token,
        spending_patterns=[
            {
                "line": "Fuel",
                "kind": "planned",
                "frequency": "dates",
                "days_of_month": [int(d[-2:]) for d in dates],
            }
        ],
    )
    change = schedule_of(named, "my:Fuel")
    assert change["changed"] == ["frequency"]
    assert change["before"]["dates"] == change["after"]["dates"] == dates


async def test_money_and_schedule_changed_together_stay_apart(mcp, seed):
    """The amount is in ``changes``, the schedule in ``schedule_changes``; a
    new line is only a money change."""
    user = await person(mcp, seed)
    m = mcp.at(dec(22))
    token = m.token(user)
    await save_plan(m, token, budget_lines=[FUEL_50])
    draft = await preview(
        m,
        token,
        budget_lines=[
            {"label": "Fuel", "amount": "80.00"},
            {"label": "Gifts", "amount": "40.00"},
        ],
        spending_patterns=[dict(FOUR_TIMES, line="Fuel")],
    )
    assert [(c["category"], c["before"], c["after"]) for c in draft["changes"]] == [
        ("my:Fuel", "50.00", "80.00"),
        ("my:Gifts", None, "40.00"),
    ]
    assert [c["category"] for c in draft["schedule_changes"]] == ["my:Fuel"]
    change = schedule_of(draft, "my:Fuel")
    assert change["amount"] == "80.00" and change["amount_unchanged"] is False
    assert "$50.00" in change["summary"] and "$80.00" in change["summary"]
    assert "stays" not in change["summary"]


# --- a bill that really moves ----------------------------------------------------


async def car_loan(m, token):
    """The user's one regular payment, and their word that it is the only one."""
    await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": "Car loan",
            "amount": "270.00",
            "category": "transportation",
            "recurrence": "monthly",
            "day_of_month": 26,
            "idempotency_key": key(),
        },
    )
    await call(
        m,
        token,
        "update_financial_profile",
        {"setup_answers": [{"topic": "regular_payments", "answer": "described"}]},
    )


async def test_a_bill_that_really_moved_is_said_as_a_bill(mcp, seed):
    """The car loan's day corrected from the 26th to the 28th: that bill, by
    name, with both dates; nothing about any spending line."""
    user = await person(mcp, seed)
    m = mcp.at(dec(22))
    token = m.token(user)
    await car_loan(m, token)
    await save_plan(m, token, budget_lines=[FUEL_50])
    listed = await call(m, token, "get_recurring_expenses")
    ref = listed["scheduled_recurring"][0]["obligation_ref"]
    review = await call(
        m,
        token,
        "review_recurring_expense",
        {"obligation_ref": ref, "action": "correct", "day_of_month": 28},
    )
    await call(
        m,
        token,
        "apply_recurring_expense_review",
        {"review_token": review["review_token"], "idempotency_key": key()},
    )

    draft = await preview(m, token)
    assert draft["changes"] == []
    assert len(draft["schedule_changes"]) == 1
    change = draft["schedule_changes"][0]
    assert change["category"].startswith("bill:")
    assert change["category_label"] == "Car loan"
    assert change["changed"] == ["bill_dates"]
    assert change["before"]["spending_type"] == "bill"
    assert change["before"]["dates"] == ["2026-12-26"]
    assert change["after"]["dates"] == ["2026-12-28"]
    assert change["amount"] == "270.00" and change["amount_unchanged"] is True
    assert "Car loan" in change["summary"]
    assert "Dec 26" in change["summary"] and "Dec 28" in change["summary"]
    assert "Fuel" not in says(draft)


async def test_a_bill_that_did_not_move_is_never_mentioned(mcp, seed):
    """With a bill in the plan and only Fuel's schedule changed, the bill is
    still not the explanation."""
    user = await person(mcp, seed)
    m = mcp.at(dec(22))
    token = m.token(user)
    await car_loan(m, token)
    await save_plan(m, token, budget_lines=[FUEL_50])
    draft = await preview(m, token, spending_patterns=[dict(FOUR_TIMES, line="Fuel")])
    assert [c["category"] for c in draft["schedule_changes"]] == ["my:Fuel"]
    no_bill_is_blamed(draft)


# --- dates already past are proposals, never purchases ----------------------------


@pytest.mark.parametrize("first_saved", [1, 22])
async def test_past_proposed_dates_are_never_taken_for_purchases(
    mcp, seed, first_saved
):
    """Said on December 22 — whether the month's plan began that day or on
    the 1st: MITA's dates before today are proposals. Nothing is counted as
    bought or skipped: the preview asks once, their money is held for the
    answer and never moved onto the one date ahead."""
    user = await person(mcp, seed)
    m = mcp.at(datetime(2026, 12, first_saved, 18, 0, tzinfo=timezone.utc))
    token = m.token(user)
    await save_plan(m, token, budget_lines=[FUEL_50])

    m = mcp.at(dec(22))
    token = m.token(user)
    draft = await preview(m, token, spending_patterns=[dict(FOUR_TIMES, line="Fuel")])
    dates = schedule_of(draft, "my:Fuel")["after"]["dates"]
    past = [d for d in dates if d < "2026-12-22"]
    assert len(past) == 3
    asked = [w for w in draft["warnings"] if "are before today" in w]
    assert len(asked) == 1 and asked[0].startswith("Fuel: 3 of its 4 purchase dates")
    assert "Ask once before saving" in asked[0]
    assert "not purchases" in asked[0]
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})

    now = await call(m, token, "get_spending_now")
    assert now["spent_this_month"] == "0.00"  # nothing was bought
    assert now["question"].count("Fuel:") == 1
    assert "Dec 22" in now["question"]
    month = await call(m, token, "get_calendar_month")
    line = next(x for x in month["suggestions"]["lines"] if x["category"] == "my:Fuel")
    assert (line["held"], line["held_reason"]) == ("37.50", "before_plan_start")
    ahead = [
        (d["date"], i["amount"])
        for d in month["suggestions"]["days"]
        for i in d["items"]
        if i["category"] == "my:Fuel"
    ]
    assert ahead == [(dates[-1], "12.50")]  # its own share, not $50.00
    fuel = next(c for c in month["categories"] if c["category"] == "my:Fuel")
    assert fuel["spent"] == "0.00" and fuel["remaining"] == "50.00"


async def test_a_schedule_the_month_already_had_is_not_asked_about_again(mcp, seed):
    """Saturdays since December 1, nothing recorded: on the 22nd an unchanged
    save asks nothing new. Not recorded is not spent, so the $50.00 are all
    there; the Saturday ahead is still one of four and costs what it was
    planned at (2.13.2 put the whole month on it), the rest has no date."""
    user = await person(mcp, seed)
    m = mcp.at(datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc))
    token = m.token(user)
    await save_plan(
        m,
        token,
        budget_lines=[FUEL_50],
        spending_patterns=[dict(SATURDAYS, line="Fuel")],
    )
    m = mcp.at(dec(22))
    token = m.token(user)
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Gifts", "amount": "40.00"}],
        spending_patterns=[dict(SATURDAYS, line="Fuel")],
    )
    assert draft["schedule_changes"] == []
    assert not any("before today" in w for w in draft["warnings"])
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})
    month = await call(m, token, "get_calendar_month")
    ahead = [
        (d["date"], i["amount"])
        for d in month["suggestions"]["days"]
        for i in d["items"]
        if i["category"] == "my:Fuel"
    ]
    assert ahead == [("2026-12-26", "12.50")]
    line = next(x for x in month["suggestions"]["lines"] if x["category"] == "my:Fuel")
    assert (line["remaining"], line["held"]) == ("50.00", "37.50")
    assert (line["held_reason"], line["held_not_used"]) == ("not_used", "37.50")


async def test_recorded_spending_before_the_schedule_is_counted_not_asked(mcp, seed):
    """$20 of fuel recorded on December 5, the schedule said on the 22nd: the
    record is the fact, so nothing is held and nothing is asked."""
    user = await person(mcp, seed)
    m = mcp.at(datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc))
    token = m.token(user)
    await save_plan(m, token, budget_lines=[FUEL_50])
    m = mcp.at(dec(5))
    await call(
        m,
        m.token(user),
        "add_transaction",
        {"amount": "20.00", "category": "gas", "idempotency_key": key()},
    )
    m = mcp.at(dec(22))
    token = m.token(user)
    draft = await preview(m, token, spending_patterns=[dict(FOUR_TIMES, line="Fuel")])
    assert not any("Ask once before saving" in w for w in draft["warnings"])
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})
    now = await call(m, token, "get_spending_now")
    assert not (now["question"] or "").count("Fuel:")
    month = await call(m, token, "get_calendar_month")
    fuel = next(c for c in month["categories"] if c["category"] == "my:Fuel")
    assert (fuel["spent"], fuel["remaining"]) == ("20.00", "30.00")


async def rows_of(connection, user, line):
    from sqlalchemy import text

    rows = (
        await connection.execute(
            text(
                "SELECT date::date AS day, planned_amount FROM daily_plan "
                "WHERE user_id = :u AND category = :c ORDER BY date"
            ),
            {"u": user.id, "c": line},
        )
    ).all()
    return [(r.day.isoformat(), format(D(str(r.planned_amount)), ".2f")) for r in rows]

"""From one month to the next (owner brief 2026-12-22, §3B).

A plan first saved on December 22 holds amounts the user may have meant for
the rest of December — a short coffee limit, New Year's costs, the last
laptop instalment. January's preview carried every line on with one sentence
that named none of them, and a New Year's dinner dated January 1 came back on
February 1.

A preview now lists what it carries over, once, with the amounts, and asks
only about what is unclear. What the user said is for one month stays in that
month. MITA scales nothing and guesses nothing from a line's name.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import text

from tests_mcp.test_us_spending_cases import call, dec, key, person

COFFEE = {"label": "Coffee", "amount": "20.00", "replaces": ["coffee"]}
GROCERIES = {"label": "Groceries", "amount": "120.00", "replaces": ["groceries"]}
NEW_YEAR = {"label": "New Year", "amount": "150.00"}
DINNER = {"label": "New Year dinner", "amount": "80.00", "only_this_month": True}
ON_THE_FIRST = {
    "line": "New Year dinner",
    "kind": "planned",
    "frequency": "dates",
    "days_of_month": [1],
}


def at(year, month, day):
    return datetime(year, month, day, 18, 0, tzinfo=timezone.utc)


async def save_plan(m, token, **arguments):
    draft = await call(m, token, "preview_monthly_budget", arguments)
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})
    return draft


def amounts(draft):
    return {c["category"]: c["amount"] for c in draft["category_allocations"]}


def of(payload, line):
    rows = payload.get("category_allocations") or payload["categories"]
    found = [x for x in rows if x["category"] == line]
    assert len(found) == 1, found
    return found[0]


async def test_a_plan_begun_late_is_listed_and_asked_about_once(mcp, seed):
    """December from the 22nd: January keeps the amounts exactly, lists them
    in one place and asks one question about what they were for."""
    user = await person(mcp, seed)
    m = mcp.at(dec(22))
    token = m.token(user)
    await save_plan(m, token, budget_lines=[COFFEE, GROCERIES, NEW_YEAR])

    january = await call(m, token, "preview_monthly_budget", {"month": "2027-01"})
    assert amounts(january) == {
        "my:New Year": "150.00",
        "my:Groceries": "120.00",
        "my:Coffee": "20.00",
    }  # never scaled from ten days to thirty-one
    carried = january["carried_over"]
    assert carried["from_month"] == "2026-12"
    assert carried["plan_began"] == "2026-12-22"
    assert [
        (x["category_label"], x["amount"], x["reading"]) for x in carried["lines"]
    ] == [
        ("New Year", "150.00", "unclear"),
        ("Groceries", "120.00", "unclear"),
        ("Coffee", "20.00", "unclear"),
    ]
    assert carried["left_out"] == []
    assert carried["question"].count("?") == 1
    assert "Dec 22" in carried["question"] and "Dec 31" in carried["question"]
    told = [w for w in january["warnings"] if "continue in this month" in w]
    assert len(told) == 1
    for name, amount in (
        ("New Year", "$150.00"),
        ("Groceries", "$120.00"),
        ("Coffee", "$20.00"),
    ):
        assert f"{name} {amount}" in told[0]

    # answered: what the user sets again or takes out is no longer carried
    answered = await call(
        m,
        token,
        "preview_monthly_budget",
        {
            "month": "2027-01",
            "budget_lines": [{"label": "Coffee", "amount": "60.00"}],
            "remove_lines": ["New Year"],
        },
    )
    assert [x["category_label"] for x in answered["carried_over"]["lines"]] == [
        "Groceries"
    ]
    assert amounts(answered) == {"my:Groceries": "120.00", "my:Coffee": "60.00"}


async def test_a_whole_months_limits_are_confirmed_and_not_asked_about(mcp, seed):
    """A plan followed from the month's first day: its amounts are monthly
    limits. They are listed, and nothing is asked. A line kept through a
    second month is confirmed too."""
    user = await person(mcp, seed)
    m = mcp.at(at(2026, 12, 1))
    token = m.token(user)
    await save_plan(m, token, budget_lines=[COFFEE, GROCERIES])
    january = await call(m, token, "preview_monthly_budget", {"month": "2027-01"})
    carried = january["carried_over"]
    assert carried["plan_began"] is None and carried["question"] is None
    assert {x["reading"] for x in carried["lines"]} == {"monthly_limit"}

    # begun late, kept in January: in February it is the user's monthly limit
    other = await person(mcp, seed)
    m = mcp.at(dec(22))
    token = m.token(other)
    await save_plan(m, token, budget_lines=[COFFEE])
    await save_plan(m, token, month="2027-01")
    m = mcp.at(at(2027, 2, 1))
    february = await call(
        m, m.token(other), "preview_monthly_budget", {"month": "2027-02"}
    )
    assert february["carried_over"]["question"] is None
    assert amounts(february) == {"my:Coffee": "20.00"}


async def test_a_saved_month_carries_nothing_over(mcp, seed):
    user = await person(mcp, seed)
    m = mcp.at(dec(22))
    token = m.token(user)
    first = await save_plan(m, token, budget_lines=[COFFEE])
    assert first["carried_over"] is None  # the first month there is
    again = await call(m, token, "preview_monthly_budget", {"month": "2026-12"})
    assert again["carried_over"] is None


async def test_a_first_of_january_purchase_does_not_return_in_february(
    mcp, seed, connection
):
    """ "Dinner on January 1, $80, just this once": dated January 1 in
    January, today's purchase on that day, gone in February — line, date and
    pattern — with nothing else about January changed."""
    user = await person(mcp, seed)
    m = mcp.at(dec(22))
    token = m.token(user)
    await save_plan(m, token, budget_lines=[COFFEE])
    january = await save_plan(
        m,
        token,
        month="2027-01",
        budget_lines=[DINNER],
        spending_patterns=[ON_THE_FIRST],
    )
    line = of(january, "my:New Year dinner")
    assert line["only_this_month"] is True
    assert line["pattern"] == "only this month, on Jan 1"
    assert [(p["date"], p["amount"], p["proposed"]) for p in line["purchases"]] == [
        ("2027-01-01", "80.00", False)
    ]
    # its date belongs to January's plan, never to every month
    kept = (
        await connection.execute(
            text("SELECT line_key FROM spending_patterns WHERE user_id = :u"),
            {"u": user.id},
        )
    ).scalars()
    assert list(kept) == []

    m = mcp.at(at(2027, 1, 1))
    token = m.token(user)
    now = await call(m, token, "get_spending_now")
    assert [
        (i["line_label"], i["amount"], i["until"], i["source"])
        for i in now["items"]
        if i["kind"] == "planned_purchase"
    ] == [("New Year dinner", "80.00", "2027-01-01", "stated")]
    await call(
        m,
        token,
        "add_transaction",
        {
            "amount": "80.00",
            "budget_line": "New Year dinner",
            "idempotency_key": key(),
        },
    )
    # January saved again for another reason: still once, still on the 1st
    again = await save_plan(
        m,
        token,
        month="2027-01",
        budget_lines=[{"label": "Coffee", "amount": "60.00"}],
    )
    line = of(again, "my:New Year dinner")
    assert line["only_this_month"] is True
    assert [p["date"] for p in line["purchases"]] == ["2027-01-01"]
    assert again["schedule_changes"] == []

    m = mcp.at(at(2027, 2, 1))
    token = m.token(user)
    february = await save_plan(m, token, month="2027-02")
    assert "my:New Year dinner" not in amounts(february)
    assert [
        (x["category_label"], x["amount"]) for x in february["carried_over"]["left_out"]
    ] == [("New Year dinner", "80.00")]
    month = await call(m, token, "get_calendar_month")
    assert not any(c["category"] == "my:New Year dinner" for c in month["categories"])
    status = await call(m, token, "get_setup_status")
    assert [x["category"] for x in status["spending"]["lines"]] == ["my:Coffee"]


async def test_a_day_of_the_month_first_seen_last_month_is_asked_about(mcp, seed):
    """ "Dinner on the 1st" without "just this once": every month, or once?
    MITA cannot tell from the name; it asks, about that line only."""
    user = await person(mcp, seed)
    m = mcp.at(at(2027, 1, 1))
    token = m.token(user)
    await save_plan(
        m,
        token,
        budget_lines=[COFFEE, {"label": "New Year dinner", "amount": "80.00"}],
        spending_patterns=[ON_THE_FIRST],
    )
    m = mcp.at(at(2027, 2, 1))
    february = await call(
        m, m.token(user), "preview_monthly_budget", {"month": "2027-02"}
    )
    readings = {
        x["category_label"]: x["reading"] for x in february["carried_over"]["lines"]
    }
    assert readings == {"New Year dinner": "unclear", "Coffee": "monthly_limit"}
    question = february["carried_over"]["question"]
    assert "New Year dinner" in question and "Coffee" not in question


async def test_one_time_can_be_taken_back(mcp, seed):
    user = await person(mcp, seed)
    m = mcp.at(dec(22))
    token = m.token(user)
    await save_plan(
        m, token, budget_lines=[dict(COFFEE, only_this_month=True), GROCERIES]
    )
    january = await call(m, token, "preview_monthly_budget", {"month": "2027-01"})
    assert amounts(january) == {"my:Groceries": "120.00"}
    await save_plan(
        m,
        token,
        month="2026-12",
        budget_lines=[{"label": "Coffee", "amount": "20.00", "only_this_month": False}],
    )
    january = await call(m, token, "preview_monthly_budget", {"month": "2027-01"})
    assert amounts(january) == {"my:Groceries": "120.00", "my:Coffee": "20.00"}


async def test_the_last_instalment_counts_once_on_its_date(mcp, seed):
    """A monthly laptop payment on the 28th that ends after December: full in
    December on its date, nothing in January or February."""
    user = await person(mcp, seed)
    m = mcp.at(dec(22))
    token = m.token(user)
    await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": "Laptop",
            "amount": "35.00",
            "category": "other",
            "recurrence": "monthly",
            "day_of_month": 28,
            "idempotency_key": key(),
        },
    )
    listed = await call(m, token, "get_recurring_expenses")
    review = await call(
        m,
        token,
        "review_recurring_expense",
        {
            "obligation_ref": listed["scheduled_recurring"][0]["obligation_ref"],
            "action": "stop_from",
            "effective_from": "2026-12-29",
        },
    )
    await call(
        m,
        token,
        "apply_recurring_expense_review",
        {"review_token": review["review_token"], "idempotency_key": key()},
    )
    await call(
        m,
        token,
        "update_financial_profile",
        {"setup_answers": [{"topic": "regular_payments", "answer": "described"}]},
    )
    december = await save_plan(m, token, budget_lines=[COFFEE])
    assert [
        (o["name"], o["amount"], o["due_dates"]) for o in december["fixed_obligations"]
    ] == [("Laptop", "35.00", ["2026-12-28"])]
    january = await save_plan(m, token, month="2027-01")
    assert january["fixed_obligations"] == []
    m = mcp.at(at(2027, 2, 1))
    february = await call(
        m, m.token(user), "preview_monthly_budget", {"month": "2027-02"}
    )
    assert february["fixed_obligations"] == []


async def test_the_months_rollover_leaves_a_one_time_line_out(mcp, seed, connection):
    """The app's month rollover copies the same plan: it keeps the rule."""
    from sqlalchemy.orm import Session

    from app.services.monthly_plan_service import ensure_month_plan, month_base_plan

    user = await person(mcp, seed)
    m = mcp.at(dec(22))
    token = m.token(user)
    await save_plan(
        m, token, budget_lines=[COFFEE, dict(DINNER, label="Holiday dinner")]
    )

    def roll(sync_connection):
        with Session(
            bind=sync_connection, join_transaction_mode="create_savepoint"
        ) as db:
            result = ensure_month_plan(db, user.id, 2027, 1)
            return result.source, {
                line for _day, line in month_base_plan(db, user.id, 2027, 1)
            }

    source, lines = await connection.run_sync(roll)
    assert source == "rollover"
    assert "my:Coffee" in lines and "my:Holiday dinner" not in lines

"""Spending with no budget line is said to be that, never an old budget (2.13.2).

A flat tire on December 14: $60.00 of Transport in a budget saved on December
1, in the current version, with no Transport line. MITA 2.13.1 answered
"Transport: this month was laid out before MITA asked how you spend, so its
plan keeps an amount on every date for them. Saving the month again replaces
that with what you say." Every part of it was false. The ledger keeps such
spending on a row of its own and moves money onto it from the budgets ahead;
the calendar took every line with no kind of its own for a month laid out
before 2.7.0.

What tells the two apart is the reviewed plan (``MonthPlan.base``): a line of
an old month has money there, an unplanned expense never does. The message for
months that really are old stays, and names their own lines only.

No figure moves: the same totals, the same money left, the same dates.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

import pytest

from tests_mcp.conftest import structured
from tests_mcp.test_described_spending import (
    call,
    key,
    line_of,
    on,
    person,
    preview,
    save,
)
from tests_mcp.test_money_consistency import (
    NOW,
    base_month,
    look,
    pay,
    pay_bills_on_time,
    plan_rows,
    spend,
)

D = Decimal
TODAY = date(2026, 12, 14)
OLD_LAYOUT = "laid out before MITA asked"
GROCERIES = dict(
    line="groceries",
    kind="planned",
    frequency="weekly",
    weekdays=["saturday"],
    typical_amount="110.00",
)
DINING = dict(
    line="dining out",
    kind="planned",
    frequency="weekly",
    weekdays=["friday"],
    typical_amount="70.00",
)
YOGA = {"label": "Yoga", "amount": "100.00"}


async def december(mcp, seed, **arguments):
    """The plan saved on December 1, today December 14."""
    m, token, user = await person(mcp, seed)
    draft = await preview(
        m,
        token,
        **{
            "budget_lines": [YOGA],
            "spending_patterns": [GROCERIES, DINING],
            **arguments,
        },
    )
    await save(m, token, draft)
    m = mcp.at(on(2026, 12, 14))
    return m, m.token(user), user


async def tire(m, token, category="transportation", amount="60.00", **more):
    out = await call(
        m,
        token,
        "add_transaction",
        {
            "amount": amount,
            "category": category,
            "merchant": "Tire shop",
            "idempotency_key": key(),
            **more,
        },
    )
    return out["transactions"][0]["ref"]


async def words(m, token) -> str:
    """Everything MITA says about the month: the chat's sentences, the
    calendar's text and both tool answers."""
    shown = await m.call(token, "show_financial_calendar", {})
    return json.dumps(
        [
            await call(m, token, "get_spending_now"),
            await call(m, token, "get_calendar_month"),
            shown.content[0].text,
            structured(shown),
            (shown.meta or {}),
        ],
        default=str,
    )


# a category the plan has no line for, however it is stored: one no budget line
# goes with, one of MITA's lines the plan leaves out, one paired with such a
# line, a bill's category with no saved payment
@pytest.mark.parametrize(
    "category",
    ["transportation", "shopping", "clothing", "gas", "utilities", "travel", "other"],
)
async def test_an_unplanned_expense_is_never_called_an_old_budget(
    mcp, seed, connection, category
):
    m, token, user = await december(mcp, seed)
    before = await look(m, token, connection, user, month=12, today=TODAY)
    await tire(m, token, category)
    assert OLD_LAYOUT not in await words(m, token)

    seen = await look(m, token, connection, user, month=12, today=TODAY)
    # no money made or lost: 60.00 spent, 60.00 less to spend
    assert seen.summary["total_planned"] == before.summary["total_planned"]
    assert D(seen.summary["total_spent"]) == D("60.00")
    assert D(seen.summary["left_to_spend"]) == D(before.summary["left_to_spend"]) - D(
        "60.00"
    )

    line = seen.line(category)
    assert (line["spending_type"], line["source"]) == ("unplanned", None)
    assert (line["spent"], line["purchases"], line["pattern"]) == ("60.00", [], None)
    status = line_of(seen.status, line["category"])
    assert (status["state"], status["source"], status["percent_used"]) == (
        "unplanned_spending",
        None,
        None,
    )
    assert (status["planned"], status["spent"]) == (line["planned"], line["spent"])
    # nothing was scheduled on the day, and nothing is asked about it
    day = seen.day(14)
    assert day["planned_scheduled"] == "0.00" and day["purchases"] == []
    assert D(day["planned"]) == D(day["planned_flexible"])
    at_risk = {c["category"] for c in seen.forecast["categories_at_risk"]}
    assert line["category"] not in at_risk
    for part in ("suggestions", "windows"):
        named = [x.get("category") or x["line"] for x in seen.cal[part]["lines"]]
        assert line["category"] not in named, part
    # the other lines are what they were
    kinds = {c["category"]: c["spending_type"] for c in before.cal["categories"]}
    assert "legacy" not in kinds.values()
    after = {c["category"]: c["spending_type"] for c in seen.cal["categories"]}
    assert after == {**kinds, line["category"]: "unplanned"}


async def test_what_other_budgets_cannot_cover_is_still_a_warning(
    mcp, seed, connection
):
    """$1,500.00 of repairs is more than the other budgets can give. The part
    nobody covered keeps the line among the categories at risk, as it always
    was there; the tire above, covered in full, is not."""
    m, token, user = await december(mcp, seed)
    await tire(m, token, amount="1500.00")
    seen = await look(m, token, connection, user, month=12, today=TODAY)
    line = seen.line("transportation")
    assert (line["spending_type"], line["spent"]) == ("unplanned", "1500.00")
    covered = D(line["planned"])
    assert D(0) < covered < D("1500.00")
    assert D(line["remaining"]) == covered - D("1500.00")
    [risk] = [
        c
        for c in seen.forecast["categories_at_risk"]
        if c["category"] == "transportation"
    ]
    assert (risk["monthly_planned"], risk["monthly_spent"]) == (
        line["planned"],
        "1500.00",
    )
    assert risk["days_until_exhausted"] == 0
    status = line_of(seen.status, "transportation")
    assert (status["state"], status["remaining"]) == (
        "unplanned_spending",
        line["remaining"],
    )
    assert OLD_LAYOUT not in await words(m, token)


async def test_correcting_and_deleting_it_puts_every_budget_back(mcp, seed, connection):
    m, token, user = await december(mcp, seed)
    rows = await plan_rows(connection, user, 12)
    before = await look(m, token, connection, user, month=12, today=TODAY)
    ref = await tire(m, token)
    for change, amount, category in (
        ({"amount": "75.50"}, "75.50", "transportation"),
        ({"category": "pets"}, "75.50", "pets"),
        ({"date": "2026-12-10"}, "75.50", "pets"),
        ({"category": "groceries"}, "75.50", "groceries"),
        ({"category": "transportation", "amount": "60.00"}, "60.00", "transportation"),
    ):
        await call(m, token, "update_transaction", {"ref": ref, **change})
        seen = await look(m, token, connection, user, month=12, today=TODAY)
        assert seen.summary["total_planned"] == before.summary["total_planned"]
        assert seen.summary["total_spent"] == amount
        line = seen.line(category)
        assert line["spent"] == amount
        assert line["spending_type"] == (
            "planned" if category == "groceries" else "unplanned"
        )
        spent_on = [c["category"] for c in seen.cal["categories"] if D(c["spent"])]
        assert spent_on == [line["category"]]
        assert OLD_LAYOUT not in await words(m, token)
        history = await call(
            m, token, "get_spending_history", {"months": 1, "category": category}
        )
        assert history["months"][-1]["total_spent"] == amount, history
    await call(m, token, "delete_transaction", {"ref": ref})
    assert await plan_rows(connection, user, 12) == rows
    after = await look(m, token, connection, user, month=12, today=TODAY)
    assert (after.cal, after.status, after.forecast) == (
        before.cal,
        before.status,
        before.forecast,
    )


async def test_an_unplanned_expense_stays_in_its_month(mcp, seed, connection):
    """January's preview and the app's month change have no Transport line and
    every budget its full amount again."""
    from sqlalchemy.orm import Session

    from app.services.monthly_plan_service import ensure_month_plan, month_base_plan

    m, token, user = await december(mcp, seed)
    expected = await preview(m, token, month="2027-01")
    await tire(m, token, amount="150.00")
    january = await preview(m, token, month="2027-01")
    assert {c["category"]: c["amount"] for c in january["category_allocations"]} == {
        c["category"]: c["amount"] for c in expected["category_allocations"]
    }

    def roll(sync_connection):
        with Session(
            bind=sync_connection, join_transaction_mode="create_savepoint"
        ) as db:
            assert ensure_month_plan(db, user.id, 2027, 1).source == "rollover"
            totals = {}
            for (_day, line), amount in month_base_plan(db, user.id, 2027, 1).items():
                totals[line] = totals.get(line, D(0)) + amount
            return totals

    rolled = await connection.run_sync(roll)
    # $110 every Saturday and $70 every Friday: four of each in December, five
    # in January, for the app as for the preview
    assert (rolled["groceries"], rolled["dining out"], rolled["my:Yoga"]) == (
        D("550.00"),
        D("350.00"),
        D("100.00"),
    )
    assert {line: str(amount) for line, amount in rolled.items()}.items() >= {
        c["category"]: c["amount"] for c in expected["category_allocations"]
    }.items()
    assert "transportation" not in rolled
    # the ended month still says what it was
    m = mcp.at(on(2027, 1, 2))
    seen = await look(
        m, m.token(user), connection, user, month=12, today=date(2027, 1, 2)
    )
    assert seen.line("transportation")["spending_type"] == "unplanned"
    assert seen.day(14)["planned_scheduled"] == "0.00"


async def test_spending_on_a_line_taken_out_of_the_budget(mcp, seed, connection):
    """Yoga had $100.00 and $30.00 recorded; then the user takes the line
    out. The spending stays, on a line the budget no longer has."""
    m, token, user = await december(mcp, seed)
    await call(
        m,
        token,
        "add_transaction",
        {"amount": "30.00", "budget_line": "Yoga", "idempotency_key": key()},
    )
    draft = await preview(m, token, month="2026-12", remove_lines=["Yoga"])
    await save(m, token, draft)
    seen = await look(m, token, connection, user, month=12, today=TODAY)
    line = seen.line("my:Yoga")
    assert (line["spending_type"], line["source"], line["spent"]) == (
        "unplanned",
        None,
        "30.00",
    )
    assert OLD_LAYOUT not in await words(m, token)


async def test_a_bill_saved_after_the_plan_is_a_bill(mcp, seed, connection):
    m, token, user = await december(mcp, seed)
    await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": "Gym",
            "amount": "30.00",
            "category": "subscriptions",
            "recurrence": "monthly",
            "day_of_month": 16,
            "idempotency_key": key(),
        },
    )
    await pay(m, token, 14, "30.00", "subscriptions", month=12, merchant="Gym")
    seen = await look(m, token, connection, user, month=12, today=TODAY)
    [bill] = [b for b in seen.cal["bills"] if b["name"] == "Gym"]
    assert (bill["state"], bill["in_plan"]) == ("paid", False)
    [line] = [
        c
        for c in seen.cal["categories"]
        if D(c["spent"]) and c["group"] == "commitment"
    ]
    assert (line["category_label"], line["spending_type"], line["source"]) == (
        "Gym",
        "obligation",
        None,
    )
    assert seen.day(14)["planned_scheduled"] == "0.00"
    assert OLD_LAYOUT not in await words(m, token)


async def test_money_set_aside_for_a_goal_is_savings(mcp, seed, connection):
    m, token, user = await december(mcp, seed)
    await call(
        m,
        token,
        "create_savings_goal",
        {
            "title": "Trip",
            "target_amount": "1200.00",
            "target_date": "2027-12-31",
            "category": "travel",
            "idempotency_key": key(),
        },
    )
    seen = await look(m, token, connection, user, month=12, today=TODAY)
    aside = {
        c["category_label"]: (c["spending_type"], c["source"])
        for c in seen.cal["categories"]
        if c["group"] == "set_aside"
    }
    assert aside == {
        "Savings": ("set_aside", "savings"),
        "Set aside for goals": ("set_aside", "savings"),
    }


async def test_no_period_for_it_and_the_reason_is_true(mcp, seed):
    m, token, _ = await december(mcp, seed)
    await tire(m, token)
    for arguments in (
        {"decision": "limit_only"},
        {"decision": "reject"},
        {"decision": "accept"},
        {
            "decision": "change",
            "windows": [
                {"start": "2026-12-14", "end": "2026-12-31", "amount": "60.00"}
            ],
        },
    ):
        refused = await m.call(
            token, "set_spending_windows", {"line": "Transport", **arguments}
        )
        assert refused.is_error
        said = refused.content[0].text
        assert OLD_LAYOUT.split(" MITA")[0] not in said, said
        assert "Transport" in said and "no budget line" in said, said


async def test_spending_in_a_month_with_no_budget_at_all(mcp, seed, connection):
    m, token, user = await person(mcp, seed)
    await tire(m, token)
    seen = await look(m, token, connection, user, month=12, today=date(2026, 12, 1))
    assert seen.cal["plan_status"] == "not_generated"
    assert seen.line("transportation")["spending_type"] == "unplanned"
    assert line_of(seen.status, "transportation")["state"] == "unplanned_spending"


# --- a month that really is old ------------------------------------------------------


async def test_an_old_month_keeps_its_message_for_its_own_lines(mcp, seed, connection):
    """October 2026 as the app laid it out before 2.7.0 (no line kinds):
    Groceries every day, Dining out on Saturdays. The sentence stays word for
    word, with and without an unplanned expense."""
    user = await base_month(seed)
    m = mcp.at(NOW)
    token = m.token(user)
    await pay_bills_on_time(m, token)

    async def sentences():
        now = (await call(m, token, "get_spending_now"))["say"]
        month = await call(m, token, "get_calendar_month")
        assert month["today_summary"] == now
        return [s for s in now if OLD_LAYOUT in s], month

    said, before = await sentences()
    assert said == [
        "Groceries and Dining out: this month was laid out before MITA asked how "
        "you spend, so its plan keeps an amount on every date for them. Saving the "
        "month again replaces that with what you say."
    ]
    assert {c["spending_type"] for c in before["categories"]} == {"legacy"}
    scheduled = {d["date"]: d["planned_scheduled"] for d in before["days"]}

    await spend(m, token, 19, "15.00", "transportation")
    again, month = await sentences()
    assert again == said
    seen = await look(m, token, connection, user)
    kinds = {c["category"]: c["spending_type"] for c in month["categories"]}
    assert kinds.pop("transportation") == "unplanned"
    assert set(kinds.values()) == {"legacy"}
    # the day keeps its own layout: 10.00 of groceries, not the 15.00 moved there
    assert seen.day(19)["planned_scheduled"] == scheduled["2026-10-19"] == "10.00"
    refused = await m.call(
        token, "set_spending_windows", {"line": "groceries", "decision": "limit_only"}
    )
    assert refused.is_error and "laid out before" in refused.content[0].text

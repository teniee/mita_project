"""F-2: an expense counts on the budget line it belongs to (release blocker,
owner brief 2026-12-09; ``app/services/expense_lines.py``).

Fuel is recorded under the expense category ``gas``; MITA's plan line for it
is ``transport gas`` — or the user's own "Fuel" line (``my:Fuel``) that
replaces it. Before this rule the ledger accrued the €70 on a ``gas`` line
with no plan behind it: the rebalancer covered it from Entertainment, Hobbies
and Dining out (90.00 → 52.30, 48.00 → 40.78, 60.00 → 34.92), the Fuel line
still showed its whole €200 left, and the calendar suggested 66.67 + 66.67 +
66.66 more fuel on the Saturdays ahead. Every figure below is the owner's
acceptance example (€200 of fuel, every Saturday, €70 recorded on Saturday
5 December 2026), through the real MCP tools.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.services import expense_lines
from app.services.core.engine import expense_tracker
from app.services.expense_lines import LineMap, line_map, mita_line_of
from tests_mcp.test_economic_personalization import call, person, save

D = Decimal
# Monday 7 December 2026, 12:00 in Sofia
MONDAY = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)
SATURDAYS = ["2026-12-05", "2026-12-12", "2026-12-19", "2026-12-26"]
WEEKLY_SATURDAY = {"kind": "planned", "frequency": "weekly", "weekdays": ["saturday"]}
MITA_FUEL = {
    "spending_patterns": [
        dict(WEEKLY_SATURDAY, line="transport gas", typical_amount="50.00")
    ]
}
OWN_FUEL = {
    "budget_lines": [
        {"label": "Fuel", "amount": "200.00", "replaces": ["transport gas"]}
    ],
    "spending_patterns": [dict(WEEKLY_SATURDAY, line="Fuel")],
}


def lines_of(status):
    return {c["category"]: c for c in status["categories"]}


def planned_of(status):
    return {c["category"]: c["planned"] for c in status["categories"]}


def suggested_days(month, line):
    return [
        (day["date"], item["amount"], item["source"])
        for day in month["suggestions"]["days"]
        for item in day["items"]
        if item["category"] == line
    ]


async def plan_rows(connection, user):
    rows = await connection.execute(
        text(
            "SELECT category, sum(planned_amount), sum(spent_amount), "
            "bool_or(plan_json ? '_mita_realtime_adjustment_v1') "
            "FROM daily_plan WHERE user_id = :u GROUP BY category"
        ),
        {"u": user.id},
    )
    return {c: (D(str(p)), D(str(s)), moved) for c, p, s, moved in rows}


async def fuel_month(mcp, seed, draft_args, expense):
    """Plan December with €200 of fuel every Saturday, then record €70 of
    fuel on Saturday the 5th (seen on Monday the 7th)."""
    user, m, token = await person(mcp, seed, income=1500)
    draft = await call(m, token, "preview_monthly_budget", draft_args)
    await save(m, token, draft)
    before = await call(m, token, "get_budget_status")
    monday = mcp.at(MONDAY)
    recorded = await call(
        monday,
        token,
        "add_transaction",
        dict(expense, amount="70.00", date="2026-12-05", idempotency_key="fuel-12-05"),
    )
    assert recorded["status"] == "recorded", recorded
    return user, monday, token, before


async def assert_fuel_130_left(monday, token, line, before):
    status = await call(monday, token, "get_budget_status")
    fuel = lines_of(status)[line]
    assert (fuel["planned"], fuel["spent"], fuel["remaining"]) == (
        "200.00",
        "70.00",
        "130.00",
    )
    assert fuel["category_label"] == "Fuel"
    # no separate line for the expense category, and no other line lost money
    assert "gas" not in lines_of(status)
    assert {k: v for k, v in planned_of(status).items() if k != line} == {
        k: v for k, v in planned_of(before).items() if k != line
    }
    assert not any("moved" in note.lower() for note in status["notes"])

    month = await call(monday, token, "get_calendar_month")
    shown = {c["category"]: c for c in month["categories"]}[line]
    assert (shown["planned"], shown["spent"], shown["remaining"]) == (
        "200.00",
        "70.00",
        "130.00",
    )
    # what is left is suggested on the Saturdays ahead: the plan's own
    # settlement (20.00 over on the 5th comes out of the next Saturday),
    # never an even 66.67 and never more than the 130.00 left
    assert suggested_days(month, line) == [
        ("2026-12-12", "30.00", "stated"),
        ("2026-12-19", "50.00", "stated"),
        ("2026-12-26", "50.00", "stated"),
    ]
    by_line = {item["category"]: item for item in month["suggestions"]["lines"]}
    assert (by_line[line]["remaining"], by_line[line]["suggested"]) == (
        "130.00",
        "130.00",
    )
    assert "gas" not in by_line

    forecast = await call(monday, token, "get_budget_forecast")
    risky = {c["category"]: c for c in forecast["categories_at_risk"]}
    assert "gas" not in risky
    if line in risky:
        assert (risky[line]["monthly_planned"], risky[line]["monthly_spent"]) == (
            "200.00",
            "70.00",
        )
    return status, month


async def test_fuel_recorded_as_gas_counts_on_mitas_fuel_line(mcp, seed, connection):
    user, monday, token, before = await fuel_month(
        mcp, seed, MITA_FUEL, {"category": "gas"}
    )
    assert lines_of(before)["transport gas"]["planned"] == "200.00"
    await assert_fuel_130_left(monday, token, "transport gas", before)
    rows = await plan_rows(connection, user)
    # stored: the Fuel line's rows hold the spending; no 'gas' row; nothing
    # redistributed
    assert rows["transport gas"][:2] == (D("200.00"), D("70.00"))
    assert "gas" not in rows
    assert not any(moved for *_x, moved in rows.values())
    # the expense itself is unchanged: category 'gas', €70 on the 5th
    listed = (await call(monday, token, "list_transactions"))["transactions"]
    assert [(t["date"], t["amount"], t["category"]) for t in listed] == [
        ("2026-12-05", "70.00", "gas")
    ]


async def test_fuel_recorded_as_gas_counts_on_the_users_own_fuel_line(
    mcp, seed, connection
):
    user, monday, token, before = await fuel_month(
        mcp, seed, OWN_FUEL, {"category": "gas"}
    )
    assert lines_of(before)["my:Fuel"]["planned"] == "200.00"
    status, month = await assert_fuel_130_left(monday, token, "my:Fuel", before)
    rows = await plan_rows(connection, user)
    assert rows["my:Fuel"][:2] == (D("200.00"), D("70.00"))
    assert "gas" not in rows and "transport gas" not in rows
    assert not any(moved for *_x, moved in rows.values())


async def test_gas_or_the_users_line_give_the_same_month(mcp, seed, connection):
    """Recording the fuel as 'gas' or on the user's 'Fuel' line is the same
    spending: the same status, calendar and suggestions to the cent."""
    _u1, m1, t1, _b1 = await fuel_month(mcp, seed, OWN_FUEL, {"category": "gas"})
    _u2, m2, t2, _b2 = await fuel_month(mcp, seed, OWN_FUEL, {"budget_line": "Fuel"})
    for tool in ("get_budget_status", "get_calendar_month", "get_budget_forecast"):
        one, two = await call(m1, t1, tool), await call(m2, t2, tool)
        for result in (one, two):
            result.pop("notes", None)
            # which stored codes the line adds up: 'gas' is named where the
            # expense was recorded as gas — the figures are the same
            for line in result.get("categories", []):
                line.pop("category_codes", None)
        assert one == two, tool
    status = await call(m1, t1, "get_budget_status")
    assert lines_of(status)["my:Fuel"]["category_codes"] == ["gas", "my:Fuel"]


async def test_a_new_users_line_takes_fuel_recorded_before_it(mcp, seed, connection):
    """The user records fuel, THEN saves a budget with their own Fuel line:
    the save's rebuild already counts the earlier €70 on that line (the
    line's replacements are written before the month is rebuilt)."""
    user, m, token = await person(mcp, seed, income=1500)
    monday = mcp.at(MONDAY)
    await call(
        monday,
        token,
        "add_transaction",
        {
            "amount": "70.00",
            "category": "gas",
            "date": "2026-12-05",
            "idempotency_key": "fuel-early",
        },
    )
    draft = await call(monday, token, "preview_monthly_budget", OWN_FUEL)
    await save(monday, token, draft)
    status = await call(monday, token, "get_budget_status")
    fuel = lines_of(status)["my:Fuel"]
    assert (fuel["planned"], fuel["spent"], fuel["remaining"]) == (
        "200.00",
        "70.00",
        "130.00",
    )
    rows = await plan_rows(connection, user)
    assert "gas" not in rows
    assert not any(moved for *_x, moved in rows.values())


@pytest.mark.parametrize(
    "category,line",
    [
        ("dining", "dining out"),
        ("entertainment", "entertainment events"),
        ("public_transport", "transport public"),
        ("healthcare", "out of pocket medical"),
        ("groceries", "groceries"),
    ],
)
async def test_each_paired_category_counts_on_its_line(
    mcp, seed, connection, category, line
):
    """A flexible budget (nothing said about how it is spent): the expense
    counts on its line, which keeps its own money — no other line pays."""
    user, m, token = await person(mcp, seed, income=1500)
    await save(m, token, await call(m, token, "preview_monthly_budget"))
    before = await call(m, token, "get_budget_status")
    planned = D(lines_of(before)[line]["planned"])
    await call(
        mcp.at(MONDAY),
        token,
        "add_transaction",
        {
            "amount": "12.34",
            "category": category,
            "date": "2026-12-05",
            "idempotency_key": f"pair-{category}",
        },
    )
    after = await call(mcp.at(MONDAY), token, "get_budget_status")
    shown = lines_of(after)[line]
    assert (D(shown["planned"]), shown["spent"]) == (planned, "12.34")
    assert D(shown["remaining"]) == planned - D("12.34")
    assert planned_of(after) == planned_of(before)
    rows = await plan_rows(connection, user)
    if category != line:
        assert category not in rows
    assert not any(moved for *_x, moved in rows.values())


async def test_a_month_accrued_under_the_old_rule_is_corrected_at_its_next_write(
    mcp, seed, connection, monkeypatch
):
    """Previously saved data: a month whose ledger was rebuilt under the old
    rule (a 'gas' row covered from other lines) is corrected by its next
    write — the rebuild backs every adjustment out and counts again."""
    user, m, token = await person(mcp, seed, income=1500)
    await save(m, token, await call(m, token, "preview_monthly_budget", MITA_FUEL))
    before = await call(m, token, "get_budget_status")
    monday = mcp.at(MONDAY)
    # the old rule: every expense on its own category
    monkeypatch.setattr(
        expense_tracker, "month_line_map", lambda db, user_id, lines, month: LineMap()
    )
    await call(
        monday,
        token,
        "add_transaction",
        {
            "amount": "70.00",
            "category": "gas",
            "date": "2026-12-05",
            "idempotency_key": "fuel-old-rule",
        },
    )
    stale = await plan_rows(connection, user)
    assert stale["gas"][:2] == (D("70.00"), D("70.00"))  # covered by others
    assert any(moved for *_x, moved in stale.values())
    monkeypatch.undo()
    # the next write in the month: a €3.50 coffee
    await call(
        monday,
        token,
        "add_transaction",
        {
            "amount": "3.50",
            "category": "dining",
            "date": "2026-12-07",
            "idempotency_key": "coffee-12-07",
        },
    )
    rows = await plan_rows(connection, user)
    assert "gas" not in rows
    assert rows["transport gas"][:2] == (D("200.00"), D("70.00"))
    assert not any(moved for *_x, moved in rows.values())
    after = await call(monday, token, "get_budget_status")
    assert planned_of(after) == planned_of(before)
    fuel = lines_of(after)["transport gas"]
    assert (fuel["spent"], fuel["remaining"]) == ("70.00", "130.00")


# --- the rule itself (pure) ---------------------------------------------------


def test_the_rule_first_wins():
    month = line_map(
        {"transport gas", "groceries", "my:Food", "bill:abc", "rent"},
        {"my:Food": ("groceries",), "my:Old": ("dining out",)},
    )
    assert month.line_of("gas") == "transport gas"  # 3: MITA's line
    assert month.line_of("groceries") == "groceries"  # 2: a line of the month
    assert month.line_of("rent") == "rent"
    assert month.line_of("my:Food") == "my:Food"  # 1: the user's own line
    assert month.line_of("bill:abc") == "bill:abc"
    assert month.line_of("dining") == "dining"  # my:Old is not in the month
    assert month.line_of("transportation") == "transportation"  # never guessed
    assert month.line_of("other") == "other"
    replaced = line_map({"my:Food", "my:Fuel"}, {"my:Food": ("groceries",)})
    assert replaced.line_of("groceries") == "my:Food"
    assert replaced.line_of("gas") == "gas"  # nothing replaces transport gas


def test_two_user_lines_claiming_one_mita_line_take_nothing():
    month = line_map(
        {"my:Fuel", "my:Car"},
        {"my:Fuel": ("transport gas",), "my:Car": ("transport gas",)},
    )
    assert month.line_of("gas") == "gas"


def test_every_pair_is_declared_for_the_api_too():
    from app.config.category_aliases import CATEGORY_ALIASES

    for category, line in expense_lines.PAIRED_PLAN_LINE.items():
        assert line in CATEGORY_ALIASES[category], category
        assert mita_line_of(category) == line
    assert mita_line_of("groceries") == "groceries"
    assert mita_line_of("transportation") is None


def test_a_linked_payment_is_decided_before_the_rule():
    from uuid import uuid4

    from app.services.obligation_lines import PaymentLink, bill_key, plan_line_of

    month = line_map({"transport gas"}, {})
    link = PaymentLink(uuid4(), date(2026, 12, 5))
    assert plan_line_of("gas", link, True, month) == bill_key(link.obligation_id)
    assert plan_line_of("gas", link, False, month) == "gas"  # a legacy month
    assert plan_line_of("gas", None, False, month) == "transport gas"
    assert plan_line_of("gas", None, False) == "gas"  # no map: as before


# --- the independent review of 2026-12-10 --------------------------------------


async def test_a_users_line_month_from_the_old_rule_shows_no_phantom_line(
    mcp, seed, connection, monkeypatch
):
    """Finding 1: a month whose €70 of 'gas' the old rule covered from other
    lines, read before its next write. The 'gas' row it generated is shown on
    the line the spending now counts on — the user's Fuel, with the old
    figures, as the stored rows hold them — never as a "Fuel (gas)" line of
    its own; the next write re-derives the month (tested above)."""
    _user, m, token = await person(mcp, seed, income=1500)
    await save(m, token, await call(m, token, "preview_monthly_budget", OWN_FUEL))
    monday = mcp.at(MONDAY)
    monkeypatch.setattr(
        expense_tracker, "month_line_map", lambda db, user_id, lines, month: LineMap()
    )
    await call(
        monday,
        token,
        "add_transaction",
        {
            "amount": "70.00",
            "category": "gas",
            "date": "2026-12-05",
            "idempotency_key": "fuel-old-own",
        },
    )
    monkeypatch.undo()
    status = await call(monday, token, "get_budget_status")
    assert "gas" not in lines_of(status)
    fuel = lines_of(status)["my:Fuel"]
    assert (fuel["planned"], fuel["spent"], fuel["remaining"]) == (
        "270.00",
        "70.00",
        "200.00",
    )
    month = await call(monday, token, "get_calendar_month")
    assert "gas" not in {c["category"] for c in month["categories"]}
    assert "gas" not in {x["category"] for x in month["suggestions"]["lines"]}


async def test_a_replacement_saved_for_one_month_never_rekeys_another(
    mcp, seed, connection
):
    """Finding 2: November keeps MITA's Fuel beside the user's own "Petrol"
    (no replaces); December's budget makes "Petrol" replace it. November's €70
    of 'gas' stays on MITA's Fuel line — in the reads and at a later write
    in November — because a line present in a month was not replaced there.
    (Called "Fuel" it would be MITA's Fuel line since 2.13.2.)"""
    from datetime import datetime as dt

    petrol = {"label": "Petrol", "amount": "200.00"}
    user, m, token = await person(mcp, seed, income=1500)
    nov20 = mcp.at(dt(2026, 11, 20, 10, 0, tzinfo=timezone.utc))
    draft = await call(
        nov20,
        token,
        "preview_monthly_budget",
        {"budget_lines": [petrol]},
    )
    await save(nov20, token, draft)
    await call(
        nov20,
        token,
        "add_transaction",
        {
            "amount": "70.00",
            "category": "gas",
            "date": "2026-11-20",
            "idempotency_key": "fuel-nov-20",
        },
    )
    before = lines_of(
        await call(nov20, token, "get_budget_status", {"year": 2026, "month": 11})
    )
    assert before["transport gas"]["spent"] == "70.00"
    assert before["my:Petrol"]["spent"] == "0.00"
    dec1 = mcp.at(dt(2026, 12, 1, 10, 0, tzinfo=timezone.utc))
    replacing = {"budget_lines": [dict(petrol, replaces=["transport gas"])]}
    draft = await call(dec1, token, "preview_monthly_budget", replacing)
    await save(dec1, token, draft)
    after = lines_of(
        await call(dec1, token, "get_budget_status", {"year": 2026, "month": 11})
    )
    assert after["transport gas"]["spent"] == "70.00"
    assert after["my:Petrol"]["spent"] == "0.00"
    # a backdated write in November re-derives it the same way
    await call(
        dec1,
        token,
        "add_transaction",
        {
            "amount": "3.50",
            "category": "dining",
            "date": "2026-11-25",
            "idempotency_key": "coffee-nov-25",
        },
    )
    rows = await plan_rows(connection, user)
    again = lines_of(
        await call(dec1, token, "get_budget_status", {"year": 2026, "month": 11})
    )
    assert (again["transport gas"]["spent"], again["my:Petrol"]["spent"]) == (
        "70.00",
        "0.00",
    )
    assert "gas" not in rows


async def test_the_preview_counts_gas_history_on_the_users_fuel_line(
    mcp, seed, connection
):
    """Finding 3: €80 of 'gas' a month for three fully recorded months (two
    €40 days each) is the recorded average of the user's own Fuel line that
    replaces MITA's — as the ledger counts it."""
    from datetime import datetime as dt

    from tests_mcp.test_economic_personalization import records_begin

    user, m, token = await person(mcp, seed, income=1500)
    await records_begin(seed, user)
    for month in (9, 10, 11):
        for day in (5, 19):
            await seed.txn(
                user, "40.00", "gas", dt(2026, month, day, 9, tzinfo=timezone.utc)
            )
    draft = await call(m, token, "preview_monthly_budget", OWN_FUEL)
    fuel = {a["category"]: a for a in draft["category_allocations"]}["my:Fuel"]
    assert fuel["recorded_average"] == "80.00"


# --- Asked by category -------------------------------------------------------
#
# Found on 2026-12-23 while playing OpenAI's review cases on the review
# account ("How have my grocery expenses changed over the last six months?"):
# an expense recorded on the user's own line keeps that line as its category
# (``my:Fuel``), so a question about fuel answered from ``gas`` alone lost it.

JAN_14 = datetime(2027, 1, 14, 10, 0, tzinfo=timezone.utc)
FUEL_EARLIER = (
    ("60.00", "2026-09-10"),
    ("62.00", "2026-10-08"),
    ("64.00", "2026-11-12"),
)


async def record(m, token, *expenses):
    result = await call(
        m,
        token,
        "add_transactions",
        {
            "expenses": [
                dict(amount=amount, date=day, **target)
                for amount, day, target in expenses
            ],
            "idempotency_key": f"asked-{len(expenses)}-{expenses[0][1]}",
        },
    )
    assert result["status"] == "recorded", result


async def test_a_category_asked_for_counts_the_users_own_line(mcp, seed):
    """Fuel recorded as gas until November and on the user's own Fuel line
    since December is one history. Before, December had the 4.00 recorded as
    gas and nothing of the 66.00 on the line: "down 93.5 %"."""
    _user, _m, token = await person(mcp, seed, income=1500)
    monday = mcp.at(MONDAY)
    gas, own = {"category": "gas"}, {"budget_line": "Fuel"}
    await record(monday, token, *((a, d, gas) for a, d in FUEL_EARLIER))
    await save(
        monday, token, await call(monday, token, "preview_monthly_budget", OWN_FUEL)
    )
    await record(
        monday, token, ("66.00", "2026-12-05", own), ("4.00", "2026-12-06", gas)
    )

    january = mcp.at(JAN_14)
    token = january.token(_user)
    history = await call(january, token, "get_spending_history", {"category": "gas"})
    assert [
        (x["month"], x["status"], x["transaction_count"], x["total_spent"])
        for x in history["months"]
    ] == [
        ("2026-08", "before_tracking", 0, "0.00"),
        ("2026-09", "recorded", 1, "60.00"),
        ("2026-10", "recorded", 1, "62.00"),
        ("2026-11", "recorded", 1, "64.00"),
        ("2026-12", "recorded", 2, "70.00"),
        ("2027-01", "in_progress", 0, "0.00"),
    ]
    # one line a month under the name asked for, never two rows called "Fuel"
    assert history["months"][4]["categories"] == [
        {
            "category": "gas",
            "category_label": "Fuel",
            "total": "70.00",
            "transaction_count": 2,
        }
    ]
    assert history["trend"] == {
        "status": "ok",
        "latest_month": "2026-12",
        "latest_total": "70.00",
        "earlier_average": "62.00",
        "change_percent": "12.9",
        "direction": "up",
    }
    assert history["average_monthly_spending"] == "64.00"
    assert history["largest_category"]["total"] == "256.00"
    assert any("own budget line Fuel" in note for note in history["notes"])
    # by MITA's display name or the line's own, the same figures
    for name in ("Fuel", "fuel"):
        named = await call(january, token, "get_spending_history", {"category": name})
        assert [x["total_spent"] for x in named["months"]] == [
            x["total_spent"] for x in history["months"]
        ]

    december = {"start_date": "2026-12-01", "end_date": "2026-12-31"}
    listed = await call(
        january, token, "list_transactions", dict(december, category="gas")
    )
    assert (listed["matching_count"], listed["matching_total"]) == (2, "70.00")
    # every expense still says what it was recorded on
    assert {(t["category"], t["category_label"]) for t in listed["transactions"]} == {
        ("my:Fuel", "Fuel"),
        ("gas", "Fuel"),
    }
    assert any("own budget line Fuel" in note for note in listed["notes"])


async def test_one_spending_has_one_name_where_nothing_is_asked_for(mcp, seed):
    """The overview of the same account. Before, "Fuel" was listed twice:
    ``gas`` "down 93.5 %" in December and the user's line out of nowhere."""
    user, _m, token = await person(mcp, seed, income=1500)
    monday = mcp.at(MONDAY)
    gas, own = {"category": "gas"}, {"budget_line": "Fuel"}
    food = {"category": "groceries"}
    await record(
        monday,
        token,
        *((a, d, gas) for a, d in FUEL_EARLIER),
        *(("50.00", d, food) for _a, d in FUEL_EARLIER),
    )
    await save(
        monday, token, await call(monday, token, "preview_monthly_budget", OWN_FUEL)
    )
    await record(
        monday, token, ("66.00", "2026-12-05", own), ("4.00", "2026-12-06", gas)
    )
    january = mcp.at(JAN_14)
    token = january.token(user)
    fuel = {
        "category": "my:Fuel",
        "category_label": "Fuel",
        "total": "70.00",
        "transaction_count": 2,
    }
    history = await call(january, token, "get_spending_history")
    assert history["months"][4]["categories"] == [fuel]
    assert [c["category"] for c in history["months"][3]["categories"]] == [
        "my:Fuel",
        "groceries",
    ]
    trends = {t["category"]: t["trend"] for t in history["category_trends"]}
    assert set(trends) == {"my:Fuel", "groceries"}
    assert (trends["my:Fuel"]["change_percent"], trends["my:Fuel"]["direction"]) == (
        "12.9",
        "up",
    )
    assert history["largest_category"] == dict(
        fuel, total="256.00", transaction_count=5
    )
    december = {"start_date": "2026-12-01", "end_date": "2026-12-31"}
    breakdown = await call(january, token, "get_spending_breakdown", december)
    assert breakdown["categories"] == [dict(fuel, share_percent="100.0")]
    assert breakdown["total_spent"] == "70.00"
    summary = await call(
        january, token, "get_financial_summary", {"year": 2026, "month": 12}
    )
    assert summary["top_categories"] == [dict(fuel, share_percent="100.0")]


async def test_a_line_of_their_own_is_found_by_its_name(mcp, seed):
    """MITA has no category for cigarettes; the user has a line for them.
    Asked for them, MITA answered 0.00 and "no expenses are recorded"."""
    _user, monday, token = await person(mcp, seed, income=1500, now=MONDAY)
    own_line = {"budget_lines": [{"label": "Cigarettes", "amount": "200.00"}]}
    await save(
        monday, token, await call(monday, token, "preview_monthly_budget", own_line)
    )
    await record(monday, token, ("12.50", "2026-12-05", {"budget_line": "Cigarettes"}))
    for asked in ("cigarettes", "Cigarettes"):
        history = await call(monday, token, "get_spending_history", {"category": asked})
        assert history["current_month_to_date"] == "12.50"
        listed = await call(monday, token, "list_transactions", {"category": asked})
        assert (listed["matching_count"], listed["matching_total"]) == (1, "12.50")
    # a line of the same name in another account is that account's
    _other, _m, theirs = await person(mcp, seed, income=1500, now=MONDAY)
    listed = await call(monday, theirs, "list_transactions", {"category": "cigarettes"})
    assert listed["matching_count"] == 0


async def test_a_wider_line_is_named_and_never_split(mcp, seed):
    """The user's Food takes the place of groceries AND dining out: how much
    of it was groceries only they know. MITA says so instead of guessing."""
    _user, monday, token = await person(mcp, seed, income=1500, now=MONDAY)
    await record(monday, token, ("20.00", "2026-12-02", {"category": "groceries"}))
    food = {
        "label": "Food",
        "amount": "400.00",
        "replaces": ["groceries", "dining out"],
    }
    await save(
        monday,
        token,
        await call(monday, token, "preview_monthly_budget", {"budget_lines": [food]}),
    )
    await record(monday, token, ("30.00", "2026-12-05", {"budget_line": "Food"}))
    asked = {"category": "groceries"}
    history = await call(monday, token, "get_spending_history", asked)
    listed = await call(monday, token, "list_transactions", asked)
    assert history["current_month_to_date"] == "20.00"
    assert (listed["matching_count"], listed["matching_total"]) == (1, "20.00")
    for answer in (history, listed):
        [note] = [n for n in answer["notes"] if "Food" in n]
        assert "not in these figures" in note and "Dining out" in note
    # asked for by its own name it is all there, and an overview keeps both
    named = await call(monday, token, "list_transactions", {"category": "food"})
    assert named["matching_total"] == "30.00"
    breakdown = await call(monday, token, "get_spending_breakdown")
    assert [(c["category"], c["total"]) for c in breakdown["categories"]] == [
        ("my:Food", "30.00"),
        ("groceries", "20.00"),
    ]

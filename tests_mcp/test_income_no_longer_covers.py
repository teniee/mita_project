"""A month the income no longer covers, in every answer ChatGPT gives (2.13.2).

Owner decision 2026-12-23. An income falls or a payment grows after a budget
was saved; the next month the app opens used to copy the old amounts, and every
answer about it was worked out from the plan alone. On the release before, a
person with $3,000 of income, $1,250 of rent and $400 of savings read "$1,950
left to spend, on track" in January; there were $1,350.

Now, in the calendar, the budget, the forecast, the summary, what can be spent
now, the setup answer and the mobile app's own forecast alike:

* never more is left to spend than the income leaves after the savings and the
  bills not paid yet;
* a payment, the savings and an amount the user set are never lowered by MITA;
* what MITA suggested gives way first, only in the month it opens, and the next
  month starts from the old amounts again;
* what is still missing is said to the cent with a question, and a budget that
  asks for more than the income is never called on track or ready;
* a month that is saved keeps every row as it was.

Fictional person: $3,600 a month after tax, $1,250 of rent on the 1st, $400 of
savings: $1,950 for everything else. The rule itself, the month the app opens
and the app's routes: ``app/tests/test_income_shortfall.py``.
"""

from __future__ import annotations

import random
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.services.core.engine.user_budget_lines import ENGINE_BUCKETS
from tests_mcp.conftest import structured
from tests_mcp.test_described_spending import (
    COFFEE,
    call,
    key,
    on,
    person,
    preview,
    save,
)
from tests_mcp.test_money_consistency import look
from tests_mcp.test_purchases_month_to_month import (
    FEBRUARY,
    JANUARY,
    bills_and_profile,
    open_months,
    stored,
    total,
)

D = Decimal
SAVINGS = "savings goal based"
REST = {"label": "Everything else", "amount": "1950.00"}
OWN = "my:Everything else"
CAT = {"label": "Cat food", "amount": "100.00"}
GROCERIES = dict(
    line="groceries",
    kind="planned",
    frequency="weekly",
    weekdays=["saturday"],
    typical_amount="80.00",
)
UNKNOWN = "unknown"
SAVED, OPENED = "the saved month", "the month the app opens"


def error_of(result):
    assert result.is_error, result.structured_content
    return result.structured_content["error"]


async def rent_becomes(m, token, amount, *, start=None):
    """The user says their rent is another amount: from a date, or always."""
    listed = await call(m, token, "get_recurring_expenses")
    [ref] = [
        x["obligation_ref"]
        for x in listed["scheduled_recurring"]
        if x["merchant"] == "Rent"
    ]
    words = {"obligation_ref": ref, "action": "correct", "amount": amount}
    if start is not None:
        words.update(action="change_from", effective_from=start)
    review = await call(m, token, "review_recurring_expense", words)
    answer = {"review_token": review["review_token"], "idempotency_key": key()}
    return await call(m, token, "apply_recurring_expense_review", answer)


async def income_becomes(m, token, connection, user, amount):
    if amount == UNKNOWN:
        forget = text("UPDATE users SET monthly_income = NULL WHERE id = :u")
        await connection.execute(forget, {"u": user.id})
        return None
    return await call(
        m, token, "update_financial_profile", {"monthly_net_income": amount}
    )


async def month_after(mcp, seed, connection, when, income, rent, **budget):
    """December saved while the income covered it, then what changed. Returns
    the month asked for: (server, token, user, (year, month), its first day)."""
    described = budget.pop("described", True)
    m, token, user = await person(mcp, seed, described=described)
    await save(m, token, await preview(m, token, **budget))
    if income is not None:
        await income_becomes(m, token, connection, user, income)
    if rent is not None:
        start = "2027-01-01" if when == OPENED else None
        await rent_becomes(m, token, rent, start=start)
    if when == SAVED:
        return m, token, user, (2026, 12), date(2026, 12, 1)
    await open_months(connection, user, JANUARY)
    later = mcp.at(on(2027, 1, 1))
    return later, later.token(user), user, JANUARY, date(2027, 1, 1)


async def everywhere(m, token, connection, user, month, today):
    """The month through every answer (``look`` compares the calendar, the
    budget, the forecast, the summary and the app's own figures) and what can
    be spent now and the setup answer beside them."""
    year, number = month
    seen = await look(m, token, connection, user, year=year, month=number, today=today)
    now = await call(m, token, "get_spending_now")
    setup = await call(m, token, "get_setup_status")
    lacks = seen.forecast["income_shortfall"]
    assert now["left_to_spend_this_month"] == seen.summary["left_to_spend"]
    assert now["income_shortfall"] == setup["income_shortfall"] == lacks
    if lacks is None:
        assert setup["suggested_next_step"] != "review_budget"
        assert "is missing" not in " ".join(now["say"])
    else:
        assert setup["suggested_next_step"] == "review_budget"
        assert setup["state"]["next_action"] == "review_budget"
        # said first, wherever MITA says what to spend, with what is missing
        shown = await m.call(token, "show_financial_calendar", {})
        for said in (now["say"][0], seen.cal["today_summary"][0]):
            assert said == lacks["say"]
        assert lacks["say"] in shown.content[0].text
        assert now["question"] == lacks["question"]
        assert f"{D(lacks['missing']):,.2f} is missing" in lacks["say"]
        assert lacks["question"].endswith(("?", "confirm it."))
        for x in now["items"]:
            assert D(x["amount"]) <= max(D(0), D(seen.summary["left_to_spend"]))
    return seen


def lines_of(seen):
    """{line: planned for the month} as the calendar has it."""
    found = {}
    for (_day, line), (amount, _spent, _adjusted) in seen.rows.items():
        name = "rent" if line.startswith("bill:") else line
        found[name] = found.get(name, D(0)) + amount
    return found


# --- limits the user set: nothing in the month is MITA's ---------------------------

# (income, rent): (left to spend, what is missing) of $3,600 the budget asks for
OWN_BUDGET = {
    (None, None): ("1950.00", None),
    ("3600.01", None): ("1950.00", None),
    ("3599.99", None): ("1949.99", "0.01"),
    ("3000.00", None): ("1350.00", "600.00"),
    (None, "1450.00"): ("1750.00", "200.00"),
    ("3000.00", "1450.00"): ("1150.00", "800.00"),
    ("1700.00", None): ("50.00", "1900.00"),
    ("1000.00", "1450.00"): ("-850.00", "2800.00"),
    ("0", None): ("-1650.00", "3600.00"),
    ("0", "1450.00"): ("-1850.00", "3800.00"),
    ("4000.00", "1450.00"): ("1950.00", None),
    (UNKNOWN, None): ("1950.00", None),
}


@pytest.mark.parametrize("when", [SAVED, OPENED])
@pytest.mark.parametrize("income, rent", OWN_BUDGET)
async def test_the_users_limits_stay_and_what_is_missing_is_said(
    mcp, seed, connection, when, income, rent
):
    left, missing = OWN_BUDGET[income, rent]
    if (income, when) == ("4000.00", SAVED):
        # the income covers the new rent, but December's budget has no money
        # for it that is not a limit's: $200 less, never more than there is
        left = "1750.00"
    m, token, user, month, today = await month_after(
        mcp, seed, connection, when, income, rent, budget_lines=[REST]
    )
    before = await stored(connection, user, *month)
    seen = await everywhere(m, token, connection, user, month, today)
    assert seen.summary["left_to_spend"] == left
    lacks = seen.forecast["income_shortfall"]
    assert (lacks and lacks["missing"]) == missing
    if lacks:
        # nothing here is MITA's to lower: all of it is the user's decision
        assert lacks["for_user_to_decide"] == missing
        assert (lacks["mita_suggestions"], lacks["covered_by_new_budget"]) == (
            "0.00",
            "0.00",
        )
        assert "MITA lowers no payment, savings target or limit" in lacks["say"]
        asked = 3600 + (D(rent) - 1250 if rent else 0)
        assert D(lacks["budget_asks_for"]) == asked
        assert seen.forecast["status"] == (
            "danger"
            if D(missing) >= D(seen.summary["total_planned"]) / 10
            else "warning"
        )
    # what the user set, the savings and the payment are what they were
    planned = lines_of(seen)
    held = "1250.00" if rent is None or when == SAVED else rent
    assert planned == {OWN: D("1950.00"), SAVINGS: D("400.00"), "rent": D(held)}
    assert await stored(connection, user, *month) == before  # reading writes nothing

    # and a new budget is refused for exactly what is missing
    out = await m.call(token, "preview_monthly_budget", {})
    if income == UNKNOWN:
        assert out.is_error and "income" in out.content[0].text
    elif missing is None:
        assert not out.is_error
        assert D(structured(out)["unallocated"]) >= 0
    else:
        details = error_of(out)["details"]
        exact = details.get("exceeds_income_by")
        assert exact == missing, details
        assert missing in out.content[0].text


# --- what MITA suggested ------------------------------------------------------------

# MITA's lines came to $1,764.00 of the $1,950: (income, rent): what the saved
# December lacks and has left; in January MITA lowers its own lines instead.
MITA_BUDGET = {
    (None, None): (None, "1764.00", "1764.00"),
    ("3000.00", None): ("414.00", "1350.00", "1350.00"),
    (None, "1450.00"): ("14.00", "1564.00", "1750.00"),
    ("3000.00", "1450.00"): ("614.00", "1150.00", "1150.00"),
    ("1700.00", None): ("1714.00", "50.00", "50.00"),
}


@pytest.mark.parametrize("income, rent", MITA_BUDGET)
async def test_a_saved_month_keeps_what_mita_suggested_and_says_it_does_not_fit(
    mcp, seed, connection, income, rent
):
    missing, left, _january = MITA_BUDGET[income, rent]
    m, token, user, month, today = await month_after(
        mcp, seed, connection, SAVED, income, rent, described=False
    )
    before = await stored(connection, user, *month)
    seen = await everywhere(m, token, connection, user, month, today)
    assert seen.summary["left_to_spend"] == left
    assert seen.summary["total_planned"] == "3414.00"
    lacks = seen.forecast["income_shortfall"]
    assert (lacks and lacks["missing"]) == missing
    assert await stored(connection, user, *month) == before
    draft = await preview(m, token)  # a new budget fits: only MITA's part moves
    assert D(draft["unallocated"]) >= 0
    if lacks:
        assert (lacks["covered_by_new_budget"], lacks["for_user_to_decide"]) == (
            missing,
            "0.00",
        )
        assert "A new preview can make it fit" in lacks["say"]
        await save(m, token, draft)
        seen = await everywhere(m, token, connection, user, month, today)
        assert seen.forecast["income_shortfall"] is None
        assert seen.forecast["status"] == "on_track"


@pytest.mark.parametrize("income, rent", MITA_BUDGET)
async def test_the_month_the_app_opens_lowers_only_what_mita_suggested(
    mcp, seed, connection, income, rent
):
    _missing, _left, left = MITA_BUDGET[income, rent]
    m, token, user, month, today = await month_after(
        mcp, seed, connection, OPENED, income, rent, described=False
    )
    december = lines_of(await look(m, token, connection, user, month=12, today=today))
    before = await stored(connection, user, 2026, 12)
    seen = await everywhere(m, token, connection, user, month, today)
    assert seen.forecast["income_shortfall"] is None
    assert seen.forecast["status"] == "on_track"
    assert seen.summary["left_to_spend"] == left
    january = lines_of(seen)
    assert january["rent"] == D(rent or "1250.00")
    assert january[SAVINGS] == D("400.00")
    assert sum(january.values()) == (D(left) + january["rent"] + 400)
    lower = {
        line
        for line, amount in december.items()
        if line in ENGINE_BUCKETS and january.get(line, D(0)) != amount
    }
    assert all(january.get(line, D(0)) < december[line] for line in lower)
    said = [n for n in seen.status["notes"] if "lowered only what it had" in n]
    assert bool(said) == bool(lower) == (left != "1764.00")
    if said:
        assert (
            "No payment, savings target or limit of the user's was changed" in said[0]
        )
        for answer in (seen.forecast, seen.cal):
            assert said[0] in answer["notes"]

    # an income that covers it again: February asks for what December asked for
    await income_becomes(m, token, connection, user, "3600.00")
    if rent:
        await rent_becomes(m, token, "1250.00", start="2027-02-01")
    [february] = (await open_months(connection, user, FEBRUARY)).values()
    for line, amount in december.items():
        if line != "rent":
            assert total(february, line) == amount, line
    assert await stored(connection, user, 2026, 12) == before


async def test_an_income_of_nothing_leaves_only_what_the_user_must_decide(
    mcp, seed, connection
):
    for when, planned, missing, found in (
        (SAVED, "3414.00", "3414.00", "1764.00"),
        (OPENED, "1650.00", "1650.00", "0.00"),
    ):
        m, token, user, month, today = await month_after(
            mcp, seed, connection, when, "0", None, described=False
        )
        seen = await everywhere(m, token, connection, user, month, today)
        assert seen.summary["total_planned"] == planned
        assert seen.summary["stated_monthly_income"] == "0.00"
        assert seen.summary["left_to_spend"] == "-1650.00"
        lacks = seen.forecast["income_shortfall"]
        assert (lacks["missing"], lacks["covered_by_new_budget"]) == (missing, found)
        assert lacks["for_user_to_decide"] == "1650.00"  # the rent and the savings
        assert seen.forecast["status"] == "danger"
        refused = error_of(await m.call(token, "preview_monthly_budget", {}))
        assert refused["details"]["reason"] == "no_income"
        assert refused["details"]["exceeds_income_by"] == "1650.00"
        assert "1650.00" in refused["message"]


# --- a price and days the user described ---------------------------------------------


@pytest.mark.parametrize(
    "income, coffee, groceries, left, missing",
    [
        # January has 21 working days and 5 Saturdays: 105.00 and 400.00
        ("3600.00", "105.00", "400.00", "605.00", None),
        ("2255.00", "105.00", "400.00", "605.00", None),
        ("1750.00", "0.00", "0.00", "100.00", None),
        ("1700.00", "0.00", "0.00", "50.00", "50.00"),
    ],
)
async def test_what_a_described_habit_costs_gives_way_last_and_the_limit_never(
    mcp, seed, connection, income, coffee, groceries, left, missing
):
    m, token, user, month, today = await month_after(
        mcp,
        seed,
        connection,
        OPENED,
        income,
        None,
        budget_lines=[CAT],
        spending_patterns=[COFFEE, GROCERIES],
    )
    seen = await everywhere(m, token, connection, user, month, today)
    found = lines_of(seen)
    assert found["my:Cat food"] == D("100.00")
    assert found.get("coffee", D(0)) == D(coffee)
    assert found.get("groceries", D(0)) == D(groceries)
    assert seen.summary["left_to_spend"] == left
    lacks = seen.forecast["income_shortfall"]
    assert (lacks and lacks["missing"]) == missing
    if missing:
        out = await m.call(token, "preview_monthly_budget", {})
        assert error_of(out)["details"]["exceeds_income_by"] == missing


async def test_the_month_the_app_opens_is_the_one_a_person_would_review(
    mcp, seed, connection
):
    """An income between the two: the app's January and a reviewed one lower
    the described lines alike."""
    m, token, user = await person(mcp, seed)
    draft = await preview(
        m, token, budget_lines=[CAT], spending_patterns=[COFFEE, GROCERIES]
    )
    await save(m, token, draft)
    await income_becomes(m, token, connection, user, "2000.00")
    reviewed = await preview(m, token, month="2027-01")
    [january] = (await open_months(connection, user, JANUARY)).values()
    opened = {line: total(january, line) for line in ("coffee", "groceries")}
    assert opened == {
        x["category"]: D(x["amount"])
        for x in reviewed["category_allocations"]
        if x["category"] in opened
    }
    assert sum(opened.values()) == D("250.00")  # 2,000 - 1,250 - 400 - 100


# --- said at once, and until the user decides --------------------------------------------


async def test_every_answer_that_changes_the_sums_says_what_is_now_missing(
    mcp, seed, connection
):
    m, token, user = await person(mcp, seed)
    await save(m, token, await preview(m, token, budget_lines=[REST]))

    def lacks(answer):
        return answer["income_shortfall"] and answer["income_shortfall"]["missing"]

    lower = await income_becomes(m, token, connection, user, "3000.00")
    assert lacks(lower) == "600.00"
    assert lower["suggested_next_step"] == "review_budget"
    assert lacks(await rent_becomes(m, token, "1450.00")) == "800.00"
    loan = {
        "name": "Loan",
        "amount": "100.00",
        "category": "other",
        "recurrence": "monthly",
        "first_date": "2026-12-20",
        "idempotency_key": key(),
    }
    assert lacks(await call(m, token, "add_recurring_expense", loan)) == "900.00"
    goal = {
        "title": "Bike",
        "target_amount": "600.00",
        "target_date": "2027-05-31",
        "idempotency_key": key(),
    }
    made = await call(m, token, "create_savings_goal", goal)
    reserved = D(lacks(made)) - 900
    assert reserved > 0  # what the goal reserves in December
    seen = await everywhere(m, token, connection, user, (2026, 12), date(2026, 12, 1))
    assert lacks(seen.forecast) == lacks(made)

    # the user decides: another limit and no more savings; MITA touches nothing else
    out = await m.call(token, "preview_monthly_budget", {})
    assert error_of(out)["details"] == {
        "reason": "plan_exceeds_income",
        "currency": "USD",
        "stated_monthly_income": "3000.00",
        "bills_and_fixed_payments": "1550.00",
        "savings_target": "400.00",
        "amounts_set_by_user": "1950.00",
        "reserved_for_goals": format(reserved, ".2f"),
        "exceeds_income_by": lacks(made),
    }
    none = {"monthly_savings_target": "0"}
    await call(m, token, "update_financial_profile", none)
    room = 3000 - 1550 - reserved
    smaller = {"label": REST["label"], "amount": format(room, ".2f")}
    draft = await call(m, token, "preview_monthly_budget", {"budget_lines": [smaller]})
    assert draft["goal_reservations"] == format(reserved, ".2f")
    assert draft["unallocated"] == "0.00"
    done = await save(m, token, draft)
    assert done["status"] == "replaced"
    seen = await everywhere(m, token, connection, user, (2026, 12), date(2026, 12, 1))
    assert seen.forecast["income_shortfall"] is None
    assert seen.forecast["status"] == "on_track"
    assert D(seen.summary["left_to_spend"]) == room


async def test_a_dollar_more_than_the_goals_leave_is_refused(mcp, seed, connection):
    """What goals reserve is the same income: a budget that forgets it would be
    short the moment it is saved."""
    m, token, _user = await person(mcp, seed)
    goal = {
        "title": "Bike",
        "target_amount": "600.00",
        "target_date": "2027-05-31",
        "idempotency_key": key(),
    }
    await call(m, token, "create_savings_goal", goal)
    free = await call(m, token, "preview_monthly_budget", {})
    reserved = D(free["goal_reservations"])
    most = 1950 - reserved
    for amount, over in ((most, None), (most + 1, "1.00")):
        line = {"label": "Everything else", "amount": format(amount, ".2f")}
        out = await m.call(token, "preview_monthly_budget", {"budget_lines": [line]})
        if over is None:
            draft = structured(out)
            assert (draft["unallocated"], out.is_error) == ("0.00", False)
        else:
            assert error_of(out)["details"]["exceeds_income_by"] == over


async def test_what_is_spent_is_never_offered_again(mcp, seed, connection):
    """$1,350 is left of January's income; spending takes it down to nothing
    and below, and the rent paid changes nothing."""
    m, token, user, month, _today = await month_after(
        mcp, seed, connection, OPENED, "3000.00", None, budget_lines=[REST]
    )
    listed = await call(m, token, "get_recurring_expenses")
    ref = listed["scheduled_recurring"][0]["obligation_ref"]
    for day, amount, extra, left in (
        (1, "1250.00", {"category": "rent", "obligation_ref": ref}, "1350.00"),
        (2, "1000.00", {"budget_line": REST["label"]}, "350.00"),
        (3, "350.00", {"budget_line": REST["label"]}, "0.00"),
        (4, "100.00", {"budget_line": REST["label"]}, "-100.00"),
    ):
        m = mcp.at(on(2027, 1, day))
        token = m.token(user)
        expense = {
            "amount": amount,
            "date": f"2027-01-{day:02d}",
            "idempotency_key": key(),
            **extra,
        }
        await call(m, token, "add_transaction", expense)
        seen = await everywhere(m, token, connection, user, month, date(2027, 1, day))
        assert seen.summary["left_to_spend"] == left
        assert seen.forecast["income_shortfall"]["missing"] == "600.00"
        [own] = [x for x in seen.cal["categories"] if x["category"] == OWN]
        assert D(own["planned"]) == D("1950.00")  # the limit is the user's
        now = await call(m, token, "get_spending_now")
        assert all(D(x["amount"]) <= max(D(0), D(left)) for x in now["items"])


async def test_a_month_that_ended_and_one_that_is_not_there_lack_nothing(
    mcp, seed, connection
):
    m, token, user, _month, _today = await month_after(
        mcp, seed, connection, OPENED, "3000.00", None, budget_lines=[REST]
    )
    ended = await look(m, token, connection, user, month=12, today=date(2027, 1, 1))
    assert ended.forecast["income_shortfall"] is None  # lived on another income
    assert ended.summary["left_to_spend"] == "1950.00"
    ahead = {"year": 2027, "month": 2}
    for tool in ("get_budget_status", "get_calendar_month", "get_budget_forecast"):
        answer = await call(m, token, tool, ahead)
        assert answer["plan_status"] == "not_generated"
        assert answer["income_shortfall"] is None
    rest = await call(m, token, "get_financial_summary", ahead)
    assert rest["income_shortfall"] is None


async def test_nothing_the_user_said_is_changed_by_a_month_that_does_not_fit(
    mcp, seed, connection
):
    m, token, user = await person(mcp, seed)
    draft = await preview(
        m, token, budget_lines=[CAT], spending_patterns=[COFFEE, GROCERIES]
    )
    await save(m, token, draft)
    await income_becomes(m, token, connection, user, "1700.00")
    await rent_becomes(m, token, "1450.00", start="2027-01-01")
    december = await stored(connection, user, 2026, 12)
    said = await bills_and_profile(connection, user)
    await open_months(connection, user, JANUARY, FEBRUARY)
    later = mcp.at(on(2027, 1, 1))
    token = later.token(user)
    await everywhere(later, token, connection, user, JANUARY, date(2027, 1, 1))
    assert (await later.call(token, "preview_monthly_budget", {})).is_error
    assert await stored(connection, user, 2026, 12) == december
    assert await bills_and_profile(connection, user) == said


# --- people made up at random -------------------------------------------------------------


@pytest.mark.parametrize("seed_number", range(8))
async def test_made_up_people_never_read_more_than_their_income_leaves(
    mcp, seed, connection, seed_number
):
    """An income, a rent, a target, limits and habits drawn at random; then an
    income and a rent drawn again. Counted here by hand, not by MITA's code."""
    dice = random.Random(f"shortfall-{seed_number}")

    def cents(low, high):
        return format(D(dice.randint(low * 100, high * 100)) / 100, ".2f")

    rent, savings = cents(300, 1500), cents(0, 600)
    own = [
        {"label": label, "amount": cents(20, 400)}
        for label in dice.sample(["Cat food", "Lessons", "Кофе", "Taxi"], 2)
    ]
    limits = sum(D(x["amount"]) for x in own)
    income = format(D(rent) + D(savings) + limits + D(cents(1, 1500)), ".2f")
    m, token, user = await person(
        mcp, seed, income=income, rent=rent, savings=savings, described=False
    )
    habits = [COFFEE] if dice.random() < 0.5 else []
    draft = await preview(m, token, budget_lines=own, spending_patterns=habits)
    await save(m, token, draft)
    december = await stored(connection, user, 2026, 12)
    after = dice.choice(["0", cents(100, 1500), cents(1000, 4000), income])
    new_rent = dice.choice([rent, cents(300, 2500)])
    await income_becomes(m, token, connection, user, after)
    if new_rent != rent:
        await rent_becomes(m, token, new_rent, start="2027-01-01")
    await open_months(connection, user, JANUARY)
    later = mcp.at(on(2027, 1, 1))
    token = later.token(user)
    seen = await everywhere(later, token, connection, user, JANUARY, date(2027, 1, 1))
    theirs = D(new_rent) + D(savings) + limits
    suggested = sum(a for x, a in lines_of(seen).items() if x in ENGINE_BUCKETS)
    lacks = seen.forecast["income_shortfall"]
    if theirs > D(after):
        assert suggested == 0
        assert (
            D(lacks["missing"]) == D(lacks["for_user_to_decide"]) == theirs - D(after)
        )
        refused = error_of(await later.call(token, "preview_monthly_budget", {}))
        if "exceeds_income_by" in refused["details"]:
            assert D(refused["details"]["exceeds_income_by"]) == theirs - D(after)
        else:
            assert refused["details"]["reason"] == "savings_not_below_income"
    else:
        assert lacks is None and theirs + suggested <= D(after)
    assert D(seen.summary["left_to_spend"]) == min(
        limits + suggested, D(after) - D(new_rent) - D(savings)
    )
    assert await stored(connection, user, 2026, 12) == december

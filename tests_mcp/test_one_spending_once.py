"""One spending is budgeted once and counted once (2.13.2, owner brief 2026-12-23).

"Fuel, $200" is MITA's Fuel line at the user's amount. Until 2.13.2 it was only
if ChatGPT also said so (``replaces``); without that the plan had two lines
called Fuel, 200.00 and MITA's 270.00, and fuel was recorded on the other one.
The same with a line called like a saved payment, and with a payment called like
one of MITA's suggestions: the money was reserved twice, most of the time
without a word.

One name is one spending. Everything less than the same name is a question:
"Food" may be groceries, dining out or both, and MITA joins nothing by itself.

Fictional person: $6,000 a month after tax, $400 of savings, rent of $1,250.
Nothing is said about everyday spending unless a test says it, so MITA's own
suggestions are in the plan.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import text

from app.mcp.categories import PLAN_LABELS
from app.services.core.engine.user_budget_lines import ENGINE_BUCKETS
from tests_mcp.test_described_spending import (
    COFFEE,
    call,
    key,
    line_of,
    on,
    person,
    preview,
    save,
    where_is,
)
from tests_mcp.test_purchases_month_to_month import JANUARY, open_months, total

D = Decimal
# the category an expense of each of MITA's lines is recorded under, where one is
RECORDED_AS = {
    "clothing": "clothing",
    "dining out": "dining",
    "entertainment events": "entertainment",
    "groceries": "groceries",
    "out of pocket medical": "healthcare",
    "transport gas": "gas",
    "transport public": "public_transport",
}


async def someone(mcp, seed, **extra):
    return await person(mcp, seed, income="6000.00", described=False, **extra)


async def pays(m, token, name, category, amount, recurrence="monthly", day=10):
    arguments = {
        "name": name,
        "amount": amount,
        "category": category,
        "recurrence": recurrence,
        "idempotency_key": key(),
    }
    if recurrence == "monthly":
        arguments["day_of_month"] = day
    else:
        arguments["first_date"] = f"2026-12-{day:02d}"
    await call(m, token, "add_recurring_expense", arguments)


async def spends(m, token, amount, **where):
    arguments = dict(amount=amount, date="2026-12-01", idempotency_key=key(), **where)
    return await call(m, token, "add_transaction", arguments)


def lines(draft):
    return {c["category"]: c["amount"] for c in draft["category_allocations"]}


def said(draft, *words):
    """The preview's sentences that have all the words."""
    return [
        w
        for w in draft["warnings"] + draft["assumptions"]
        if all(word in w for word in words)
    ]


# --- one name -----------------------------------------------------------------------


@pytest.mark.parametrize("part", [0, 1, 2])
async def test_a_line_with_the_name_of_mitas_is_that_line(mcp, seed, part):
    m, token, _ = await someone(mcp, seed)
    alone = lines(await preview(m, token))
    for code in sorted(ENGINE_BUCKETS)[part::3]:
        name = PLAN_LABELS[code]
        for spelled in (name, name.upper(), code):
            for extra in ({}, {"replaces": []}):
                own = dict(label=spelled, amount="200.00", **extra)
                draft = await preview(m, token, budget_lines=[own])
                mine = line_of(draft, f"my:{spelled}")
                assert (mine["amount"], mine["replaces"]) == ("200.00", [code])
                assert where_is(draft, code) is None, (spelled, extra)
                assert draft["user_set_total"] == "200.00"
                # nothing else left the plan
                assert set(lines(draft)) == (set(alone) - {code}) | {f"my:{spelled}"}
                [told] = said(draft, spelled, "has the name of MITA's")
                assert "another name" in told


async def test_an_expense_counts_on_the_one_line(mcp, seed, connection):
    """Seven lines of the user's own, named as MITA's: every expense recorded
    under a category of theirs, and one said for the line by name."""
    m, token, user = await someone(mcp, seed)
    own = [
        {"label": PLAN_LABELS[code], "amount": "200.00"} for code in sorted(RECORDED_AS)
    ]
    draft = await preview(m, token, budget_lines=own)
    await save(m, token, draft)
    for category in RECORDED_AS.values():
        await spends(m, token, "50.00", category=category)
    await spends(m, token, "7.00", budget_line="Fuel")
    status = await call(m, token, "get_budget_status")
    spent = {c["category"]: c["spent"] for c in status["categories"]}
    for code in RECORDED_AS:
        mine = f"my:{PLAN_LABELS[code]}"
        assert spent[mine] == ("57.00" if code == "transport gas" else "50.00"), code
        assert code not in spent and RECORDED_AS[code] not in spent, code
    assert status["total_spent"] == "357.00"  # each expense once
    month = await call(m, token, "get_calendar_month")
    names = [c["category_label"] for c in month["categories"]]
    assert len(names) == len(set(names)), names
    assert line_of(month, "my:Fuel")["remaining"] == "143.00"
    # the answer is kept: said once, then it is simply the user's Fuel
    again = await preview(m, token)
    assert again["changes"] == [] and not said(again, "has the name of MITA's")
    [january] = (await open_months(connection, user, JANUARY)).values()
    assert total(january, "my:Fuel") == D("200.00")
    assert not set(january) & set(RECORDED_AS)


async def test_the_users_fuel_in_a_personalized_budget(mcp, seed):
    """MITA suggests nothing there, so nothing was budgeted twice - and still
    the fuel recorded as gas was spending outside the user's Fuel."""
    m, token, _ = await person(mcp, seed, income="6000.00")
    draft = await preview(m, token, budget_lines=[{"label": "Fuel", "amount": "200"}])
    assert set(lines(draft)) == {"my:Fuel"}
    assert "transport gas" not in {x["category"] for x in draft["not_included"]}
    await save(m, token, draft)
    await spends(m, token, "50.00", category="gas")
    status = await call(m, token, "get_budget_status")
    fuel = line_of(status, "my:Fuel")
    assert (fuel["spent"], fuel["remaining"]) == ("50.00", "150.00")
    assert "gas" not in {c["category"] for c in status["categories"]}


async def test_what_was_said_about_mitas_line_is_said_about_theirs(mcp, seed):
    """Coffee described first, its amount sent later under the same name."""
    m, token, _ = await someone(mcp, seed)
    await call(m, token, "save_spending_patterns", {"patterns": [COFFEE]})
    draft = await preview(
        m, token, budget_lines=[{"label": "Coffee", "amount": "60.00"}]
    )
    assert where_is(draft, "coffee") is None
    line = line_of(draft, "my:Coffee")
    assert (line["amount"], len(line["purchases"])) == ("60.00", 23)
    counted = await preview(
        m, token, budget_lines=[{"label": "Coffee", "amount_is": "purchases"}]
    )
    assert line_of(counted, "my:Coffee")["amount"] == "115.00"


async def test_a_saved_month_with_both_lines_waits_for_the_user(mcp, seed, connection):
    """A month saved by 2.13.1 holds the user's Fuel and MITA's. It stays as it
    is on every surface; the next preview joins them and says what changes."""
    m, token, user = await someone(mcp, seed)
    # what 2.13.1 saved: both lines, and nothing about replacing
    petrol = await preview(
        m, token, budget_lines=[{"label": "Petrol", "amount": "200.00"}]
    )
    await save(m, token, petrol)
    for change in (
        "UPDATE daily_plan SET category = 'my:Fuel' "
        "WHERE user_id = :u AND category = 'my:Petrol'",
        "UPDATE mcp_budget_lines SET line_key = 'my:Fuel' WHERE user_id = :u",
    ):
        await connection.execute(text(change), {"u": user.id})
    await spends(m, token, "50.00", category="gas")
    status = await call(m, token, "get_budget_status")
    assert line_of(status, "my:Fuel")["spent"] == "0.00"
    assert line_of(status, "transport gas")["spent"] == "50.00"
    draft = await preview(m, token)
    changed = {c["category"]: (c["before"], c["after"]) for c in draft["changes"]}
    assert changed["transport gas"] == (lines(petrol)["transport gas"], None)
    assert "my:Fuel" not in changed
    assert len(said(draft, "Fuel", "has the name of MITA's")) == 1
    await save(m, token, draft)
    status = await call(m, token, "get_budget_status")
    assert line_of(status, "my:Fuel")["spent"] == "50.00"
    assert "transport gas" not in {c["category"] for c in status["categories"]}


async def test_what_chatgpt_says_a_line_replaces_stands(mcp, seed):
    """ "My Fuel is the bus": strange, and still the user's word. MITA's Fuel
    stays and the preview points at the two names."""
    m, token, _ = await someone(mcp, seed)
    own = {"label": "Fuel", "amount": "200.00", "replaces": ["transport public"]}
    draft = await preview(m, token, budget_lines=[own])
    assert line_of(draft, "my:Fuel")["replaces"] == ["transport public"]
    assert where_is(draft, "transport gas")[0] == "budgeted"
    assert said(draft, "same name as MITA's 'Fuel' line")


# --- one word for several lines ---------------------------------------------------------


@pytest.mark.parametrize(
    "word, candidates",
    [
        ("Food", {"groceries", "dining out"}),
        ("Transport", {"transport gas", "transport public"}),
        ("Gas", {"transport gas"}),  # or the gas bill
        ("Shopping", {"clothing"}),
        ("Insurance", {"insurance medical"}),
    ],
)
async def test_an_unclear_word_is_asked_about_and_never_joined(
    mcp, seed, word, candidates
):
    m, token, _ = await someone(mcp, seed)
    own = {"label": word, "amount": "300.00"}
    draft = await preview(m, token, budget_lines=[own])
    assert line_of(draft, f"my:{word}")["replaces"] == []
    assert candidates < set(lines(draft))
    [asked] = said(draft, f"{word} $300.00", "?") or said(draft, f"{word} $300.00")
    for code in candidates:
        assert f"'{code}'" in asked
        assert PLAN_LABELS[code] in asked and lines(draft)[code] in asked.replace(
            ",", ""
        )
    assert "replaces" in asked
    # the answer, whatever it is, is the end of it
    [one, *_] = sorted(candidates)
    answered = await preview(m, token, budget_lines=[dict(own, replaces=[one])])
    assert where_is(answered, one) is None
    rest = candidates - {one}
    assert rest <= set(lines(answered))
    every = await preview(
        m, token, budget_lines=[dict(own, replaces=sorted(candidates))]
    )
    assert not candidates & set(lines(every))
    assert not said(every, f"{word} $300.00")


async def test_a_name_mita_does_not_know_is_taken_as_other_spending(mcp, seed):
    m, token, _ = await someone(mcp, seed)
    own = [
        {"label": "Cigarettes", "amount": "90.00"},
        {"label": "Benzin", "amount": "200.00"},
    ]
    draft = await preview(m, token, budget_lines=own)
    assert where_is(draft, "transport gas")[0] == "budgeted"
    [told] = said(draft, "Benzin and Cigarettes", "other spending")
    assert "replaces" in told
    # nothing of MITA's own left to mix them with: nothing to say
    m, token, _ = await person(mcp, seed, income="6000.00")
    draft = await preview(m, token, budget_lines=own)
    assert not said(draft, "other spending")


# --- a saved payment ---------------------------------------------------------------------


async def refused(m, token, **arguments):
    result = await m.call(token, "preview_monthly_budget", arguments)
    assert result.is_error, result.content[0].text
    return result.content[0].text


@pytest.mark.parametrize(
    "name, category, line",
    [
        ("Rent", "rent", "Rent"),
        ("Maple Apartments", "rent", "rent"),  # one rent, whatever it is called
        ("Netflix", "subscriptions", "NETFLIX"),
        ("Cleaner", "other", "Cleaner"),
    ],
)
async def test_a_saved_payment_is_not_budgeted_again(mcp, seed, name, category, line):
    m, token, _ = await someone(mcp, seed)
    if name != "Rent":
        await pays(m, token, name, category, "80.00")
    before = await preview(m, token)
    words = await refused(m, token, budget_lines=[{"label": line, "amount": "80.00"}])
    assert name in words and "twice" in words and "review_recurring_expense" in words
    # another name is another expense
    draft = await preview(
        m, token, budget_lines=[{"label": f"{line} extras", "amount": "80.00"}]
    )
    assert draft["fixed_obligations_total"] == before["fixed_obligations_total"]
    assert line_of(draft, f"my:{line} extras")["amount"] == "80.00"


async def test_a_weekly_payment_and_a_payment_that_starts_later(mcp, seed):
    m, token, _ = await someone(mcp, seed)
    await pays(m, token, "Cleaner", "other", "40.00", "weekly", 4)
    assert "a week" in await refused(
        m, token, budget_lines=[{"label": "Cleaner", "amount": "160.00"}]
    )
    # a payment first due in January holds no money of December's
    later = {
        "name": "Swimming",
        "amount": "60.00",
        "category": "entertainment",
        "recurrence": "monthly",
        "first_date": "2027-01-10",
        "idempotency_key": key(),
    }
    await call(m, token, "add_recurring_expense", later)
    swimming = {"label": "Swimming", "amount": "60.00"}
    draft = await preview(m, token, budget_lines=[swimming])
    assert line_of(draft, "my:Swimming")["amount"] == "60.00"
    assert "twice" in await refused(m, token, month="2027-01", budget_lines=[swimming])


async def test_a_payment_saved_after_the_line_is_asked_about(mcp, seed, connection):
    """The line came first. Nothing is taken out by itself: the plan, the next
    month and every preview keep both until the user has said."""
    m, token, user = await someone(mcp, seed)
    internet = {"label": "Internet", "amount": "60.00"}
    draft = await preview(m, token, budget_lines=[internet])
    await pays(m, token, "Internet", "utilities", "60.00")
    # the confirmed preview is no longer the month's budget
    result = await m.call(
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    assert result.is_error
    rows = await connection.execute(
        text("SELECT count(*) FROM daily_plan WHERE user_id = :u"), {"u": user.id}
    )
    assert rows.scalar() == 0

    m, token, user = await someone(mcp, seed)
    await save(m, token, await preview(m, token, budget_lines=[internet]))
    await pays(m, token, "Internet", "utilities", "60.00")
    both = await preview(m, token)
    assert line_of(both, "my:Internet")["amount"] == "60.00"
    [asked] = said(both, "Internet is in the plan twice")
    assert "?" in asked and "remove_lines" in asked and "$60.00 a month" in asked
    january = await preview(m, token, month="2027-01")
    assert len(said(january, "Internet is in the plan twice")) == 1
    once = await preview(m, token, remove_lines=["Internet"])
    assert "my:Internet" not in lines(once)
    assert not said(once, "in the plan twice")
    assert once["fixed_obligations_total"] == "1310.00"


async def test_mitas_guess_gives_way_to_a_payment_of_the_same_name(mcp, seed):
    """Groceries on a weekly standing order: MITA suggested $468 beside it."""
    m, token, _ = await someone(mcp, seed)
    before = lines(await preview(m, token))
    assert "groceries" in before
    await pays(m, token, "Groceries", "groceries", "100.00", "weekly", 4)
    draft = await preview(m, token)
    assert "groceries" not in lines(draft)
    assert draft["fixed_obligations_total"] == "1650.00"
    [told] = said(draft, "Groceries", "suggestion")
    assert "$100.00 a week" in told
    # what the user described themselves is theirs: asked, not left out
    weekly = dict(
        line="groceries",
        kind="planned",
        frequency="weekly",
        weekdays=["saturday"],
        typical_amount="80.00",
    )
    both = await preview(m, token, spending_patterns=[weekly])
    assert lines(both)["groceries"] == "320.00"
    [asked] = said(both, "Groceries is in the plan twice")
    assert "?" in asked and "$320.00" in asked


async def test_a_personalized_budget_does_not_offer_the_payment_again(mcp, seed):
    m, token, _ = await person(mcp, seed, income="6000.00")
    offered = {x["category"] for x in (await preview(m, token))["not_included"]}
    assert "groceries" in offered
    await pays(m, token, "Groceries", "groceries", "100.00", "weekly", 4)
    draft = await preview(m, token)
    assert {x["category"] for x in draft["not_included"]} == offered - {"groceries"}


async def test_a_payment_for_the_same_kind_of_spending_is_pointed_out(mcp, seed):
    """A meal box is groceries, or part of them; health insurance is what MITA
    suggests as Medical insurance. MITA says so and changes nothing."""
    m, token, _ = await someone(mcp, seed)
    before = lines(await preview(m, token))
    await pays(m, token, "Meal box", "groceries", "90.00")
    await pays(m, token, "Blue Shield", "insurance", "210.00")
    draft = await preview(m, token)
    assert set(lines(draft)) == set(before)
    [told] = said(draft, "Meal box ($90.00 a month) and Groceries")
    assert "Blue Shield ($210.00 a month) and Medical insurance" in told
    assert "not_applicable" in told
    without = await preview(
        m,
        token,
        spending_patterns=[
            {"line": line, "kind": "not_applicable"}
            for line in ("groceries", "insurance medical")
        ],
    )
    assert not said(without, "Meal box ($90.00 a month) and")


async def test_a_line_called_like_a_kind_of_payment_is_asked_about(mcp, seed):
    """ "Subscriptions, $50" beside a saved Netflix: with it, or besides it?"""
    m, token, _ = await someone(mcp, seed)
    await pays(m, token, "Netflix", "subscriptions", "15.00")
    await pays(m, token, "Spotify", "subscriptions", "11.00", day=12)
    draft = await preview(
        m, token, budget_lines=[{"label": "Subscriptions", "amount": "50.00"}]
    )
    assert line_of(draft, "my:Subscriptions")["amount"] == "50.00"
    [asked] = said(draft, "Subscriptions $50.00", "?")
    assert "Netflix ($15.00 a month)" in asked and "Spotify ($11.00 a month)" in asked


# --- the savings target -----------------------------------------------------------------


async def test_savings_are_set_aside_once(mcp, seed):
    m, token, _ = await someone(mcp, seed)
    savings = {"label": "Savings", "amount": "400.00"}
    words = await refused(m, token, budget_lines=[savings])
    assert "$400.00" in words and "twice" in words
    assert "monthly_savings_target" in words
    # no target: the line is only a line, and a target set later is a question
    m, token, _ = await someone(mcp, seed, savings="0.00")
    await save(m, token, await preview(m, token, budget_lines=[savings]))
    target = {"monthly_savings_target": "300.00"}
    await call(m, token, "update_financial_profile", target)
    both = await preview(m, token)
    [asked] = said(both, "Savings is in the plan twice")
    assert "$400.00" in asked and "$300.00" in asked and "?" in asked


# --- nothing is lost on the way -------------------------------------------------------------


async def test_two_lines_of_one_name_join_neither(mcp, seed):
    """ "Fuel" and "transport gas" are both MITA's Fuel: which of the two takes
    its place is not MITA's to say."""
    m, token, _ = await someone(mcp, seed)
    draft = await preview(
        m,
        token,
        budget_lines=[
            {"label": "Fuel", "amount": "200.00"},
            {"label": "transport gas", "amount": "50.00"},
        ],
    )
    assert line_of(draft, "my:Fuel")["replaces"] == []
    assert line_of(draft, "my:transport gas")["replaces"] == []
    assert where_is(draft, "transport gas")[0] == "budgeted"
    assert said(draft, "same name as MITA's 'Fuel' line")


async def test_the_other_line_can_be_named_and_kept(mcp, seed):
    """The user has two cars: their Fuel is one of MITA's, "Second car" is not."""
    m, token, _ = await someone(mcp, seed)
    draft = await preview(
        m,
        token,
        budget_lines=[
            {"label": "Fuel", "amount": "200.00"},
            {"label": "Second car", "amount": "90.00"},
        ],
    )
    await save(m, token, draft)
    await spends(m, token, "50.00", category="gas")
    await spends(m, token, "30.00", budget_line="Second car")
    status = await call(m, token, "get_budget_status")
    assert line_of(status, "my:Fuel")["spent"] == "50.00"
    assert line_of(status, "my:Second car")["spent"] == "30.00"
    assert status["total_spent"] == "80.00"
    later = mcp.at(on(2026, 12, 20))
    assert (await preview(later, token))["changes"] == []

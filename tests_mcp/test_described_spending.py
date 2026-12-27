"""Nothing the user described leaves the budget without a word (2.13.2).

Found while the website's example month was played on MITA 2.13.1: a person who
buys a $5 coffee on every working day got a budget with no Coffee line and no
sentence about it - $115.00 a month in December 2026. Four ways a described
expense was lost, each reproduced on the unchanged release candidate first:

* coffee and flights, on every schedule and at every income: the engine took an
  amount only for a line its onboarding answers had given a share
  (``app/tests/test_described_lines_engine.py``);
* the same two lines described without a price: MITA has no figure of its own
  for them, and nobody was asked;
* a line of the user's own described with its days and price and no monthly
  amount;
* a line described after the month was saved, when the saved plan does not hold
  it: "saved", nothing to review.

Now a described expense is in the budget, or named among what no money was left
for, or named with one question - and MITA invents no price.

Fictional person: $3,600 a month after tax, $400 of savings, rent of $1,250 on
the 1st. December 2026 begins on a Tuesday and has 23 working days.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import get_args

import pytest
from sqlalchemy import text

from app.mcp.categories import EXPENSE_LABELS, PLAN_LABELS
from app.mcp.tools.inputs import ExpenseCategory
from app.mcp.tools.spending import MAX_PATTERNS
from app.services.core.engine.user_budget_lines import ENGINE_BUCKETS
from tests_mcp.conftest import structured
from tests_mcp.test_money_consistency import look, plan_rows

D = Decimal
WORKING_DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday"]
WEEKEND = ["saturday", "sunday"]
# how it is said: (the pattern, how many purchases December 2026 has)
SCHEDULES = {
    "every day": (dict(kind="planned", frequency="daily"), 31),
    "Monday to Friday": (
        dict(kind="planned", frequency="weekdays", weekdays=WORKING_DAYS),
        23,
    ),
    "Saturdays and Sundays": (
        dict(kind="planned", frequency="weekdays", weekdays=WEEKEND),
        8,
    ),
    "every Saturday": (
        dict(kind="planned", frequency="weekly", weekdays=["saturday"]),
        4,
    ),
    "about once a week": (dict(kind="planned", frequency="weekly"), 4),
    "once a week, Saturday or Sunday": (
        dict(kind="planned", frequency="weekly", weekdays=WEEKEND),
        4,
    ),
    "every two weeks from Dec 4": (
        dict(kind="planned", frequency="biweekly", next_date="2026-12-04"),
        2,
    ),
    "every two weeks from Jan 8": (
        dict(kind="planned", frequency="biweekly", next_date="2027-01-08"),
        0,
    ),
    "four times a month": (
        dict(kind="planned", frequency="times_per_month", times_per_month=4),
        4,
    ),
    "on the 15th": (dict(kind="planned", frequency="monthly", days_of_month=[15]), 1),
    "on the 31st": (dict(kind="planned", frequency="monthly", days_of_month=[31]), 1),
    "on the 5th and the 20th": (
        dict(kind="planned", frequency="dates", days_of_month=[5, 20]),
        2,
    ),
    "whenever": (dict(kind="flexible"), 0),
}
EVERY_WORKING_DAY = "every Monday, Tuesday, Wednesday, Thursday, Friday"
# MITA's lines it has no figure of its own for: only an amount budgets them
NO_FIGURE = {"coffee", "flights"}
COFFEE = dict(
    line="coffee",
    kind="planned",
    frequency="weekdays",
    weekdays=WORKING_DAYS,
    typical_amount="5.00",
)


def on(year: int, month: int, day: int) -> datetime:
    return datetime(year, month, day, 17, 0, tzinfo=timezone.utc)  # noon in New York


def key() -> str:
    return str(uuid.uuid4())


async def call(m, token, tool, arguments=None):
    result = await m.call(token, tool, arguments or {})
    assert not result.is_error, result.content[0].text
    return structured(result)


async def person(
    mcp,
    seed,
    *,
    income="3600.00",
    rent="1250.00",
    savings="400.00",
    described=True,
    start=on(2026, 12, 1),
):
    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    m = mcp.at(start)
    token = m.token(user)
    profile = {
        "monthly_net_income": income,
        "currency": "USD",
        "timezone": "America/New_York",
        "household_size": 1,
        "monthly_savings_target": savings,
        "country": "US",
    }
    await call(m, token, "update_financial_profile", profile)
    if rent is not None:
        await call(
            m,
            token,
            "add_recurring_expense",
            {
                "name": "Rent",
                "amount": rent,
                "category": "rent",
                "recurrence": "monthly",
                "day_of_month": 1,
                "idempotency_key": key(),
            },
        )
    if described:
        answers = [
            {
                "topic": "regular_payments",
                "answer": "none" if rent is None else "described",
            },
            {"topic": "everyday_spending", "answer": "described"},
        ]
        await call(m, token, "update_financial_profile", {"setup_answers": answers})
    return m, token, user


async def preview(m, token, **arguments):
    draft = await call(m, token, "preview_monthly_budget", arguments)
    whole = (
        D(draft["fixed_obligations_total"])
        + D(draft["savings_allocation"])
        + sum((D(c["amount"]) for c in draft["category_allocations"]), D(0))
    )
    # every cent of the income is somewhere, whatever was described
    assert whole == D(draft["plan_total"])
    assert whole + D(draft["unallocated"]) == D(draft["stated_monthly_income"])
    return draft


async def save(m, token, draft):
    return await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )


def line_of(payload, line):
    rows = payload.get("category_allocations") or payload["categories"]
    found = [x for x in rows if x["category"] == line]
    assert len(found) == 1, (line, [x["category"] for x in rows])
    return found[0]


def where_is(draft, line):
    """What a preview says about a described line; None when it says nothing."""
    for item in draft["category_allocations"]:
        if item["category"] == line:
            return "budgeted", item["amount"]
    for item in draft["unfunded_lines"]:
        if item["category"] == line:
            return "no money left", item["requested"]
    for item in draft.get("described_not_budgeted") or []:
        if item["category"] == line:
            assert item["question"] in " ".join(draft["warnings"])
            return "asked", item["reason"]
    return None


# --- every line, every schedule ---------------------------------------------------


@pytest.mark.parametrize("line", sorted(ENGINE_BUCKETS))
async def test_every_line_on_every_schedule_is_budgeted_or_asked_about(mcp, seed, line):
    m, token, _ = await person(mcp, seed)
    seen = {}
    for said, (pattern, purchases) in SCHEDULES.items():
        for price in ("5.00", None):
            words = dict(pattern, line=line)
            if price is not None:
                words["typical_amount"] = price
            draft = await preview(m, token, spending_patterns=[words])
            found = where_is(draft, line)
            seen[said, price] = found
            if price is not None and purchases:
                # exactly what the user said: purchases x price
                assert found == ("budgeted", str(D(price) * purchases)), (said, found)
                shown = line_of(draft, line)
                assert shown["spending_type"] == "planned"
                assert len(shown["purchases"]) == purchases
                assert {p["amount"] for p in shown["purchases"]} == {price}
                assert shown["amount_basis"]["basis"] == "planned_pattern"
            elif line in NO_FIGURE:
                reason = (
                    "no_purchase_this_month"
                    if pattern["kind"] == "planned" and not purchases
                    else "no_amount"
                )
                assert found == ("asked", reason), (said, price, found)
            else:
                # MITA has a figure of its own for these nine lines
                assert found is not None and found[0] == "budgeted", (said, found)
    assert None not in seen.values(), [k for k, v in seen.items() if v is None]


@pytest.mark.parametrize("described", [True, False])
async def test_the_working_day_coffee_is_in_the_budget_and_in_the_calendar(
    mcp, seed, described
):
    """The case it was found on: 23 working days x $5.00."""
    m, token, _ = await person(mcp, seed, described=described)
    kept = await call(m, token, "save_spending_patterns", {"patterns": [COFFEE]})
    assert kept["saved"][0]["pattern"] == EVERY_WORKING_DAY
    draft = await preview(m, token)
    coffee = line_of(draft, "coffee")
    assert (coffee["amount"], coffee["line_status"]) == ("115.00", "user_confirmed")
    assert len(coffee["purchases"]) == 23
    assert coffee["purchases"][0] == {
        "date": "2026-12-01",
        "amount": "5.00",
        "proposed": False,
    }
    saved = await save(m, token, draft)
    assert saved["plan_total"] == draft["plan_total"]
    month = await call(m, token, "get_calendar_month")
    line = line_of(month, "coffee")
    assert (line["planned"], line["spent"], line["remaining"]) == (
        "115.00",
        "0.00",
        "115.00",
    )
    assert line["pattern"] == EVERY_WORKING_DAY
    dated = {
        day["date"]: item["planned"]
        for day in month["days"]
        for item in day["purchases"]
        if item["category"] == "coffee"
    }
    assert len(dated) == 23 and set(dated.values()) == {"5.00"}
    now = await call(m, token, "get_spending_now")
    assert ("coffee", "5.00") in {(i["line"], i["amount"]) for i in now["items"]}


async def test_what_is_kept_first_and_previewed_later_is_asked_about_too(mcp, seed):
    """Said once with ``save_spending_patterns``, in another conversation: the
    preview still knows, and a price given later answers the question."""
    m, token, _ = await person(mcp, seed)
    words = {k: v for k, v in COFFEE.items() if k != "typical_amount"}
    kept = await call(m, token, "save_spending_patterns", {"patterns": [words]})
    assert any("Coffee" in n and "?" in n for n in kept["notes"]), kept["notes"]
    draft = await preview(m, token)
    assert where_is(draft, "coffee") == ("asked", "no_amount")
    asked = draft["described_not_budgeted"][0]
    assert asked["category_label"] == "Coffee"
    assert (asked["pattern"], asked["purchases"]) == (EVERY_WORKING_DAY, 23)
    assert asked["proposed_amount"] is None  # MITA invents no price
    saved = await save(m, token, draft)
    assert any(asked["question"] in n for n in saved["notes"]), saved["notes"]

    answered = await preview(m, token, month="2026-12", spending_patterns=[COFFEE])
    assert where_is(answered, "coffee") == ("budgeted", "115.00")
    assert answered["described_not_budgeted"] == []


async def test_a_monthly_amount_answers_the_question_too(mcp, seed):
    """ "Coffee whenever, about $60 a month": a line of the user's own."""
    m, token, _ = await person(mcp, seed)
    whenever = dict(line="coffee", kind="flexible")
    draft = await preview(m, token, spending_patterns=[whenever])
    assert where_is(draft, "coffee") == ("asked", "no_amount")
    own = {"label": "Coffee", "amount": "60.00", "replaces": ["coffee"]}
    answered = await preview(m, token, budget_lines=[own], spending_patterns=[whenever])
    assert line_of(answered, "my:Coffee")["amount"] == "60.00"
    assert answered["described_not_budgeted"] == []


@pytest.mark.parametrize("price", ["5.00", None])
async def test_one_name_is_one_coffee_never_two(mcp, seed, price):
    """Coffee described in one conversation; its amount sent in another as a
    line of the user's own, without saying it is MITA's Coffee: the same name
    is the same coffee - never asked for again, never budgeted twice."""
    m, token, _ = await person(mcp, seed)
    words = dict(COFFEE, typical_amount=price)
    await call(m, token, "save_spending_patterns", {"patterns": [words]})
    own = {"label": "Coffee", "amount": "60.00"}
    draft = await preview(m, token, budget_lines=[own])
    one = await preview(m, token, budget_lines=[dict(own, replaces=["coffee"])])
    for shown in (draft, one):
        assert shown["described_not_budgeted"] == []
        assert where_is(shown, "coffee") is None
        line = line_of(shown, "my:Coffee")
        assert (line["amount"], len(line["purchases"])) == ("60.00", 23)
    joined = [w for w in draft["warnings"] if "has the name of MITA's Coffee" in w]
    assert len(joined) == 1  # said when MITA joins them by the name alone
    assert not any("has the name of MITA's" in w for w in one["warnings"])
    await save(m, token, draft)
    status = await call(m, token, "get_setup_status")
    assert not any("not in" in n for n in status["notes"]), status["notes"]
    again = await preview(m, token)
    assert again["changes"] == [] and where_is(again, "coffee") is None


async def test_a_bill_described_as_spending_is_the_saved_bill(mcp, seed):
    """ "Rent on the 1st", said as spending too: it is the saved payment."""
    m, token, _ = await person(mcp, seed)
    rent = dict(line="Rent", kind="planned", frequency="monthly", days_of_month=[1])
    kept = await call(m, token, "save_spending_patterns", {"patterns": [rent]})
    assert not any("Rent" in n and "?" in n for n in kept["notes"]), kept["notes"]
    is_saved = "budgeted as those: Rent ($1,250.00 a month)"
    assert any(is_saved in n for n in kept["notes"]), kept["notes"]
    draft = await preview(m, token)
    assert draft["described_not_budgeted"] == []
    assert draft["fixed_obligations_total"] == "1250.00"
    assert any(is_saved in a for a in draft["assumptions"]), draft["assumptions"]
    # taking it out as a budget line would leave the rent where it is
    refused = await m.call(token, "preview_monthly_budget", {"remove_lines": ["Rent"]})
    assert refused.is_error and "not one of the user's" in refused.content[0].text


async def pays(m, token, name, category, amount="45.00", day=10):
    arguments = {
        "name": name,
        "amount": amount,
        "category": category,
        "recurrence": "monthly",
        "day_of_month": day,
        "idempotency_key": key(),
    }
    await call(m, token, "add_recurring_expense", arguments)


def on_the_fifth(line):
    return dict(
        line=line,
        kind="planned",
        frequency="monthly",
        days_of_month=[5],
        typical_amount="30.00",
    )


@pytest.mark.parametrize(
    "payment, category, line",
    [
        ("Netflix", "subscriptions", "Subscriptions"),
        ("Electricity", "utilities", "Utilities"),
        ("Car insurance", "insurance", "Insurance"),
        ("Storage unit", "other", "Other"),
    ],
)
async def test_a_payment_of_the_same_kind_does_not_hide_another_expense(
    mcp, seed, payment, category, line
):
    """Subscriptions of $30 on the 5th beside a saved Netflix of $45 on the
    10th: MITA cannot know that they are one, so it asks and never drops one."""
    m, token, _ = await person(mcp, seed)
    await pays(m, token, payment, category)
    words = {"patterns": [on_the_fifth(line)]}
    kept = await call(m, token, "save_spending_patterns", words)
    assert any(line in n and "$30.00" in n for n in kept["notes"]), kept["notes"]
    draft = await preview(m, token)
    assert where_is(draft, f"my:{line}") == ("asked", "own_line_without_amount")
    # and says how to answer when they are one after all
    question = draft["described_not_budgeted"][0]["question"]
    assert "saved regular payments" in question and "remove_lines" in question
    amount = [{"label": line, "amount": "30.00"}]
    agreed = await preview(m, token, budget_lines=amount)
    assert where_is(agreed, f"my:{line}") == ("budgeted", "30.00")
    assert agreed["fixed_obligations_total"] == "1295.00"
    left_out = await preview(m, token, remove_lines=[line])
    assert where_is(left_out, f"my:{line}") is None
    assert left_out["fixed_obligations_total"] == "1295.00"


async def test_a_home_is_one_payment_whatever_it_is_called(mcp, seed):
    """The rent is saved as "Maple Apartments": "rent" is that payment, and
    MITA says which one it means - $30 on the 5th may be another expense."""
    m, token, _ = await person(mcp, seed, rent="1.00")
    await pays(m, token, "Maple Apartments", "rent", "1250.00")
    await pays(m, token, "Lakeside Bank", "mortgage", "300.00")
    words = {"patterns": [on_the_fifth("Rent"), on_the_fifth("Mortgage")]}
    kept = await call(m, token, "save_spending_patterns", words)
    draft = await preview(m, token)
    assert draft["described_not_budgeted"] == []
    for said in (kept["notes"], draft["assumptions"]):
        [taken_for] = [x for x in said if "Already saved as payments" in x]
        assert "Mortgage (Lakeside Bank, $300.00 a month)" in taken_for
        assert "Rent ($1.00 a month; Maple Apartments, $1,250.00 a month)" in taken_for


async def test_no_name_makes_an_expense_disappear(mcp, seed):
    """Every name MITA has for something of its own - a category, a line of a
    plan - said as spending, beside a saved payment in every category: each one
    is budgeted, asked about, or named as the saved payment it is."""
    m, token, _ = await person(mcp, seed, income="9000.00")
    for category in get_args(ExpenseCategory):
        await pays(m, token, f"Bill for {category}", category, "10.00")
    names = sorted({*EXPENSE_LABELS.values(), *PLAN_LABELS.values()})
    for some in (names[:MAX_PATTERNS], names[MAX_PATTERNS:]):
        words = {"patterns": [on_the_fifth(name) for name in some]}
        await call(m, token, "save_spending_patterns", words)

    draft = await preview(m, token)
    budgeted = {x["category_label"] for x in draft["category_allocations"]}
    asked = {x["category_label"] for x in draft["described_not_budgeted"]}
    [payments] = [a for a in draft["assumptions"] if "Already saved as pay" in a]
    named = {name for name in names if f"{name} (" in payments}
    assert set(names) - budgeted - asked - named == set()
    assert named == {"Mortgage", "Rent"}
    assert len(budgeted) == len(ENGINE_BUCKETS)


@pytest.mark.parametrize(
    "over",
    [
        dict(scheduled_date=date(2026, 11, 10), recurrence=None),
        dict(scheduled_date=date(2027, 1, 5), recurrence=None),
        dict(scheduled_date=date(2026, 9, 5), ends_on=date(2026, 12, 1)),
        dict(scheduled_date=date(2026, 9, 5), status="cancelled"),
    ],
    ids=["one-time and past", "one-time and later", "stopped", "cancelled"],
)
async def test_a_payment_that_is_not_in_the_budget_hides_nothing(mcp, seed, over):
    m, token, user = await person(mcp, seed)
    gym = dict(merchant="Gym", category="healthcare", amount=D("30.00"))
    await seed.scheduled(user, **gym, **over)
    await call(m, token, "save_spending_patterns", {"patterns": [on_the_fifth("Gym")]})
    draft = await preview(m, token)
    assert draft["fixed_obligations_total"] == "1250.00"
    assert where_is(draft, "my:Gym") == ("asked", "own_line_without_amount")


async def test_a_payment_that_begins_later_is_named_as_that(mcp, seed):
    """ "Gym" is saved from January on: December's preview says so itself."""
    m, token, user = await person(mcp, seed)
    gym = dict(merchant="Gym", category="healthcare", amount=D("30.00"))
    await seed.scheduled(user, **gym, scheduled_date=date(2027, 1, 5))
    await call(m, token, "save_spending_patterns", {"patterns": [on_the_fifth("Gym")]})
    draft = await preview(m, token)
    assert where_is(draft, "my:Gym") is None
    assert any("Gym (first due 2027-01-05)" in a for a in draft["assumptions"])
    assert any("Gym ($30.00 a month from Jan 5)" in a for a in draft["assumptions"])


async def test_a_fixed_line_of_the_apps_own_plan_is_not_missing_from_it(mcp, seed):
    """The mobile app's onboarding puts utilities into the plan as a line, with
    no saved payment: what the user calls "Utilities" is in that plan."""
    m, token, user = await person(mcp, seed)
    lines = {"utilities": "120.00", "groceries": "300.00"}
    await seed.plan(user, date(2026, 12, 5), lines)
    words = {"patterns": [on_the_fifth("Utilities"), on_the_fifth("Cat food")]}
    kept = await call(m, token, "save_spending_patterns", words)
    status = await call(m, token, "get_setup_status")
    said = " ".join(kept["notes"] + status["notes"])
    assert "Cat food" in said and "Utilities" not in said, said


# --- the user's own lines -----------------------------------------------------------


@pytest.mark.parametrize("said", sorted(SCHEDULES))
async def test_a_line_of_the_users_own_keeps_its_amount_on_every_schedule(
    mcp, seed, said
):
    m, token, _ = await person(mcp, seed)
    pattern, purchases = SCHEDULES[said]
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Cat food", "amount": "65.37"}],
        spending_patterns=[dict(pattern, line="Cat food")],
    )
    line = line_of(draft, "my:Cat food")
    assert (line["amount"], line["source"]) == ("65.37", "set_by_you")
    assert len(line["purchases"]) == purchases
    if purchases:
        assert sum((D(p["amount"]) for p in line["purchases"]), D(0)) == D("65.37")
    await save(m, token, draft)
    month = await call(m, token, "get_calendar_month")
    assert line_of(month, "my:Cat food")["planned"] == "65.37"
    status = await call(m, token, "get_budget_status")
    assert line_of(status, "my:Cat food")["planned"] == "65.37"


@pytest.mark.parametrize("described", [True, False])
async def test_an_own_line_said_without_a_monthly_amount_is_asked_about(
    mcp, seed, described
):
    """ "Cat food every Saturday, $15": four purchases, $60.00. The amount of a
    line of the user's is theirs to set, so MITA works it out and asks."""
    m, token, _ = await person(mcp, seed, described=described)
    cat_food = dict(
        line="Cat food",
        kind="planned",
        frequency="weekly",
        weekdays=["saturday"],
        typical_amount="15.00",
    )
    kept = await call(m, token, "save_spending_patterns", {"patterns": [cat_food]})
    assert any("Cat food" in n and "60.00" in n for n in kept["notes"]), kept["notes"]
    draft = await preview(m, token)
    assert where_is(draft, "my:Cat food") == ("asked", "own_line_without_amount")
    asked = draft["described_not_budgeted"][0]
    assert (asked["purchases"], asked["typical_amount"], asked["proposed_amount"]) == (
        4,
        "15.00",
        "60.00",
    )
    saved = await save(m, token, draft)
    assert any("Cat food" in n for n in saved["notes"])

    line = {"label": "Cat food", "amount": asked["proposed_amount"]}
    agreed = await preview(m, token, month="2026-12", budget_lines=[line])
    shown = line_of(agreed, "my:Cat food")
    assert shown["amount"] == "60.00"
    assert [p["amount"] for p in shown["purchases"]] == ["15.00"] * 4
    assert agreed["described_not_budgeted"] == []


async def test_an_own_line_with_no_days_and_no_amount_is_asked_about(mcp, seed):
    """ "Cat food, whenever": nothing to work out, so the question is how much
    a month. "No, leave it out" is an answer too: the line is forgotten, even
    when nothing else of the saved plan changes."""
    m, token, _ = await person(mcp, seed)
    whenever = dict(line="Cat food", kind="flexible")
    kept = await call(m, token, "save_spending_patterns", {"patterns": [whenever]})
    assert any("Cat food" in n and "how much a month?" in n for n in kept["notes"])
    draft = await preview(m, token)
    assert where_is(draft, "my:Cat food") == ("asked", "own_line_without_amount")
    asked = draft["described_not_budgeted"][0]
    assert (asked["purchases"], asked["proposed_amount"]) == (0, None)
    await save(m, token, draft)

    out = await preview(m, token, month="2026-12", remove_lines=["cat food"])
    assert out["described_not_budgeted"] == []
    assert (await save(m, token, out))["status"] == "already_saved"
    later = await preview(m, token, month="2026-12")
    assert later["described_not_budgeted"] == []
    status = await call(m, token, "get_setup_status")
    assert "my:Cat food" not in [x["category"] for x in status["spending"]["lines"]]


async def test_a_line_the_user_took_out_is_not_asked_about_again(mcp, seed):
    m, token, _ = await person(mcp, seed)
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Cat food", "amount": "60.00"}],
        spending_patterns=[
            dict(
                line="Cat food", kind="planned", frequency="weekly", weekdays=["friday"]
            )
        ],
    )
    await save(m, token, draft)
    out = await preview(m, token, month="2026-12", remove_lines=["Cat food"])
    assert out.get("described_not_budgeted") == []
    await save(m, token, out)
    later = await preview(m, token, month="2026-12")
    assert later.get("described_not_budgeted") == []
    # and what the user does not have is not asked about either
    no_coffee = [dict(line="coffee", kind="not_applicable")]
    without = await preview(m, token, month="2026-12", spending_patterns=no_coffee)
    assert without.get("described_not_budgeted") == []


async def test_a_line_taken_out_and_described_again_is_asked_about(mcp, seed):
    """Taking a line out is an answer; saying two days later how it is bought
    is a new one."""
    m, token, user = await person(mcp, seed)
    friday = dict(
        line="Cat food",
        kind="planned",
        frequency="weekly",
        weekdays=["friday"],
        typical_amount="15.00",
    )
    line = {"label": "Cat food", "amount": "60.00"}
    draft = await preview(m, token, budget_lines=[line], spending_patterns=[friday])
    await save(m, token, draft)
    out = await preview(m, token, month="2026-12", remove_lines=["Cat food"])
    await save(m, token, out)

    m = mcp.at(on(2026, 12, 3))
    token = m.token(user)
    kept = await call(m, token, "save_spending_patterns", {"patterns": [friday]})
    # the same words as before, said again after the line was taken out
    assert kept["status"] == "unchanged" and kept["plans_to_review"] == ["2026-12"]
    assert any("Cat food" in n and "$60.00" in n for n in kept["notes"]), kept["notes"]
    status = await call(m, token, "get_setup_status")
    assert any("Cat food" in n and "not in" in n for n in status["notes"])
    again = await preview(m, token, month="2026-12")
    assert where_is(again, "my:Cat food") == ("asked", "own_line_without_amount")
    # and out again
    out = await preview(m, token, month="2026-12", remove_lines=["Cat food"])
    assert (await save(m, token, out))["status"] == "already_saved"
    later = await preview(m, token, month="2026-12")
    assert later["described_not_budgeted"] == []


# --- too little money ---------------------------------------------------------------


async def test_too_little_money_names_what_it_does_not_cover(mcp, seed):
    """Bills and savings first; then what the user described; MITA's own
    suggestions give way first. What nothing is left for is named."""
    # 3,600 - 3,100 - 400 = 100.00 left
    m, token, _ = await person(mcp, seed, rent="3100.00", described=False)
    draft = await preview(m, token, spending_patterns=[COFFEE])
    assert where_is(draft, "coffee") == ("budgeted", "100.00")
    assert D(draft["unallocated"]) == 0
    # the user's $5.00 no longer fits 23 times, and the preview says so
    assert any("Coffee" in w and "5.00" in w for w in draft["warnings"])
    assert {u["category"] for u in draft["unfunded_lines"]} == ENGINE_BUCKETS - {
        "coffee",
        "flights",
    }

    # nothing left at all
    m, token, _ = await person(mcp, seed, rent="3200.00", described=False)
    flights = dict(
        line="flights", kind="planned", frequency="monthly", days_of_month=[15]
    )
    draft = await preview(
        m, token, spending_patterns=[COFFEE, dict(flights, typical_amount="180.00")]
    )
    assert draft["category_allocations"] == []
    assert where_is(draft, "coffee") == ("no money left", "115.00")
    assert where_is(draft, "flights") == ("no money left", "180.00")
    assert any("Coffee" in w and "Flights" in w for w in draft["warnings"])


# --- a plan already saved -----------------------------------------------------------


@pytest.mark.parametrize("line", ["coffee", "clothing", "flights", "groceries"])
async def test_a_line_described_after_the_save_is_to_be_reviewed(mcp, seed, line):
    """The saved plan does not hold it: the answer names the month and the
    line, the setup check repeats it, and the plan itself stays untouched."""
    m, token, _ = await person(mcp, seed)
    friday = dict(COFFEE, line="dining out", frequency="weekly", weekdays=["friday"])
    await save(m, token, await preview(m, token, spending_patterns=[friday]))
    before = await call(m, token, "get_calendar_month")

    words = dict(COFFEE, line=line)
    kept = await call(m, token, "save_spending_patterns", {"patterns": [words]})
    assert kept["plans_to_review"] == ["2026-12"]
    name = kept["saved"][0]["category_label"]
    assert any(name in n and "2026-12" in n for n in kept["notes"]), kept["notes"]
    status = await call(m, token, "get_setup_status")
    assert any(name in n and "not in" in n for n in status["notes"]), status["notes"]
    assert await call(m, token, "get_calendar_month") == before

    draft = await preview(m, token, month="2026-12")
    assert where_is(draft, line) == ("budgeted", "115.00")
    await save(m, token, draft)
    status = await call(m, token, "get_setup_status")
    assert not any("not in" in n and name in n for n in status["notes"])


async def test_a_line_the_user_does_not_have_leaves_nothing_to_review(mcp, seed):
    m, token, _ = await person(mcp, seed)
    friday = dict(COFFEE, line="dining out", frequency="weekly", weekdays=["friday"])
    await save(m, token, await preview(m, token, spending_patterns=[friday]))
    words = [dict(line="coffee", kind="not_applicable")]
    kept = await call(m, token, "save_spending_patterns", {"patterns": words})
    assert kept["plans_to_review"] == []


async def test_nothing_changes_a_saved_plan_but_a_new_save(mcp, seed, connection):
    """Reading, describing and previewing leave every stored row as it was."""
    m, token, user = await person(mcp, seed)
    friday = dict(COFFEE, line="dining out", frequency="weekly", weekdays=["friday"])
    await save(m, token, await preview(m, token, spending_patterns=[friday]))

    async def stored():
        rows = await connection.execute(
            text(
                "SELECT id, date, category, planned_amount, spent_amount, "
                "daily_budget, status, plan_json, created_at FROM daily_plan "
                "WHERE user_id = :u ORDER BY id"
            ),
            {"u": user.id},
        )
        return [tuple(row) for row in rows]

    before = await stored()
    assert before
    await call(m, token, "save_spending_patterns", {"patterns": [COFFEE]})
    draft = await preview(m, token, month="2026-12")
    for tool in (
        "get_setup_status",
        "get_budget_status",
        "get_budget_forecast",
        "get_calendar_month",
        "show_financial_calendar",
        "get_financial_summary",
        "get_spending_now",
    ):
        await call(m, token, tool)
    assert await stored() == before
    await save(m, token, draft)
    assert await stored() != before


async def test_a_purchase_only_after_this_month_is_said_when_it_is_planned(mcp, seed):
    """Every two weeks from January 8: December has none. Nothing is asked
    when it is described, December's preview says why it holds nothing, and
    January's holds both purchases."""
    m, token, _ = await person(mcp, seed)
    later = dict(
        line="coffee",
        kind="planned",
        frequency="biweekly",
        next_date="2027-01-08",
        typical_amount="5.00",
    )
    kept = await call(m, token, "save_spending_patterns", {"patterns": [later]})
    assert not any("Coffee" in n for n in kept["notes"]), kept["notes"]
    december = await preview(m, token)
    assert where_is(december, "coffee") == ("asked", "no_purchase_this_month")
    assert "Jan 8" in december["described_not_budgeted"][0]["question"]
    await save(m, token, december)
    status = await call(m, token, "get_setup_status")
    assert not any("Coffee" in n and "not in" in n for n in status["notes"])
    january = await preview(m, token, month="2027-01")
    assert where_is(january, "coffee") == ("budgeted", "10.00")
    assert january["described_not_budgeted"] == []


# --- spending on it -------------------------------------------------------------------

GROCERIES = dict(
    line="groceries",
    kind="planned",
    frequency="weekly",
    weekdays=["saturday"],
    typical_amount="110.00",
)
FRIDAY = dict(
    line="dining out",
    kind="planned",
    frequency="weekly",
    weekdays=["friday"],
    typical_amount="70.00",
)


async def with_coffee(mcp, seed, *patterns, day=2):
    """Coffee 115.00, groceries 440.00 and dining out 280.00 saved on December
    1; today is December 2."""
    m, token, user = await person(mcp, seed)
    draft = await preview(
        m, token, spending_patterns=[COFFEE, GROCERIES, FRIDAY, *patterns]
    )
    await save(m, token, draft)
    m = mcp.at(on(2026, 12, day))
    return m, m.token(user), user


async def record(m, token, amount, **target):
    return await call(
        m,
        token,
        "add_transaction",
        {"amount": amount, "idempotency_key": key(), **target},
    )


async def test_a_coffee_is_recorded_changed_and_deleted_on_its_own_line(
    mcp, seed, connection
):
    """MITA has no category for a coffee, so the Coffee line could be budgeted
    and never spent from: a coffee went to Dining out."""
    m, token, user = await with_coffee(mcp, seed)
    today = on(2026, 12, 2).date()
    rows = await plan_rows(connection, user, 12)
    before = await look(m, token, connection, user, month=12, today=today)

    added = (await record(m, token, "5.00", budget_line="Coffee"))["transactions"][0]
    assert (added["category"], added["category_label"]) == ("coffee", "Coffee")
    ref = added["ref"]

    async def seen(coffee, dining="280.00", spent="5.00"):
        now = await look(m, token, connection, user, month=12, today=today)
        line, other = now.line("coffee"), now.line("dining out")
        assert (line["planned"], line["remaining"]) == ("115.00", coffee)
        assert (other["planned"], other["remaining"]) == ("280.00", dining)
        assert now.summary["total_spent"] == spent
        assert now.summary["total_planned"] == before.summary["total_planned"]
        for tool, name, arguments in (
            ("get_spending_history", "coffee", {"months": 1}),
            ("list_transactions", "Coffee", {"start_date": "2026-12-01"}),
        ):
            found = await call(m, token, tool, {"category": name, **arguments})
            total = (
                found["months"][-1]["total_spent"]
                if tool == "get_spending_history"
                else found["matching_total"]
            )
            assert D(total) == D("115.00") - D(coffee), (tool, found)
        return now

    after = await seen("110.00")
    assert after.day(2)["spent"] == "5.00" and after.day(2)["planned"] == "5.00"
    await call(m, token, "update_transaction", {"ref": ref, "amount": "6.50"})
    await seen("108.50", spent="6.50")
    await call(m, token, "update_transaction", {"ref": ref, "date": "2026-12-01"})
    assert (await seen("108.50", spent="6.50")).day(1)["spent"] == "6.50"
    await call(m, token, "update_transaction", {"ref": ref, "category": "dining"})
    await seen("115.00", dining="273.50", spent="6.50")
    moved = await call(
        m, token, "update_transaction", {"ref": ref, "budget_line": "coffee"}
    )
    assert moved["transaction"]["category_label"] == "Coffee"
    await seen("108.50", spent="6.50")
    await call(m, token, "delete_transaction", {"ref": ref})
    assert await plan_rows(connection, user, 12) == rows
    end = await look(m, token, connection, user, month=12, today=today)
    assert (end.cal, end.status, end.forecast) == (
        before.cal,
        before.status,
        before.forecast,
    )


async def test_too_much_coffee_is_covered_like_any_other_line(mcp, seed, connection):
    """$130.00 on a $115.00 line: 15.00 over, covered from the budgets ahead -
    the month's money is the same to the cent, bills and savings untouched."""
    m, token, user = await with_coffee(mcp, seed)
    today = on(2026, 12, 2).date()
    before = await look(m, token, connection, user, month=12, today=today)
    await record(m, token, "130.00", budget_line="Coffee")
    seen = await look(m, token, connection, user, month=12, today=today)
    assert seen.summary["total_planned"] == before.summary["total_planned"]
    assert D(seen.summary["left_to_spend"]) == D(before.summary["left_to_spend"]) - D(
        "130.00"
    )
    coffee = seen.line("coffee")
    assert (coffee["planned"], coffee["spent"]) == ("130.00", "130.00")
    left = {
        c["category"]: D(before.line(c["category"])["planned"]) - D(c["planned"])
        for c in seen.cal["categories"]
        if c["planned"] != before.line(c["category"])["planned"]
    }
    assert left.pop("coffee") == D("-15.00")
    assert set(left) <= {"groceries", "dining out"} and sum(left.values()) == D("15.00")


async def test_a_mita_line_by_name_only_where_the_budget_has_it(mcp, seed):
    fuel = dict(
        line="transport gas",
        kind="planned",
        frequency="weekly",
        weekdays=["saturday"],
        typical_amount="35.00",
    )
    m, token, _ = await with_coffee(mcp, seed, fuel)
    # a line a category stands for keeps that category in the records
    for name, stored in (("Fuel", "gas"), ("dining out", "dining")):
        out = await record(m, token, "12.00", budget_line=name)
        assert out["transactions"][0]["category"] == stored
    # and a coffee recorded as eating out is pointed to its line, never moved
    out = await record(m, token, "5.00", category="dining", merchant="Blue Bottle")
    assert out["transactions"][0]["category"] == "dining"
    assert any("Coffee" in n and "budget_line 'coffee'" in n for n in out["notes"])
    out = await record(m, token, "5.00", category="pets")
    assert not any("Coffee" in n for n in out["notes"])
    # no such line in the budget: refused, nothing recorded
    for name in ("Flights", "Scuba"):
        refused = await m.call(
            token,
            "add_transaction",
            {"amount": "180.00", "budget_line": name, "idempotency_key": key()},
        )
        assert refused.is_error and name in refused.content[0].text
    listed = await call(m, token, "list_transactions")
    assert listed["matching_count"] == 4


async def test_a_mita_line_an_own_line_replaces_is_that_line(mcp, seed):
    """ "My coffee" takes the place of MITA's Coffee: one purchase, one line."""
    m, token, user = await person(mcp, seed)
    own = {"label": "Morning cup", "amount": "115.00", "replaces": ["coffee"]}
    draft = await preview(m, token, budget_lines=[own], spending_patterns=[GROCERIES])
    await save(m, token, draft)
    out = await record(m, token, "5.00", budget_line="Coffee")
    assert out["transactions"][0]["category"] == "my:Morning cup"
    # described by MITA's name: the same line, so nothing is missing
    kept = await call(m, token, "save_spending_patterns", {"patterns": [COFFEE]})
    assert kept["saved"][0]["category"] == "my:Morning cup"
    status = await call(m, token, "get_setup_status")
    assert not any("not in" in n for n in status["notes"]), status["notes"]


# --- the user's own records -----------------------------------------------------------


@pytest.mark.parametrize("described", [True, False])
async def test_a_coffee_habit_in_the_records_is_no_longer_dropped(mcp, seed, described):
    """Two full months of coffee recorded, never described: MITA suggests the
    user's own average, or asks whether the line applies - never nothing."""
    m, token, user = await person(mcp, seed, described=described)
    for month in (9, 10, 11):
        for day in (2, 9, 16, 23):
            await seed.txn(user, "7.50", "coffee", on(2026, month, day))
            await seed.txn(user, "60.00", "groceries", on(2026, month, day))
    draft = await preview(m, token)
    if described:
        asked = {x["category"]: x["would_suggest"] for x in draft["not_included"]}
        assert asked["coffee"] == "30.00"
    else:
        coffee = line_of(draft, "coffee")
        assert (coffee["amount"], coffee["line_status"]) == ("30.00", "mita_suggested")
        assert coffee["amount_basis"]["basis"] == "history"
    # described without a price, the records answer: nothing to ask
    words = {k: v for k, v in COFFEE.items() if k != "typical_amount"}
    kept = await call(m, token, "save_spending_patterns", {"patterns": [words]})
    assert not any("Coffee" in n for n in kept["notes"]), kept["notes"]
    known = await preview(m, token)
    assert where_is(known, "coffee") == ("budgeted", "30.00")


# --- the next month --------------------------------------------------------------------


async def test_the_next_month_counts_its_own_days(mcp, seed, connection):
    """January 2027 has 21 working days: 105.00 in the reviewed budget and in
    the month the app opens by itself (test_purchases_month_to_month.py)."""
    from sqlalchemy.orm import Session

    from app.services.monthly_plan_service import ensure_month_plan, month_base_plan

    m, token, user = await person(mcp, seed)
    flights = dict(
        line="flights", kind="planned", frequency="monthly", days_of_month=[31]
    )
    december = await preview(
        m, token, spending_patterns=[COFFEE, dict(flights, typical_amount="180.00")]
    )
    await save(m, token, december)
    january = await preview(m, token, month="2027-01")
    assert where_is(january, "coffee") == ("budgeted", "105.00")
    assert len(line_of(january, "coffee")["purchases"]) == 21
    assert where_is(january, "flights") == ("budgeted", "180.00")
    later = mcp.at(on(2027, 1, 20))
    february = await preview(later, later.token(user), month="2027-02")
    # no 31st in February: the last day, as the user's bills do
    assert where_is(february, "coffee") == ("budgeted", "100.00")
    assert where_is(february, "flights") == ("budgeted", "180.00")

    def roll(sync_connection):
        with Session(
            bind=sync_connection, join_transaction_mode="create_savepoint"
        ) as db:
            assert ensure_month_plan(db, user.id, 2027, 1).source == "rollover"
            return month_base_plan(db, user.id, 2027, 1)

    rows = await connection.run_sync(roll)
    coffee = {day: amount for (day, line), amount in rows.items() if line == "coffee"}
    assert sum(coffee.values(), D(0)) == D("105.00")
    assert len(coffee) == 21 and all(day.weekday() < 5 for day in coffee)
    assert sum(a for (_d, line), a in rows.items() if line == "flights") == D("180.00")

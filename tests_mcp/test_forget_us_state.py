"""P-1b: a user can have the US state forgotten alone (owner approval of
2026-12-22). Every call goes through the real tools; fictional accounts only.

``update_financial_profile(forget_us_state=true)`` removes the state and
nothing else: every other column and row MITA holds about the user is compared
before and after. MITA then behaves exactly as for a household that never
named a state, and no later call brings the state back unless the user names
one again.

Two more places could keep a state the user had taken back (reproduced on
2.13.0, both closed here):

* ``setup_answers`` region ``skipped`` ("I'd rather not say where I live")
  answered "No country is kept for the user" and kept the state and the gross
  income; the country said again brought both back without a word;
* ``users.region`` may name the state too ("US-CA", the budget engine's region
  code): the preview would have gone on using that state's rules.

The household: California, $5,200 a month after tax, $78,000 a year before
tax, one adult. At California's prices MITA suggests groceries $331, dining
out $204 and clothing $85 (worked by hand in ``test_us_spending_amounts``).
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from tests_mcp.conftest import structured

PROFILE = {
    "monthly_net_income": "5200.00",
    "currency": "USD",
    "timezone": "America/Los_Angeles",
    "household_size": 1,
    "monthly_savings_target": "500.00",
    "country": "US",
    "us_state": "US-CA",
    "household_gross_annual_income": "78000",
    "income_regularity": "regular",
    "pay_frequency": "twice_monthly",
    "pay_days": [1, 15],
}
FORGET = {"forget_us_state": True}
AT_CALIFORNIA_PRICES = {
    "groceries": "331.00",
    "dining out": "204.00",
    "clothing": "85.00",
}
# ChatGPT's approximate location, naming the state in every way it can
LOS_ANGELES_HINT = {
    "openai/userLocation": {
        "city": "Los Angeles",
        "region": "California",
        "country": "US",
        "timezone": "America/Los_Angeles",
        "latitude": "34.0522",
        "longitude": "-118.2437",
    }
}


def dec(day: int) -> datetime:
    return datetime(2026, 12, day, 18, 0, tzinfo=timezone.utc)  # 10:00 in LA


def key() -> str:
    return uuid.uuid4().hex


async def call(m, token, tool, arguments=None, meta=None):
    result = await m.call(token, tool, arguments or {}, meta=meta)
    assert not result.is_error, result.content[0].text
    return structured(result)


async def refused(m, token, tool, arguments) -> str:
    result = await m.call(token, tool, arguments)
    assert result.is_error, structured(result)
    return result.content[0].text


async def household(mcp, seed, **changes):
    """A budget of MITA's own lines: the user preferred not to describe their
    everyday spending, so the state's prices set amounts. A change of None
    leaves that fact unsaid."""
    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    m = mcp.at(dec(1))
    token = m.token(user)
    said = {k: v for k, v in {**PROFILE, **changes}.items() if v is not None}
    await call(m, token, "update_financial_profile", said)
    await call(
        m,
        token,
        "update_financial_profile",
        {
            "setup_answers": [
                {"topic": "regular_payments", "answer": "none"},
                {"topic": "everyday_spending", "answer": "skipped"},
            ]
        },
    )
    return user, m, token


async def preview(m, token, **arguments):
    return await call(m, token, "preview_monthly_budget", arguments)


def figures(draft, codes=tuple(AT_CALIFORNIA_PRICES)):
    found = {a["category"]: a["amount"] for a in draft["category_allocations"]}
    return {code: found[code] for code in codes}


def bases(draft, codes=tuple(AT_CALIFORNIA_PRICES)):
    found = {a["category"]: a["amount_basis"] for a in draft["category_allocations"]}
    return {found[code]["basis"] for code in codes}


def without_token(draft) -> dict:
    """The preview's whole answer but its own signature and expiry."""
    return {k: v for k, v in draft.items() if k not in ("draft_token", "expires_at")}


def names_california(payload) -> bool:
    words = json.dumps(payload)
    return "California" in words or "US-CA" in words


async def everything(connection, user) -> dict:
    """Every row MITA holds about this user, in every table that has one."""
    tables = (
        await connection.execute(
            text(
                "SELECT c.table_schema, c.table_name "
                "FROM information_schema.columns c "
                "JOIN information_schema.tables t "
                "USING (table_schema, table_name) "
                "WHERE c.column_name = 'user_id' AND t.table_type = 'BASE TABLE' "
                "AND c.table_schema NOT IN ('pg_catalog', 'information_schema')"
            )
        )
    ).all()
    found = {}
    for schema, table in [*tables, ("public", "users")]:
        column = "id" if table == "users" else "user_id"
        rows = await connection.execute(
            text(
                f'SELECT to_jsonb(t) FROM "{schema}"."{table}" t '
                f"WHERE t.{column}::text = :u"
            ),
            {"u": str(user.id)},
        )
        kept = [dict(row[0]) for row in rows]
        if kept:
            found[table] = sorted(kept, key=lambda r: json.dumps(r, sort_keys=True))
    return found


def differences(before, after) -> list:
    """(table, column, old, new) for everything that is not the same; the time
    a row was last updated is not a fact about the user."""
    found = []
    for table in sorted(set(before) | set(after)):
        old, new = before.get(table, []), after.get(table, [])
        if len(old) != len(new):
            found.append((table, "rows", len(old), len(new)))
            continue
        for a, b in zip(old, new):
            found += [
                (table, column, a[column], b[column])
                for column in a
                if column != "updated_at" and a[column] != b[column]
            ]
    return found


async def stored(connection, user) -> tuple:
    return tuple(
        (
            await connection.execute(
                text(
                    "SELECT p.us_state, p.household_gross_income_min, u.region, "
                    "u.country FROM mcp_user_profiles p "
                    "JOIN users u ON u.id = p.user_id WHERE u.id = :u"
                ),
                {"u": user.id},
            )
        ).one()
    )


async def lived_in(mcp, seed):
    """An account with something in every place MITA keeps a user's data."""
    user, m, token = await household(mcp, seed)
    for name, amount, category, day in (
        ("Rent", "1400.00", "rent", 5),
        ("Gym", "40.00", "subscriptions", 20),
    ):
        await call(
            m,
            token,
            "add_recurring_expense",
            {
                "name": name,
                "amount": amount,
                "category": category,
                "recurrence": "monthly",
                "day_of_month": day,
                "idempotency_key": key(),
            },
        )
    await call(
        m,
        token,
        "update_financial_profile",
        {"setup_answers": [{"topic": "regular_payments", "answer": "described"}]},
    )
    await call(
        m,
        token,
        "save_spending_patterns",
        {
            "patterns": [
                {
                    "line": "groceries",
                    "kind": "planned",
                    "frequency": "weekly",
                    "weekdays": ["saturday"],
                }
            ]
        },
    )
    await call(
        m,
        token,
        "create_savings_goal",
        {
            "title": "Emergency fund",
            "target_amount": "3000.00",
            "category": "emergency_fund",
            "idempotency_key": key(),
        },
    )
    draft = await preview(
        m,
        token,
        budget_lines=[
            {"label": "Fuel", "amount": "200.00", "replaces": ["transport gas"]}
        ],
    )
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})
    await call(
        m,
        token,
        "add_transaction",
        {
            "amount": "42.00",
            "category": "gas",
            "budget_line": None,
            "merchant": "Shell",
            "idempotency_key": key(),
        },
    )
    await call(
        m,
        token,
        "set_spending_windows",
        {"line": "Fuel", "decision": "limit_only"},
    )
    return user, m, token


# --- only the state goes -------------------------------------------------------------


async def test_only_the_state_is_forgotten(mcp, seed, connection):
    user, m, token = await lived_in(mcp, seed)
    before = await everything(connection, user)
    assert {
        "users",
        "mcp_user_profiles",
        "mcp_setup_answers",
        "scheduled_expenses",
        "spending_patterns",
        "goals",
        "daily_plan",
        "mcp_budget_lines",
        "transactions",
        "mcp_window_decisions",
    } <= set(before)
    reads = ("get_budget_status", "get_calendar_month", "get_spending_now")
    shown = {tool: await call(m, token, tool) for tool in reads}
    known = (await call(m, token, "get_setup_status"))["known"]

    out = await call(m, token, "update_financial_profile", FORGET)

    assert (out["status"], out["updated_fields"]) == ("updated", ["us_state"])
    assert out["profile"] == {**known, "us_state": None}
    assert out["notes"][0] == (
        "MITA forgot the US state. Nothing else changed: the country, the "
        "incomes, the savings target, the recorded expenses, the spending "
        "patterns and the saved budgets are as they were. From the next preview "
        "MITA uses no state's prices and places the household in no income "
        "fifth. Send us_state again only if the user names a state again."
    )
    assert out["notes"][1] == (
        "The household's gross annual income stays saved, but MITA does not use "
        "it without a state. MITA forgets it too if the user asks."
    )
    after = await everything(connection, user)
    assert differences(before, after) == [
        ("mcp_user_profiles", "us_state", "US-CA", None)
    ]
    # and no other row of theirs names the state, the saved plan included
    assert not names_california(after)
    # what the user sees of the saved month is the same to the last field
    for tool in reads:
        assert await call(m, token, tool) == shown[tool], tool


async def test_forgetting_twice_changes_nothing_the_second_time(mcp, seed, connection):
    user, m, token = await household(mcp, seed)
    await call(m, token, "update_financial_profile", FORGET)
    once = await everything(connection, user)
    later = mcp.at(dec(2))
    for _ in range(2):
        again = await call(later, token, "update_financial_profile", FORGET)
        assert (again["status"], again["updated_fields"]) == ("unchanged", [])
        assert again["notes"][0] == (
            "MITA holds no US state for this user, so there was nothing to forget."
        )
    twice = await everything(connection, user)
    assert twice == once  # not even the time of the last update


async def test_an_account_that_never_named_a_state_has_nothing_to_forget(mcp, seed):
    _user, m, token = await household(
        mcp, seed, us_state=None, household_gross_annual_income=None
    )
    out = await call(m, token, "update_financial_profile", FORGET)
    assert (out["status"], out["updated_fields"]) == ("unchanged", [])
    assert out["profile"]["country"] == "US"


async def test_a_brand_new_account_has_nothing_to_forget(mcp, seed):
    """Nothing said yet, not even a country: an answer, not an error."""
    user = await seed.user(income=None, onboarded=False, country="ZZ")
    m = mcp.at(dec(1))
    out = await call(m, m.token(user), "update_financial_profile", FORGET)
    assert (out["status"], out["updated_fields"]) == ("unchanged", [])
    assert out["profile"]["us_state"] is None
    assert out["notes"][0].startswith("MITA holds no US state for this user")


# --- update and deletion in one call ---------------------------------------------------


@pytest.mark.parametrize("state", ["US-CA", "US-NY"])
async def test_a_state_and_its_deletion_are_refused_together(
    mcp, seed, connection, state
):
    """The same state or another one: MITA does not choose, and nothing else
    sent with the two is saved either."""
    user, m, token = await household(mcp, seed)
    before = await everything(connection, user)
    said = await refused(
        m,
        token,
        "update_financial_profile",
        {**FORGET, "us_state": state, "monthly_net_income": "6000.00"},
    )
    assert "Send either us_state or forget_us_state, not both." in said
    assert await everything(connection, user) == before


async def test_false_is_not_a_request(mcp, seed, connection):
    user, m, token = await household(mcp, seed)
    said = await refused(
        m, token, "update_financial_profile", {"forget_us_state": False}
    )
    assert "Send at least one field" in said
    out = await call(
        m,
        token,
        "update_financial_profile",
        {"forget_us_state": False, "household_size": 2},
    )
    assert out["updated_fields"] == ["household_size"]
    assert (await stored(connection, user))[0] == "US-CA"


async def test_the_state_goes_with_another_fact_in_the_same_call(mcp, seed, connection):
    """No conflict: the gross income can go with it, or a new one can be
    saved, and the country can be confirmed."""
    user, m, token = await household(mcp, seed)
    out = await call(
        m,
        token,
        "update_financial_profile",
        {**FORGET, "country": "US", "household_gross_annual_income": "81000"},
    )
    assert out["updated_fields"] == ["us_state", "household_gross_annual_income"]
    assert out["profile"]["household_gross_annual_income"] == "81000.00"
    assert (await stored(connection, user))[0] is None

    user, m, token = await household(mcp, seed)
    out = await call(
        m,
        token,
        "update_financial_profile",
        {**FORGET, "forget_household_gross_annual_income": True},
    )
    assert out["updated_fields"] == ["us_state", "household_gross_annual_income"]
    assert out["notes"][0].startswith(
        "MITA forgot the US state and the household's gross annual income. "
        "Nothing else changed:"
    )
    assert (await stored(connection, user))[:2] == (None, None)
    assert out["profile"]["monthly_net_income"] == "5200.00"


# --- the budget after it -----------------------------------------------------------------


async def test_the_next_preview_is_that_of_a_household_with_no_state(mcp, seed):
    """The whole answer equals the preview of the same household that never
    named a state: no state, no class and no estimate is invented."""
    _user, m, token = await household(mcp, seed)
    before = await preview(m, token)
    assert figures(before) == AT_CALIFORNIA_PRICES
    assert bases(before) == {"regional_statistics"}
    assert before["income_position"]["income_fifth"] == 2
    assert names_california(before)

    await call(m, token, "update_financial_profile", FORGET)
    # a new conversation on another day, not the one that forgot it
    later = mcp.at(dec(3))
    _other, never, never_token = await household(mcp, seed, us_state=None)
    for month in ("2026-12", "2027-01"):
        after = await preview(later, token, month=month)
        assert not names_california(after)
        assert bases(after) == {"mita_default"}
        found = after["income_position"]
        assert (found["status"], found["tier"], found["income_fifth"]) == (
            "not_classified",
            None,
            None,
        )
        assert [r["code"] for r in found["reasons"]] == ["no_us_state"]
        assert found["us_state"] is None
        reference = next(
            a for a in after["category_allocations"] if a["category"] == "groceries"
        )["amount_basis"]["reference"]
        assert (reference["status"], reference["reason"]) == (
            "insufficient_data",
            "no_us_state",
        )
        control = await preview(later, never_token, month=month)
        assert without_token(after) == without_token(control)
    assert figures(after) != AT_CALIFORNIA_PRICES
    # the income is still the user's net income, planned to the cent
    assert after["stated_monthly_income"] == "5200.00"
    assert after["savings_allocation"] == "500.00"


async def test_no_answer_tells_chatgpt_to_ask_for_the_state(mcp, seed):
    """Forgotten on the user's word: nothing MITA says afterwards sends
    ChatGPT back for it."""
    _user, m, token = await household(mcp, seed)
    out = await call(m, token, "update_financial_profile", FORGET)
    answers = [
        out,
        await call(m, token, "get_setup_status"),
        await preview(m, token),
        await call(m, token, "get_regional_context"),
    ]
    words = json.dumps(answers)
    assert "ask for the state" not in words
    assert "has not said which US state" not in words
    assert "It is optional: only the user can name it." in words


async def test_a_preview_made_with_the_state_cannot_be_saved_after_it(
    mcp, seed, connection
):
    user, m, token = await household(mcp, seed)
    draft = await preview(m, token)
    await call(m, token, "update_financial_profile", FORGET)
    said = await refused(
        m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]}
    )
    assert "preview" in said.lower()
    assert "daily_plan" not in await everything(connection, user)
    fresh = await preview(m, token)
    saved = await call(
        m, token, "save_monthly_budget", {"draft_token": fresh["draft_token"]}
    )
    assert saved["status"] == "saved"
    status = await call(m, token, "get_budget_status")
    planned = {c["category_label"]: c["planned"] for c in status["categories"]}
    assert planned["Groceries"] == figures(fresh)["groceries"] != "331.00"


# --- never brought back without the user -------------------------------------------------


async def test_nothing_brings_the_state_back_but_the_user(mcp, seed, connection):
    user, m, token = await household(mcp, seed)
    await call(m, token, "update_financial_profile", FORGET)
    everyday = (
        ("get_setup_status", {}),
        ("update_financial_profile", {"country": "US"}),
        ("update_financial_profile", {"timezone": "America/Los_Angeles"}),
        ("update_financial_profile", {"household_gross_annual_income": "81000"}),
        ("update_financial_profile", {"regional_comparisons": False}),
        ("update_financial_profile", {"regional_comparisons": True}),
        ("get_regional_context", {}),
        ("preview_monthly_budget", {}),
        ("get_setup_status", {}),
    )
    for tool, arguments in everyday:
        # ChatGPT's own location hint names California on every call
        answer = await call(m, token, tool, arguments, meta=LOS_ANGELES_HINT)
        assert not names_california(answer), tool
        assert (await stored(connection, user))[0] is None, tool
    # the user names a state again: that is their choice, and it works
    out = await call(m, token, "update_financial_profile", {"us_state": "US-NY"})
    assert out["profile"]["us_state"] == "US-NY"
    draft = await preview(m, token)
    assert draft["income_position"]["us_state_name"] == "New York"
    assert bases(draft) == {"regional_statistics"}


async def test_a_user_who_will_not_say_where_they_live_leaves_no_state(
    mcp, seed, connection
):
    """Before: "No country is kept for the user", with US-CA and $78,000 still
    saved, and the country said again brought both back without a word."""
    user, m, token = await household(mcp, seed)
    out = await call(
        m,
        token,
        "update_financial_profile",
        {"setup_answers": [{"topic": "region", "answer": "skipped"}]},
    )
    assert (await stored(connection, user)) == (None, None, None, "ZZ")
    assert {"us_state", "household_gross_annual_income"} <= set(out["updated_fields"])
    assert (out["profile"]["country"], out["profile"]["us_state"]) == (None, None)
    assert any(
        note.startswith(
            "No country is kept for the user, and MITA forgot the US state and "
            "the household's gross annual income"
        )
        for note in out["notes"]
    )
    assert out["profile"]["monthly_net_income"] == "5200.00"
    back = await call(m, token, "update_financial_profile", {"country": "US"})
    assert back["profile"]["us_state"] is None
    assert back["profile"]["household_gross_annual_income"] is None


async def test_a_state_left_by_an_earlier_version_never_comes_back(
    mcp, seed, connection
):
    """An account that said "I'd rather not say" to 2.13.0 still holds the
    state and the income with no country. Neither returns when the country is
    confirmed, and saying it once more removes both."""
    leftovers = text(
        "UPDATE mcp_user_profiles SET us_state = 'US-CA', "
        "household_gross_income_min = 78000, household_gross_income_year = 2026 "
        "WHERE user_id = :u"
    )
    skipped = {"setup_answers": [{"topic": "region", "answer": "skipped"}]}

    user, m, token = await household(mcp, seed)
    await call(m, token, "update_financial_profile", skipped)
    await connection.execute(leftovers, {"u": user.id})
    m = mcp.at(dec(2))
    back = await call(m, token, "update_financial_profile", {"country": "US"})
    assert (await stored(connection, user)) == (None, None, None, "US")
    assert back["profile"]["us_state"] is None
    assert not names_california(await preview(m, token))

    user, m, token = await household(mcp, seed)
    await call(m, token, "update_financial_profile", skipped)
    await connection.execute(leftovers, {"u": user.id})
    m = mcp.at(dec(2))
    again = await call(m, token, "update_financial_profile", skipped)
    assert (await stored(connection, user)) == (None, None, None, "ZZ")
    assert again["updated_fields"] == ["us_state", "household_gross_annual_income"]


# --- the budget engine's own region code ---------------------------------------------------


@pytest.mark.parametrize("region", ["US-CA", "us-ca", "California"])
async def test_a_state_in_the_accounts_region_is_forgotten_too(
    mcp, seed, connection, region
):
    """``users.region`` can hold "US-CA" (the engine's code for California's
    rules). Forgetting only the profile's column would leave MITA using them."""
    user, m, token = await household(mcp, seed)
    await connection.execute(
        text("UPDATE users SET region = :r WHERE id = :u"),
        {"r": region, "u": user.id},
    )
    m = mcp.at(dec(2))
    assert names_california(await preview(m, token))
    before = await everything(connection, user)
    out = await call(m, token, "update_financial_profile", FORGET)
    assert out["updated_fields"] == ["us_state"]
    assert differences(before, await everything(connection, user)) == [
        ("mcp_user_profiles", "us_state", "US-CA", None),
        ("users", "region", region, None),
    ]
    after = await preview(m, token)
    assert not names_california(after)
    assert any("rules for region US are used" in a for a in after["assumptions"])
    again = await call(m, token, "update_financial_profile", FORGET)
    assert again["status"] == "unchanged"


@pytest.mark.parametrize("region", ["US", "Canada", "UK", "Europe"])
async def test_a_region_that_is_no_state_stays(mcp, seed, connection, region):
    """The app's own setting is not the state, and is not touched."""
    user, m, token = await household(mcp, seed)
    await connection.execute(
        text("UPDATE users SET region = :r WHERE id = :u"),
        {"r": region, "u": user.id},
    )
    await call(mcp.at(dec(2)), token, "update_financial_profile", FORGET)
    assert (await stored(connection, user))[2] == region


async def test_an_app_region_survives_the_first_confirmed_country(
    mcp, seed, connection
):
    """Confirming the United States is no request to forget: a region chosen
    in the app stays until the user asks, or will not say where they live."""
    user = await seed.user(income=None, onboarded=False, country="US")
    await connection.execute(
        text("UPDATE users SET region = 'US-CA' WHERE id = :u"), {"u": user.id}
    )
    m = mcp.at(dec(1))
    token = m.token(user)
    out = await call(m, token, "update_financial_profile", {"country": "US"})
    assert "us_state" not in out["updated_fields"]
    assert (await stored(connection, user))[2] == "US-CA"
    await call(
        m,
        token,
        "update_financial_profile",
        {"setup_answers": [{"topic": "region", "answer": "skipped"}]},
    )
    assert (await stored(connection, user)) == (None, None, None, "ZZ")

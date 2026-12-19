"""A US household's income position through the real tools (owner brief
2026-12-18, §6; evidence B3-B5).

Only the state the user named and the household's gross annual income they
stated place it — among the state's household income fifths (Census ACS
2025, B19080; ``app/regional/us_reference.py``). Never the monthly net
income times twelve, never per person, never a tax factor, never MITA's own
US thresholds (2.11's "provisional label"). The state position itself sets
no amount: the amounts come from the household's NATIONAL income fifth at its
state's prices (owner brief 2026-12-19, ``tests_mcp/test_us_spending_amounts.py``).
Fictional households only.
"""

from __future__ import annotations

from datetime import datetime, timezone

from tests_mcp.conftest import structured

DEC_18 = datetime(2026, 12, 18, 18, 0, tzinfo=timezone.utc)  # 10:00 in LA
CA_LIMITS = ["40559.00", "80662.00", "128661.00", "208169.00"]


async def call(m, token, tool, arguments=None):
    result = await m.call(token, tool, arguments or {})
    assert not result.is_error, result.content[0].text
    return structured(result)


async def refused(m, token, tool, arguments) -> str:
    result = await m.call(token, tool, arguments)
    assert result.is_error, structured(result)
    return result.content[0].text


async def household(mcp, seed, *, net="5200.00", **us):
    user = await seed.user(currency="USD", tz="UTC", income=None, country="ZZ")
    m = mcp.at(DEC_18)
    token = m.token(user)
    profile = {
        "monthly_net_income": net,
        "currency": "USD",
        "timezone": "America/Los_Angeles",
        "household_size": 2,
        "country": "US",
        **us,
    }
    saved = await call(m, token, "update_financial_profile", profile)
    return user, m, token, saved


async def position(m, token):
    draft = await call(m, token, "preview_monthly_budget")
    return draft["income_position"], draft


def amounts(draft):
    return {a["category"]: a["amount"] for a in draft["category_allocations"]}


async def test_the_same_gross_income_in_california_and_mississippi(mcp, seed):
    _u, m_ca, t_ca, saved = await household(
        mcp, seed, us_state="US-CA", household_gross_annual_income="78000"
    )
    assert {"us_state", "household_gross_annual_income"} <= set(saved["updated_fields"])
    ca, ca_draft = await position(m_ca, t_ca)
    _u, m_ms, t_ms, _ = await household(
        mcp, seed, us_state="us-ms", household_gross_annual_income="78000.00"
    )
    ms, ms_draft = await position(m_ms, t_ms)
    assert (ca["status"], ca["basis"], ca["income_fifth"], ca["tier"]) == (
        "classified",
        "official_statistics",
        2,
        "lower_middle",
    )
    assert (ms["status"], ms["income_fifth"], ms["tier"]) == (
        "classified",
        4,
        "upper_middle",
    )
    assert (ca["us_state"], ca["us_state_name"], ms["us_state"]) == (
        "US-CA",
        "California",
        "US-MS",
    )
    assert ca["annual_fifth_upper_limits"] == CA_LIMITS
    assert ca["gross_annual_income"] == "78000.00"
    assert ca["income_fifth_to"] is None and ca["reasons"] == []
    assert "Census Bureau" in ca["source"] and "B19080" in ca["source"]
    assert "Never the monthly net income times twelve" in ca["method"]
    assert any(
        "second fifth of household incomes in California" in a
        for a in ca_draft["assumptions"]
    )
    # Changed deliberately (owner brief 2026-12-19, §2): 2.12's first cut
    # pinned the same plan in both states. Now the state fifth still sets no
    # amount, but both households are in the same NATIONAL income fifth (the
    # third), so their evidence-backed lines differ by the states' price
    # levels only: 6,002 × √(2/2.5) × 1.04619 (CA goods) ÷ 12 = 468.03 and
    # × 0.95954 (MS) = 429.27.
    ca_lines, ms_lines = amounts(ca_draft), amounts(ms_draft)
    assert (ca_lines["groceries"], ms_lines["groceries"]) == ("468.00", "429.00")


async def test_a_range_gives_a_range_of_fifths(mcp, seed):
    _u, m, token, _ = await household(
        mcp,
        seed,
        us_state="US-CA",
        household_gross_annual_income="70000",
        household_gross_annual_income_to="90000",
    )
    found, draft = await position(m, token)
    assert (found["status"], found["income_fifth"], found["income_fifth_to"]) == (
        "provisional",
        2,
        3,
    )
    assert [r["code"] for r in found["reasons"]] == ["range_spans_fifths"]
    assert any("second to middle fifth" in a for a in draft["assumptions"])
    known = (await call(m, token, "get_setup_status"))["known"]
    assert (
        known["us_state"],
        known["household_gross_annual_income"],
        known["household_gross_annual_income_to"],
    ) == ("US-CA", "70000.00", "90000.00")


async def test_near_a_limit_is_provisional(mcp, seed):
    # California's P40 is 80,662 with a 90 % margin of error of 452
    _u, m, token, _ = await household(
        mcp, seed, us_state="US-CA", household_gross_annual_income="80500"
    )
    found, _ = await position(m, token)
    assert (found["status"], found["income_fifth"]) == ("provisional", 2)
    assert [r["code"] for r in found["reasons"]] == ["near_cutoff"]


async def test_the_net_income_never_places_a_household(mcp, seed):
    """$20,000 a month after tax would be the top fifth anywhere if MITA
    multiplied it by twelve: without the gross income it is not classified."""
    _u, m, token, _ = await household(mcp, seed, net="20000.00", us_state="US-CA")
    found, draft = await position(m, token)
    assert (found["status"], found["tier"], found["income_fifth"]) == (
        "not_classified",
        None,
        None,
    )
    assert [r["code"] for r in found["reasons"]] == ["no_gross_income"]
    assert any(
        "Never tell the user they have an income class" in a
        for a in draft["assumptions"]
    )
    _u, m2, token2, _ = await household(
        mcp, seed, household_gross_annual_income="78000"
    )
    found, _ = await position(m2, token2)
    assert [r["code"] for r in found["reasons"]] == ["no_us_state"]
    await call(m2, token2, "update_financial_profile", {"regional_comparisons": False})
    found, _ = await position(m2, token2)
    assert (found["status"], found["reasons"][0]["code"]) == (
        "not_classified",
        "turned_off",
    )


async def test_us_fields_belong_to_a_us_household(mcp, seed):
    user = await seed.user(currency="EUR", tz="UTC", income=None, country="ZZ")
    m = mcp.at(DEC_18)
    token = m.token(user)
    text_ = await refused(
        m,
        token,
        "update_financial_profile",
        {"country": "BG", "us_state": "US-CA"},
    )
    assert "for the United States" in text_
    _u, m, token, _ = await household(mcp, seed)
    text_ = await refused(m, token, "update_financial_profile", {"us_state": "US-PR"})
    assert "not one of the 50 US states or DC" in text_
    saved = await call(m, token, "update_financial_profile", {"us_state": "US-DC"})
    assert saved["updated_fields"] == ["us_state"]
    text_ = await refused(
        m,
        token,
        "update_financial_profile",
        {"household_gross_annual_income_to": "90000"},
    )
    assert "upper end of a range" in text_
    text_ = await refused(
        m,
        token,
        "update_financial_profile",
        {
            "household_gross_annual_income": "90000",
            "household_gross_annual_income_to": "70000",
        },
    )
    assert "upper end is below its lower end" in text_


async def test_another_country_forgets_the_state_and_the_gross_income(mcp, seed):
    _u, m, token, _ = await household(
        mcp, seed, us_state="US-CA", household_gross_annual_income="78000"
    )
    moved = await call(m, token, "update_financial_profile", {"country": "CA"})
    assert {"country", "us_state", "household_gross_annual_income"} <= set(
        moved["updated_fields"]
    )
    known = (await call(m, token, "get_setup_status"))["known"]
    assert (known["us_state"], known["household_gross_annual_income"]) == (None, None)

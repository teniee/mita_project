"""What US households are offered for MITA's own lines (owner brief
2026-12-19, §2), through the real tools. Fictional households only.

Groceries, dining out and clothing take national BLS Consumer Expenditure
Survey 2025 spending of the household's NATIONAL income fifth (ACS 2025
national limits on its stated gross annual income, chosen apart from its
state fifth), × sqrt(household size ÷ the group's persons per consumer
unit), × the state's BEA price parity ÷ 100, ÷ 12, whole dollars
(``app/regional/us_spending.py``). Every expected figure below is worked by
hand from the FRED values in ``app/regional/data/us_spending_2025.json``:

    CE group 3 (gross $66,789–$105,373): groceries 6,002, dining out 3,699,
    clothing 1,541 a year, 2.5 persons per consumer unit
    CA goods 104.619, other services 104.445; MS goods 95.954, other 98.891

    CA, 1 person: 6,002 × √(1/2.5) = 3,795.98 × 1.04619 ÷ 12 = 330.94 → 331

Fuel has no verified 2025 figure: a fuel line keeps MITA's generic share and
says why; a fuel line the user set stays exactly theirs.
"""

from __future__ import annotations

from decimal import Decimal as D

from tests_mcp.test_us_income_position import call, household

STATISTICS = "regional_statistics"


async def preview(m, token, **arguments):
    return await call(m, token, "preview_monthly_budget", arguments or None)


def lines(draft):
    return {a["category"]: a for a in draft["category_allocations"]}


def figures(draft, *codes):
    found = lines(draft)
    return {code: found[code]["amount"] for code in codes}


async def us_household(mcp, seed, state, gross, size, net="5200.00", **extra):
    _u, m, token, _ = await household(
        mcp,
        seed,
        net=net,
        us_state=state,
        household_gross_annual_income=gross,
        **extra,
    )
    await call(m, token, "update_financial_profile", {"household_size": size})
    return m, token


async def test_california_and_mississippi_at_78000_before_tax(mcp, seed):
    """The same gross income: California's second fifth, Mississippi's
    fourth — and the same NATIONAL group (the third), so the difference in
    amounts is the states' price levels, applied once."""
    m_ca, t_ca = await us_household(mcp, seed, "US-CA", "78000", 1)
    m_ms, t_ms = await us_household(mcp, seed, "US-MS", "78000", 1)
    ca, ms = await preview(m_ca, t_ca), await preview(m_ms, t_ms)
    assert (
        ca["income_position"]["income_fifth"],
        ms["income_position"]["income_fifth"],
    ) == (2, 4)
    assert figures(ca, "groceries", "dining out", "clothing") == {
        "groceries": "331.00",
        "dining out": "204.00",
        "clothing": "85.00",
    }
    assert figures(ms, "groceries", "dining out", "clothing") == {
        "groceries": "304.00",
        "dining out": "193.00",
        "clothing": "78.00",
    }
    basis = lines(ca)["groceries"]["amount_basis"]
    assert basis["basis"] == STATISTICS
    ref = basis["reference"]
    assert (ref["households"], ref["income_fifth"], ref["geographic_scope"]) == (
        "income_fifth",
        3,
        "country_at_state_prices",
    )
    assert ref["inputs"] == {
        "annual_mean_per_consumer_unit": "6002",
        "persons_per_consumer_unit": "2.5",
        "household_scale": "0.632456",
        "regional_price_parity": "104.619",
        "price_parity_line": "goods",
        "price_factor": "1.046190",
        "monthly_exact": "330.94",
        "series": ["CXUFOODHOMELB0104M", "CXU980010LB0104M"],
    }
    assert "Consumer Expenditure Surveys 2025" in ref["source"]
    assert "California" in ref["source"] and "B19080" in ref["source"]
    assert "never the monthly net income × 12" in ref["method"]
    dining = lines(ms)["dining out"]["amount_basis"]["reference"]["inputs"]
    assert (dining["regional_price_parity"], dining["price_parity_line"]) == (
        "98.891",
        "other",
    )
    detail = lines(ca)["dining out"]["amount_basis"]["detail"]
    assert "middle national income fifth" in detail
    assert "includes households that spent nothing" in detail
    words = " ".join(ca["assumptions"])
    assert "the position itself sets no amount" in words
    assert "at California's price level (BEA)" in words


async def test_two_income_groups_in_one_state(mcp, seed):
    """California at $45,000 (national second fifth) and at $150,000
    (national fourth): different groups' spending, the same prices."""
    m_lo, t_lo = await us_household(mcp, seed, "US-CA", "45000", 1)
    m_hi, t_hi = await us_household(mcp, seed, "US-CA", "150000", 1)
    low, high = await preview(m_lo, t_lo), await preview(m_hi, t_hi)
    # 5,079 × √(1/2.1) × 1.04619 ÷ 12 = 305.56; 7,504 × √(1/2.9) … = 384.17
    assert figures(low, "groceries", "dining out", "clothing") == {
        "groceries": "306.00",
        "dining out": "143.00",
        "clothing": "69.00",
    }
    assert figures(high, "groceries", "dining out", "clothing") == {
        "groceries": "384.00",
        "dining out": "256.00",
        "clothing": "117.00",
    }
    assert lines(low)["groceries"]["amount_basis"]["reference"]["income_fifth"] == 2
    assert lines(high)["groceries"]["amount_basis"]["reference"]["income_fifth"] == 4


async def test_one_person_and_a_family_of_four(mcp, seed):
    """√(4/2.5) = 1.264911: twice one person's figure, not four times."""
    m1, t1 = await us_household(mcp, seed, "US-CA", "78000", 1)
    m4, t4 = await us_household(mcp, seed, "US-CA", "78000", 4, net="6500.00")
    one, four = await preview(m1, t1), await preview(m4, t4)
    assert figures(one, "groceries", "dining out", "clothing") == {
        "groceries": "331.00",
        "dining out": "204.00",
        "clothing": "85.00",
    }
    assert figures(four, "groceries", "dining out", "clothing") == {
        "groceries": "662.00",
        "dining out": "407.00",
        "clothing": "170.00",
    }
    ref = lines(four)["groceries"]["amount_basis"]["reference"]
    assert (ref["household_size"], ref["inputs"]["household_scale"]) == (4, "1.264911")


async def test_a_car_owner_and_someone_without_a_car(mcp, seed):
    """No verified 2025 US fuel figure: a car owner's fuel line keeps MITA's
    generic share and says why; without a car the line is not budgeted and
    its money is shown as freed."""
    m_car, t_car = await us_household(mcp, seed, "US-CA", "78000", 1)
    await call(
        m_car,
        t_car,
        "save_spending_patterns",
        {"patterns": [{"line": "transport gas", "kind": "flexible"}]},
    )
    m_no, t_no = await us_household(mcp, seed, "US-CA", "78000", 1)
    await call(
        m_no,
        t_no,
        "save_spending_patterns",
        {"patterns": [{"line": "transport gas", "kind": "not_applicable"}]},
    )
    car, no_car = await preview(m_car, t_car), await preview(m_no, t_no)
    fuel = lines(car)["transport gas"]["amount_basis"]
    assert fuel["basis"] == "mita_default"
    assert fuel["reference"]["status"] == "insufficient_data"
    assert fuel["reference"]["reason"] == "no_verified_figure"
    assert "transport gas" not in lines(no_car)
    # the money the fuel line would have had is shown, never hidden
    assert D(no_car["freed_money"]["total"]) == D(lines(car)["transport gas"]["amount"])
    # the evidence-backed lines are the same household's either way
    assert figures(car, "groceries", "dining out") == figures(
        no_car, "groceries", "dining out"
    )


async def test_a_fuel_limit_the_user_set_stays_200(mcp, seed):
    m, token = await us_household(mcp, seed, "US-CA", "78000", 1)
    draft = await preview(
        m,
        token,
        budget_lines=[
            {"label": "Fuel", "amount": "200.00", "replaces": ["transport gas"]}
        ],
    )
    mine = lines(draft)["my:Fuel"]
    assert (mine["amount"], mine["amount_basis"]["basis"]) == ("200.00", "user_amount")
    assert "transport gas" not in lines(draft)
    assert lines(draft)["groceries"]["amount"] == "331.00"


async def test_a_range_across_two_national_fifths_uses_every_household(mcp, seed):
    """$60,000–$70,000 crosses the national limit of $66,788: no group, so
    groceries and clothing take every consumer unit's figures (6,491 and
    2,010 a year, 2.4 persons) and dining out keeps MITA's share, saying why."""
    m, token = await us_household(
        mcp,
        seed,
        "US-CA",
        "60000",
        1,
        household_gross_annual_income_to="70000",
    )
    draft = await preview(m, token)
    # 6,491 × √(1/2.4) × 1.04619 ÷ 12 = 365.29; 2,010 × … = 113.11
    assert figures(draft, "groceries", "clothing") == {
        "groceries": "365.00",
        "clothing": "113.00",
    }
    ref = lines(draft)["groceries"]["amount_basis"]["reference"]
    assert (ref["households"], ref["income_fifth"]) == ("all_households", None)
    dining = lines(draft)["dining out"]["amount_basis"]
    assert dining["basis"] == "mita_default"
    assert dining["reference"]["reason"] == "range_spans_groups"


async def test_without_a_state_there_is_no_price_level(mcp, seed):
    _u, m, token, _ = await household(mcp, seed, household_gross_annual_income="78000")
    draft = await preview(m, token)
    groceries = lines(draft)["groceries"]["amount_basis"]
    assert groceries["basis"] == "mita_default"
    assert groceries["reference"]["reason"] == "no_us_state"


async def test_turned_off_statistics_set_nothing(mcp, seed):
    m, token = await us_household(mcp, seed, "US-CA", "78000", 1)
    await call(m, token, "update_financial_profile", {"regional_comparisons": False})
    draft = await preview(m, token)
    for code in ("groceries", "dining out", "clothing"):
        basis = lines(draft)[code]["amount_basis"]
        assert basis["basis"] == "mita_default" and basis.get("reference") is None


async def test_the_figures_fit_the_net_income(mcp, seed):
    """The budget is the NET income: a $1,900 month with a $1,500 rent
    leaves too little for every figure, so the weakest evidence gives way
    first and nothing is planned beyond the income."""
    m, token = await us_household(mcp, seed, "US-CA", "78000", 1, net="1900.00")
    await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": "Rent",
            "amount": "1500.00",
            "category": "rent",
            "recurrence": "monthly",
            # due after today (the 18th), so December holds it
            "day_of_month": 20,
            "idempotency_key": "rent-us-fit",
        },
    )
    draft = await preview(m, token)
    planned = sum(D(a["amount"]) for a in draft["category_allocations"])
    assert planned <= D("1900.00")
    groceries = lines(draft)["groceries"]["amount_basis"]
    assert groceries["basis"] == STATISTICS
    assert groceries["requested"] == "331.00"
    assert groceries["scaled_to_fit"] is True
    assert D(lines(draft)["groceries"]["amount"]) < D("331.00")

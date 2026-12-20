"""The packaged US spending dataset (2.12, ``app/regional/us_spending.py``):
pinned, cross-checked against the owner's appendix (QA data only), and the
rules that choose a group and scale a household. Pure: no database."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

from app.regional import us_reference
from app.regional import us_spending as us

APPENDIX = json.loads(
    (Path(__file__).parent / "fixtures" / "us" / "MITA_US_2025_qa.json").read_text()
)
DEC_19 = date(2026, 12, 19)


def test_the_dataset_is_the_reviewed_one():
    raw = json.loads(us.DATA.read_text())
    assert us._canonical(raw) == us.CONTENT_SHA256
    assert raw["survey_year"] == 2025
    # every BLS input is a 2025 observation read from its FRED page
    fred = [s for s in raw["sources"] if s["id"].startswith("CXU")]
    assert len(fred) == 30
    assert {s["observation_year"] for s in fred} == {2025}
    assert all(
        s["url"] == f"https://fred.stlouisfed.org/series/{s['id']}" for s in fred
    )
    # BLS's own workbook (Table 1101), byte for byte the one the builder read,
    # and the release whose Technical Note publishes the group limits
    table = next(s for s in raw["sources"] if s["id"] == "bls_cex_2025_table_1101")
    assert table["sha256"] == (
        "0840fc77d70ecbf348b11c86cb107c4286255f51814740f34f008cfc2c1b1796"
    )
    assert table["url"].endswith("cu-income-quintiles-before-taxes-2025.xlsx")
    assert table["rows"]["GASFUEL"] == "Gasoline and other fuels"
    assert table["rows"]["lower_limits"] == "Lower limit"
    groups = raw["ce_income_groups"]
    assert groups["release"] == (
        "https://www.bls.gov/news.release/archives/cesan_10292026.htm"
    )
    assert "$32,623 for the second quintile" in groups["release_quote"]
    assert "$160,635 for the highest quintile" in groups["release_quote"]
    # no Census stand-in is left in the dataset
    assert "national_fifth" not in raw
    assert not any("b19080" in s["id"] for s in raw["sources"])


def test_the_groups_are_bls_own_2025_limits():
    """BLS CE 2025, Technical Note "Income Quintiles": lower bounds $32,623 /
    $60,056 / $99,007 / $160,635 (quintiles 2-5)."""
    assert us.ce_lower_limits() == (D(32623), D(60056), D(99007), D(160635))


def test_every_figure_matches_the_owners_appendix():
    """The appendix (QA only) and FRED agree to the dollar on every item MITA
    uses, every income fifth, the incomes and every consumer unit."""
    national = APPENDIX["national"]
    for item in ("FOODHOME", "FOODAWAY", "APPAREL"):
        mine = [int(us.group(g).items[item]) for g in range(1, 6)]
        assert mine == national["ce_annual_mean_by_q"][item], item
        assert (
            int(us.group(0).items[item])
            == national["ce_all_units_annual_means_selected"][item]
        )
    assert [int(us.group(g).income_before_taxes) for g in range(1, 6)] == national[
        "ce_mean_pretax_income_by_q"
    ]


def test_fuel_is_gasoline_and_other_fuels_from_table_1101():
    """BLS's 2025 workbook, row "Gasoline and other fuels", Mean, annual
    dollars per consumer unit (households that bought none included); FRED
    has no 2025 series for it and the retired GASOIL item is never used."""
    raw = json.loads(us.DATA.read_text())
    assert [raw["groups"][str(g)]["items"]["GASFUEL"] for g in range(6)] == [
        2503,
        1246,
        1924,
        2503,
        3208,
        3652,
    ]
    assert raw["item_sources"]["GASFUEL"] == "bls_cex_2025_table_1101"
    assert not any("GASOIL" in s["id"] for s in raw["sources"])
    by_class, by_country = us.references(
        state_code="US-CA",
        currency="USD",
        gross_low=D("78000"),
        gross_high=None,
        household_size=1,
        today=DEC_19,
    )
    fuel = by_class["fuel"]
    # 2,503 × √(1/2.5) × 1.04619 ÷ 12 = 138.01
    assert (fuel.quintile, fuel.exact_monthly, fuel.household_amount) == (
        3,
        D("138.01"),
        D("138"),
    )
    assert fuel.series == (
        "BLS CE 2025 Table 1101: Gasoline and other fuels, Third 20 percent",
        "CXU980010LB0104M",
    )
    assert "includes_households_that_spent_nothing" in fuel.quality_flags
    # every consumer unit: 2,503 × √(1/2.4) × 1.04619 ÷ 12 = 140.86
    assert by_country["fuel"].exact_monthly == D("140.86")


@pytest.mark.parametrize(
    "income,group",
    [
        ("1", 1),
        ("32622", 1),
        ("32623", 2),  # a limit is the lowest income of its group
        ("32624", 2),
        ("60055", 2),
        ("60056", 3),
        ("60057", 3),
        ("63000", 3),  # the Census stand-in said 2 (its limit was 66,788)
        ("78000", 3),
        ("99006", 3),
        ("99007", 4),
        ("99008", 4),
        ("160634", 4),
        ("160635", 5),
        ("160636", 5),
        ("1000000", 5),
    ],
)
def test_the_ce_group_of_a_gross_income(income, group):
    assert us.ce_group(D(income)) == group


def test_a_range_has_a_group_only_inside_one_group():
    assert us.ce_group(D("70000"), D("90000")) == 3
    assert us.ce_group(D("60056"), D("99006")) == 3
    assert us.ce_group(D("60000"), D("70000")) is None  # 60,000 is group 2
    assert us.ce_group(D("99006"), D("99007")) is None
    assert us.ce_group(D("160635"), D("900000")) == 5


def test_63000_was_misplaced_by_the_census_stand_in():
    """The brief's case: $63,000 is BLS's third group; the ACS national
    fifth MITA used before put it in the second (limit 66,788)."""
    acs = APPENDIX["national"]["hh_quintile_upper_limits_2025"]
    assert 1 + sum(1 for limit in acs if D("63000") > limit) == 2
    assert us.ce_group(D("63000")) == 3


def test_78000_in_california_and_mississippi():
    """The state position and the spending group are chosen apart: $78,000
    is California's second fifth and Mississippi's fourth (Census ACS 2025
    B19080), and BLS's third group in both."""
    assert us_reference.quintile(D("78000"), us_reference.state("US-CA")) == 2
    assert us_reference.quintile(D("78000"), us_reference.state("US-MS")) == 4
    assert us.ce_group(D("78000")) == 3


def test_every_group_mean_income_lies_in_its_group():
    bounds = (D(0),) + us.ce_lower_limits() + (D("1e12"),)
    for g in range(1, 6):
        assert bounds[g - 1] <= us.group(g).income_before_taxes < bounds[g]


def test_the_square_root_scale():
    assert us.scale(1, D("2.5")) == D("0.632456")
    assert us.scale(4, D("2.5")) == D("1.264911")
    assert us.scale(2, D("2.5")) == D("0.894427")


def test_the_states_price_level_is_applied_once():
    """California vs Mississippi at $78,000, one person: the same national
    group (3) and scale; only the parity differs."""
    found = {}
    for state in ("US-CA", "US-MS"):
        by_class, _ = us.references(
            state_code=state,
            currency="USD",
            gross_low=D("78000"),
            gross_high=None,
            household_size=1,
            today=DEC_19,
        )
        found[state] = by_class
    ca, ms = found["US-CA"]["food"], found["US-MS"]["food"]
    assert (ca.quintile, ms.quintile) == (3, 3)
    assert (ca.exact_monthly, ms.exact_monthly) == (D("330.94"), D("303.53"))
    assert float(ca.exact_monthly / ms.exact_monthly) == pytest.approx(
        float(D("104.619") / D("95.954")), rel=1e-4
    )


@pytest.mark.parametrize(
    "kwargs,reason",
    [
        ({"currency": "EUR"}, "currency_mismatch"),
        ({"state_code": None}, "no_us_state"),
        ({"state_code": "US-PR"}, "no_us_state"),
        ({"today": date(2028, 1, 1)}, "prices_not_carried_forward"),
    ],
)
def test_refused_without_the_evidence(kwargs, reason):
    args = dict(
        state_code="US-CA",
        currency="USD",
        gross_low=D("78000"),
        gross_high=None,
        household_size=1,
        today=DEC_19,
    )
    args.update(kwargs)
    by_class, by_country = us.references(**args)
    assert {r.reason for r in by_class.values()} == {reason}
    assert by_country["food"].reason == reason


def test_without_a_gross_income_every_consumer_unit():
    by_class, by_country = us.references(
        state_code="US-MS",
        currency="USD",
        gross_low=None,
        gross_high=None,
        household_size=None,
        today=DEC_19,
    )
    assert {r.reason for r in by_class.values()} == {"no_gross_income"}
    food = by_country["food"]
    # 6,491 × √(1/2.4) × 0.95954 ÷ 12 = 335.03; an unknown size counts one
    assert (food.household_amount, food.exact_monthly) == (D("335"), D("335.03"))
    assert "household_size_unknown" in food.quality_flags


# ---- 2025 dollars over time (owner brief 2026-12-20, §4) --------------------


def _food(**kwargs):
    args = dict(
        state_code="US-CA",
        currency="USD",
        gross_low=D("78000"),
        gross_high=None,
        household_size=1,
        today=DEC_19,
    )
    args.update(kwargs)
    by_class, by_country = us.references(**args)
    return by_class["food"], by_country["food"]


@pytest.mark.parametrize(
    "day,status",
    [
        (date(2026, 12, 31), "current"),
        (date(2027, 1, 1), "provisional"),
        (date(2027, 12, 31), "provisional"),
        (date(2028, 1, 1), "refused"),
    ],
)
def test_the_freshness_policy(day, status):
    assert us.price_status(day) == status


def test_new_year_keeps_the_figures_and_says_they_are_provisional():
    """Nothing switches off at midnight: on Jan 1, 2027 the same 2025-dollar
    amounts are offered, flagged provisional; nothing is inflated."""
    dec_31, _ = _food(today=date(2026, 12, 31))
    jan_1, every = _food(today=date(2027, 1, 1))
    assert dec_31.status == jan_1.status == "available"
    assert dec_31.exact_monthly == jan_1.exact_monthly == D("330.94")
    assert "provisional_survey_year_dollars" not in dec_31.quality_flags
    assert "provisional_survey_year_dollars" in jan_1.quality_flags
    assert "provisional_survey_year_dollars" in every.quality_flags
    assert (jan_1.survey_year, jan_1.price_year) == (2025, 2025)


def test_a_january_plan_previewed_in_december_is_judged_as_january():
    december, _ = _food(today=date(2026, 12, 20))
    january, _ = _food(today=date(2026, 12, 20), as_of=date(2027, 1, 1))
    assert "provisional_survey_year_dollars" not in december.quality_flags
    assert "provisional_survey_year_dollars" in january.quality_flags
    assert january.exact_monthly == december.exact_monthly
    # never the other way round: a later "today" is not undone by an earlier month
    current, _ = _food(today=date(2027, 1, 5), as_of=date(2027, 1, 1))
    assert "provisional_survey_year_dollars" in current.quality_flags


def test_refused_after_the_provisional_year():
    by_class, by_country = us.references(
        state_code="US-CA",
        currency="USD",
        gross_low=D("78000"),
        gross_high=None,
        household_size=1,
        today=date(2028, 1, 1),
    )
    assert {r.reason for r in by_class.values()} == {"prices_not_carried_forward"}
    assert {r.reason for r in by_country.values()} == {"prices_not_carried_forward"}
    assert all(r.household_amount is None for r in by_class.values())


def test_a_refreshed_dataset_is_current_for_its_next_year(monkeypatch):
    """When the 2026 survey is built into the dataset, 2027 figures are
    current again and 2028 provisional — the policy follows the data's own
    survey year, never a fixed date."""
    refreshed = json.loads(us.DATA.read_text())
    refreshed["survey_year"] = 2026
    monkeypatch.setattr(us, "_load", lambda: refreshed)
    assert us.price_status(date(2027, 6, 1)) == "current"
    assert us.price_status(date(2028, 1, 1)) == "provisional"
    food, _ = _food(today=date(2027, 6, 1))
    assert "provisional_survey_year_dollars" not in food.quality_flags
    assert (food.survey_year, food.price_year) == (2026, 2026)


def test_a_dataset_that_is_not_the_reviewed_one_is_refused(monkeypatch, tmp_path):
    tampered = json.loads(us.DATA.read_text())
    tampered["groups"]["3"]["items"]["FOODHOME"] = 9999
    path = tmp_path / "us_spending_2025.json"
    path.write_text(json.dumps(tampered))
    monkeypatch.setattr(us, "DATA", path)
    us._load.cache_clear()
    try:
        with pytest.raises(us.SpendingDataError):
            us.group(3)
        # what the budget gets: no figure and a reason, never an error
        by_class, by_country = us.references(
            state_code="US-CA",
            currency="USD",
            gross_low=D("78000"),
            gross_high=None,
            household_size=1,
            today=date(2026, 12, 20),
        )
        for ref in list(by_class.values()) + list(by_country.values()):
            assert (ref.status, ref.reason) == (
                "insufficient_data",
                "us_data_unavailable",
            )
            assert ref.household_amount is None
    finally:
        monkeypatch.undo()
        us._load.cache_clear()


def test_a_missing_dataset_is_refused_the_same_way(monkeypatch, tmp_path):
    monkeypatch.setattr(us, "DATA", tmp_path / "absent.json")
    us._load.cache_clear()
    try:
        with pytest.raises(us.SpendingDataError):
            us.survey_year()
        by_class, _ = us.references(
            state_code="US-MS",
            currency="USD",
            gross_low=D("45000"),
            gross_high=None,
            household_size=2,
            today=date(2027, 1, 1),
        )
        assert {r.reason for r in by_class.values()} == {"us_data_unavailable"}
        assert "us_data_unavailable" in us.REASONS
    finally:
        monkeypatch.undo()
        us._load.cache_clear()

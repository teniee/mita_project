"""The packaged US spending dataset (2.12, ``app/regional/us_spending.py``):
pinned, cross-checked against the owner's appendix (QA data only), and the
rules that choose a group and scale a household. Pure: no database."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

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
    assert [int(v) for v in us.national_limits()] == national[
        "hh_quintile_upper_limits_2025"
    ]


def test_fuel_is_not_in_the_dataset():
    raw = json.loads(us.DATA.read_text())
    assert "GASFUEL" in raw["not_available"]
    assert all("GASFUEL" not in g["items"] for g in raw["groups"].values())
    by_class, by_country = us.references(
        state_code="US-CA",
        currency="USD",
        gross_low=D("78000"),
        gross_high=None,
        household_size=1,
        today=DEC_19,
    )
    assert "fuel" not in by_class
    assert (by_country["fuel"].status, by_country["fuel"].reason) == (
        "insufficient_data",
        "no_verified_figure",
    )


@pytest.mark.parametrize(
    "income,group",
    [
        ("1", 1),
        ("35046", 1),  # limits are inclusive upper limits
        ("35047", 2),
        ("66788", 2),
        ("66789", 3),
        ("78000", 3),
        ("105373", 3),
        ("105374", 4),
        ("169893", 4),
        ("169894", 5),
    ],
)
def test_the_national_group_of_a_gross_income(income, group):
    assert us.ce_group(D(income)) == group


def test_a_range_has_a_group_only_inside_one_fifth():
    assert us.ce_group(D("70000"), D("90000")) == 3
    assert us.ce_group(D("60000"), D("70000")) is None


def test_every_group_mean_income_lies_in_its_national_fifth():
    bounds = (D(0),) + us.national_limits() + (D("1e12"),)
    for g in range(1, 6):
        assert bounds[g - 1] < us.group(g).income_before_taxes <= bounds[g]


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
        ({"today": date(2027, 1, 1)}, "prices_not_carried_forward"),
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

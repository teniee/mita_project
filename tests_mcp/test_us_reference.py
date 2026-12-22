"""MITA's US reference (owner brief 2026-12-18, §6; evidence B1-B5).

The packaged dataset is built from the Census Bureau's ACS 2025 1-year
summary file and BEA's SARPP by ``scripts/mcp/build_us_reference.py``. The
owner's appendix (``fixtures/us/MITA_US_2025_qa.json``) is QA data only: its
figures cross-check the dataset and its 255 vectors test the classifier —
nothing in the product reads it.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from app.regional import us_reference as us

QA = json.loads(
    (Path(__file__).parent / "fixtures" / "us" / "MITA_US_2025_qa.json").read_text()
)
D = Decimal


def test_exactly_the_50_states_and_dc():
    found = us.states()
    assert len(found) == 51
    assert "US-PR" not in found and "US-DC" in found
    assert {s.fips for s in found.values()} == {a["fips"] for a in QA["areas"]}
    assert {code[3:] for code in found} == {a["state"] for a in QA["areas"]}
    assert us.state("us-ca").name == "California"  # case of the code
    assert us.state("US-XX") is None and us.state("") is None


def test_the_dataset_matches_the_owners_cross_check():
    for a in QA["areas"]:
        mine = us.state("US-" + a["state"])
        assert list(mine.upper_limits) == a["hh_quintile_upper_limits_2025"], a["state"]
        assert mine.median == a["hh_median_2025"], a["state"]
        assert mine.median_moe90 == a["hh_median_moe90"], a["state"]
        all_items, goods, housing = a["rpp_2025"]
        assert (mine.rpp["all"], mine.rpp["goods"], mine.rpp["housing"]) == (
            all_items,
            goods,
            housing,
        ), a["state"]
    assert {s["id"] for s in us.sources()} == {
        "census_acs1_2025_b19080",
        "census_acs1_2025_b19013",
        "bea_sarpp_2025",
    }
    assert us.income_year() == 2025


def test_the_255_classification_vectors():
    vectors = QA["classification_test_vectors"]
    assert len(vectors) == 255
    for v in vectors:
        ref = us.state("US-" + v["state"])
        income = D(v["test_annual_household_gross_usd"])
        assert us.quintile(income, ref) == v["expected_state_quintile"], v
        if v["upper_inclusive_usd"] is not None:
            # the upper limit itself still belongs to this fifth
            assert (
                us.quintile(D(v["upper_inclusive_usd"]), ref)
                == v["expected_state_quintile"]
            ), v


def test_612_boundary_checks():
    checked = 0
    for ref in us.states().values():
        for k, limit in enumerate(ref.upper_limits, start=1):
            assert us.quintile(D(limit) - D("0.01"), ref) == k
            assert us.quintile(D(limit), ref) == k  # inclusive upper bound
            assert us.quintile(D(limit) + D("0.01"), ref) == k + 1
            checked += 3
    assert checked == 612


def test_the_same_income_in_two_states():
    """$78,000 before tax: the second fifth in California, the fourth in
    Mississippi — a state's own distribution, never the national one."""
    income = D("78000")
    assert us.quintile(income, us.state("US-CA")) == 2
    assert us.quintile(income, us.state("US-MS")) == 4


def test_a_range_is_a_range_of_fifths():
    ca = us.state("US-CA")
    assert us.quintile_range(D("70000"), D("90000"), ca) == (2, 3)
    assert us.quintile_range(D("70000"), None, ca) == (2, 2)
    with pytest.raises(ValueError):
        us.quintile_range(D("90000"), D("70000"), ca)
    with pytest.raises(ValueError):
        us.quintile(D("0"), ca)


def test_near_a_cut_off_says_so():
    ca = us.state("US-CA")  # P40 = 80,662 ± 452
    assert us.near_cutoff(D("80500"), ca)
    assert not us.near_cutoff(D("60000"), ca)


def test_a_changed_dataset_is_refused(monkeypatch, tmp_path):
    doc = json.loads(us.DATA.read_text())
    doc["areas"]["US-CA"]["quintile_upper_limits"][0] += 1
    changed = tmp_path / "us.json"
    changed.write_text(json.dumps(doc))
    monkeypatch.setattr(us, "DATA", changed)
    us._load.cache_clear()
    try:
        with pytest.raises(us.ReferenceError):
            us.states()
    finally:
        monkeypatch.undo()
        us._load.cache_clear()
    assert len(us.states()) == 51

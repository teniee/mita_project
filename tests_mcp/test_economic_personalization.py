"""Economic personalization through the real MCP tools (owner brief
2026-12-01; docs/chatgpt-app/economic-personalization.md).

Fictional people; REAL official statistics — the Eurostat responses recorded
in ``tests_mcp/fixtures/regional`` (EU-SILC ``ilc_di01`` 2025, household
budget survey ``hbs_str_t223`` / ``hbs_exp_t133`` / ``hbs_exp_t111`` 2020,
HICP annual indices), stored through the ingestion upsert; no network.
Every figure below is worked out by hand in the comment beside it.
"""

from __future__ import annotations

import dataclasses
import json
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models.regional import RegionalIngestionRun
from app.mcp import serializers
from app.mcp.tools.budget import INCOME_BANDS_NOTE, NATIONAL_FIGURES_NOTE
from app.regional import catalog
from app.regional import reference as reference_engine
from app.regional.income_position import income_position
from app.regional.ingest import upsert
from app.regional.providers import eurostat
from app.services.core.engine import spending_rhythm as rhythm
from app.services.core.engine.spending_schedule import SpendingPattern, purchase_dates
from tests_mcp.conftest import structured

D = Decimal

FIXTURES = Path(__file__).parent / "fixtures" / "regional"
RETRIEVED = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
# Tuesday 1 December 2026, 12:00 in Sofia
NOON = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
SOURCES = (
    (catalog.HBS_EXPENDITURE, "eurostat_hbs_exp_t111.json"),
    (catalog.HBS, "eurostat_hbs_str_t211_detail.json"),
    (catalog.HICP_ANNUAL_INDEX, "eurostat_prc_hicp_aind.json"),
    (catalog.HBS_BUYING, "eurostat_hbs_exp_t123b.json"),
    (catalog.INCOME_DISTRIBUTION, "eurostat_ilc_di01.json"),
    (catalog.HBS_BY_QUINTILE, "eurostat_hbs_str_t223.json"),
    (catalog.HBS_EXPENDITURE_BY_QUINTILE, "eurostat_hbs_exp_t133.json"),
    (catalog.HICP_ANNUAL_INDEX, "eurostat_prc_hicp_aind_cp00_cp111.json"),
)


def observations():
    found = []
    for spec, name in SOURCES:
        rows, rejected = eurostat.parse(
            spec, json.loads((FIXTURES / name).read_text()), name
        )
        assert rejected == 0
        found += rows
    return found


async def store(connection, without=()):
    """The recorded Eurostat responses, as ingested; ``without``: indicators
    left out (staging today holds no income distribution)."""

    def go(c):
        s = Session(bind=c, expire_on_commit=False)
        run_id = uuid.uuid4()
        s.add(
            RegionalIngestionRun(
                id=run_id,
                provider="eurostat",
                dataset="fixtures",
                started_at=RETRIEVED,
                status="succeeded",
            )
        )
        s.flush()
        rows = [r for r in observations() if r.indicator not in without]
        upsert(s, rows, run_id, RETRIEVED)
        s.flush()

    await connection.run_sync(go)


async def call(m, token, tool, arguments=None):
    return structured(await m.call(token, tool, arguments or {}))


async def person(
    mcp,
    seed,
    *,
    income,
    country="BG",
    currency="EUR",
    household=1,
    children=None,
    now=NOON,
    tz="Europe/Sofia",
):
    m = mcp.at(now)
    user = await seed.user(currency=currency, tz="UTC", country="ZZ")
    token = m.token(user)
    profile = {
        "monthly_net_income": income,
        "currency": currency,
        "timezone": tz,
        "household_size": household,
        "country": country,
    }
    if children is not None:
        profile["children_under_14"] = children
    await call(m, token, "update_financial_profile", profile)
    return user, m, token


def lines(draft):
    return {a["category"]: a for a in draft["category_allocations"]}


ROWS = observations()
DEC_1 = date(2026, 12, 1)


def position(income, *, country="BG", currency="EUR", size=1, children=None, **kw):
    return income_position(
        ROWS,
        country=country,
        currency=currency,
        monthly_income=D(str(income)),
        household_size=size,
        children_under_14=children,
        today=kw.pop("today", DEC_1),
        **kw,
    )


# --- 1. classification: the country's own distribution, never US dollars -----


def test_bulgarian_income_fifths_from_eu_silc():
    # EU-SILC 2025 (incomes of 2024), BG, euro: top cut-offs a year 5,173 /
    # 7,511 / 10,306 / 14,914 → a month 431.08 / 625.92 / 858.83 / 1,242.83.
    # Prices: HICP all items 2025 ÷ 2024 = 142.50 ÷ 137.63 = 1.035385.
    p = position(400)
    # incomes of 2024 read in December 2026: provisional (independent
    # review 2026-12-02) — the cut-offs rose by a median 14.8 % between the
    # incomes of 2023 and 2024 (4,516 → 5,173; 6,523 → 7,511: 14.55 % and
    # 15.15 %), prices 2.6 % (137.63 ÷ 134.15)
    assert (p.status, p.tier, p.quintile, p.reasons) == (
        "provisional",
        "low",
        1,
        ("incomes_older",),
    )
    assert (p.distribution_growth, p.price_growth) == (D("14.8"), D("2.6"))
    assert p.cutoffs_monthly == (D("431.08"), D("625.92"), D("858.83"), D("1242.83"))
    assert (p.survey_year, p.income_year, p.price_year) == (2025, 2024, 2025)
    assert p.price_factor == D("1.035385")
    assert p.in_income_year_money == D("386.33")  # 400 ÷ 1.035385
    assert [position(i).tier for i in (400, 800, 1000, 2500)] == [
        "low",  # 386.33
        "middle",  # 772.66
        "upper_middle",  # 965.82
        "high",  # 2,414.56
    ]


def test_a_cut_off_belongs_to_its_own_fifth():
    # 431.0833… (5,173 ÷ 12) × 1.035385 = 446.3373…: €446.33 is still the
    # bottom fifth, €446.34 the second — deterministic, not precise (the
    # position is provisional: incomes two years old)
    assert position("446.33").quintile == 1
    assert position("446.34").quintile == 2


def test_the_same_euros_are_a_different_class_in_another_country():
    # €1,500: 1,448.74 in Bulgaria's 2024 money, above its top cut-off
    # (1,242.83); 1,467.02 in Germany's (÷ 131.9/129.0 = 1.022481), below
    # Germany's first (18,789 ÷ 12 = 1,565.75).
    assert (position(1500).tier, position(1500).quintile) == ("high", 5)
    de = position(1500, country="DE")
    assert (de.tier, de.quintile, de.cutoffs_monthly[0]) == ("low", 1, D("1565.75"))
    # Romania in its own currency: RON 5,000 → 4,682.93 (÷ 1.067707), fourth fifth
    ro = position(5000, country="RO", currency="RON")
    assert (ro.tier, ro.cutoffs_monthly[3]) == ("upper_middle", D("4930.58"))


def test_household_composition_changes_the_class():
    # €2,000 alone: the top fifth. Two adults and two children under 14: 1 +
    # 0.5 + 0.3 + 0.3 = 2.1 adult equivalents → 952.38 → 919.83 in 2024
    # money → the fourth fifth. Four people whose ages MITA does not know:
    # the others counted as 14+ (2.5) → 800 → 772.66 → the middle fifth,
    # provisional.
    assert position(2000).tier == "high"
    family = position(2000, size=4, children=2)
    assert (family.scale, family.scale_basis, family.equivalised_monthly) == (
        D("2.1"),
        "stated",
        D("952.38"),
    )
    assert (family.status, family.tier, family.reasons) == (
        "provisional",
        "upper_middle",
        ("incomes_older",),
    )
    unknown = position(2000, size=4)
    assert (unknown.scale, unknown.scale_basis) == (
        D("2.5"),
        "others_counted_as_aged_14_plus",
    )
    assert (unknown.status, unknown.tier, unknown.reasons) == (
        "provisional",
        "middle",
        ("household_ages_assumed", "incomes_older"),
    )
    nobody = position(2000, size=None)
    assert (nobody.status, nobody.reasons) == (
        "provisional",
        ("household_unknown", "incomes_older"),
    )


@pytest.mark.parametrize(
    "kwargs, reason",
    [
        (dict(country=None), "no_country"),
        (dict(enabled=False), "turned_off"),
        (dict(currency="BGN"), "currency_mismatch"),  # BG's currency is the euro
        (dict(country="RO", currency="EUR"), "currency_mismatch"),
        (dict(country="US", currency="USD"), "not_covered"),
        (dict(country="JP", currency="JPY"), "not_covered"),
    ],
)
def test_no_class_without_evidence(kwargs, reason):
    p = position(300000 if kwargs.get("currency") == "JPY" else 1000, **kwargs)
    assert (p.status, p.tier, p.reasons) == ("not_classified", None, (reason,))


def test_no_distribution_is_no_class():
    p = income_position(
        [r for r in ROWS if r.indicator != catalog.INCOME_CUTOFF],
        country="BG",
        currency="EUR",
        monthly_income=D("1000"),
        household_size=1,
        children_under_14=None,
        today=DEC_1,
    )
    assert (p.status, p.reasons) == ("not_classified", ("no_distribution",))


def test_incomes_of_last_year_are_classified_older_ones_provisional():
    # the same survey (incomes of 2024) read in December 2025: one year,
    # classified; from January 2026: two years, provisional (Germany: the
    # euro throughout — Bulgaria's currency was the lev until 2026)
    last_year = position(1500, country="DE", today=date(2025, 12, 1))
    assert (last_year.status, last_year.reasons) == ("classified", ())
    two_years = position(1500, country="DE", today=date(2026, 1, 1))
    assert (two_years.status, two_years.reasons) == ("provisional", ("incomes_older",))
    # Germany: cut-offs +4.2 % (median of 3.29 / 3.92 / 4.58 / 5.08), prices
    # +2.5 % (129.0 ÷ 125.9)
    de = position(1500, country="DE")
    assert (de.distribution_growth, de.price_growth) == (D("4.2"), D("2.5"))


def test_a_stale_price_index_is_provisional():
    # prc_hicp_aind ends with 2025 (replaced by prc_hicp_ainr): its 2025
    # value (1 January 2025) is older than the dataset's 900 days from
    # 21 June 2027
    p = position(800, today=date(2027, 6, 21))
    assert p.status == "provisional" and "prices_old" in p.reasons
    assert "prices_old" not in position(800, today=date(2027, 6, 20)).reasons


def test_an_old_distribution_is_provisional():
    p = position(800, today=date(2029, 6, 1))
    assert p.status == "provisional" and "distribution_old" in p.reasons


# --- 2. official spending figures by income fifth ----------------------------


def test_bulgarian_groceries_by_income_fifth_by_hand():
    # Household budget survey 2020, BG: every household spent 4,775 EUR per
    # adult equivalent; the fifths spent (PPS) 5,289 / 7,118 / 8,603 / 9,692 /
    # 12,610 of 8,660 → ratios 0.610739 / 0.821940 / 0.993418 / 1.119169 /
    # 1.456120; food took 325 / 284 / 267 / 243 / 202 per mille; food prices
    # 2025 ÷ 2020 = 180.75 ÷ 116.26 = 1.554705. Bottom fifth: 4,775 ×
    # 0.610739 × 0.325 × 1.554705 ÷ 12 = 122.79 a month.
    found = []
    for q in range(1, 6):
        ref = reference_engine.class_references(
            ROWS, country="BG", currency="EUR", quintile=q, scale=D("1"), today=DEC_1
        )["food"]
        found.append((ref.quintile_ratio, ref.share_per_mille, ref.per_adult_exact))
    assert found == [
        (D("0.610739"), D("325"), D("122.79")),
        (D("0.821940"), D("284"), D("144.41")),
        (D("0.993418"), D("267"), D("164.09")),
        (D("1.119169"), D("243"), D("168.24")),
        (D("1.456120"), D("202"), D("181.97")),
    ]
    # Engel: the amount rises with income, its share of the income falls.
    restaurants = [
        reference_engine.class_references(
            ROWS, country="BG", currency="EUR", quintile=q, scale=D("1"), today=DEC_1
        )["restaurants"].per_adult_exact
        for q in (1, 5)
    ]
    assert restaurants == [D("4.85"), D("59.75")]  # 12 ‰ and 62 ‰, × 1.663384


def test_household_amounts_and_missing_figures():
    family = reference_engine.class_references(
        ROWS, country="BG", currency="EUR", quintile=4, scale=D("2.1"), today=DEC_1
    )
    assert family["food"].household_amount == D("353")  # 168.24 × 2.1 = 353.30
    ro = reference_engine.class_references(
        ROWS, country="RO", currency="RON", quintile=4, scale=D("1"), today=DEC_1
    )
    assert ro["food"].per_adult == D("890")
    # Romania publishes no restaurants share by income fifth: no figure
    assert (ro["restaurants"].status, ro["restaurants"].reason) == (
        "insufficient_data",
        "quintile_missing",
    )
    # Sweden's latest household budget survey is 2015: too old
    se = reference_engine.class_references(
        ROWS, country="SE", currency="SEK", quintile=3, scale=D("1"), today=DEC_1
    )
    assert se["food"].reason == "survey_too_old"


def test_every_dataset_fits_the_observation_columns():
    for spec in catalog.DATASETS:
        assert len(spec.unit) <= 120, spec.dataset
        assert all(len(label) <= 120 for _code, label in spec.categories)


# --- 3. the scheduler: amounts follow habits, never invented days ------------

SEP_TO_NOV = [(2026, 9), (2026, 10), (2026, 11)]


def days_on(weekdays, months=SEP_TO_NOV, *, every=1):
    found = []
    for year, month in months:
        day = date(year, month, 1)
        while day.month == month:
            if day.weekday() in weekdays:
                found.append(day)
            day += timedelta(days=1)
    return found[::every]


def test_relabelled_2020_waves_are_aged_as_2015():
    """Cyprus', France's and Malta's "2020" budget-survey figures are their
    2015 data at 2020 prices (Eurostat metadata annex hbs_esms_an_9): aged as
    2015, so the eight-year rule refuses them (independent review
    2026-12-02). Bulgaria's own rows under France's code stand in for them."""
    fr = [dataclasses.replace(r, geo_code="FR") for r in ROWS if r.geo_code == "BG"]
    country = reference_engine.references(
        fr,
        country="FR",
        currency="EUR",
        household_size=1,
        today=DEC_1,
        categories=("food",),
    )["food"]
    assert (country.status, country.reason, country.survey_year) == (
        "insufficient_data",
        "survey_too_old",
        2015,
    )
    by_class = reference_engine.class_references(
        fr,
        country="FR",
        currency="EUR",
        quintile=3,
        scale=D("1"),
        today=DEC_1,
        categories=("food",),
    )["food"]
    assert (by_class.reason, by_class.survey_year) == ("survey_too_old", 2015)
    # the same rows under Bulgaria's own code: a 2020 survey, available
    bg = reference_engine.class_references(
        ROWS,
        country="BG",
        currency="EUR",
        quintile=3,
        scale=D("1"),
        today=DEC_1,
        categories=("food",),
    )["food"]
    assert (bg.status, bg.survey_year) == ("available", 2020)


def test_history_weekdays_are_mostly_only_when_they_hold_most_purchases():
    busy = rhythm.Cadence(
        "history",
        occasions_per_month=9,
        weekdays=(2, 5),
        weekday_counts=(0, 0, 13, 0, 0, 13, 0),
        months_used=3,
        months_with_spending=3,
    )
    assert serializers.cadence_of(busy, "groceries", "routine").detail.endswith(
        "mostly Wednesdays and Saturdays"
    )
    spread = rhythm.Cadence(
        "history",
        occasions_per_month=7,
        weekdays=tuple(range(7)),
        weekday_counts=(3, 3, 3, 3, 3, 3, 3),
        months_used=3,
        months_with_spending=3,
    )
    out = serializers.cadence_of(spread, "groceries", "routine")
    assert out.detail.endswith("spread over the week") and "mostly" not in out.detail


def test_complete_months_are_recorded_from_their_first_day():
    assert rhythm.complete_months_before(DEC_1, date(2026, 9, 2)) == [
        (2026, 10),
        (2026, 11),
    ]
    assert rhythm.complete_months_before(DEC_1, date(2026, 9, 1)) == [
        (2026, 9),
        (2026, 10),
        (2026, 11),
    ]
    # across a year: records from 15 December 2025, read on 10 February 2026
    assert rhythm.first_full_month(date(2025, 12, 15)) == (2026, 1)
    assert rhythm.complete_months_before(date(2026, 2, 10), date(2025, 12, 15)) == [
        (2026, 1)
    ]
    # a habit: at least two purchase days in each of at least two months read
    oct_nov = [(2026, 10), (2026, 11)]
    twice = [
        date(2026, 10, 3),
        date(2026, 10, 10),
        date(2026, 11, 7),
        date(2026, 11, 14),
    ]
    assert rhythm.is_habit(twice, oct_nov)
    assert not rhythm.is_habit(twice[1:], oct_nov)  # one day in October
    assert not rhythm.is_habit(twice, [(2026, 9)] + oct_nov)  # nothing in September
    assert not rhythm.is_habit(twice[:2], [(2026, 10)])  # one month
    # the review's case: two €5 entries, one a month — not a habit
    assert not rhythm.is_habit([date(2026, 10, 3), date(2026, 11, 7)], oct_nov)


def plan_of(item, *, today=DEC_1, year=2026, month=12):
    return rhythm.line_suggestions(item, year, month, today)


def shown(result):
    return [(o.day.isoformat(), str(o.amount)) for o in result.opportunities]


def test_the_same_envelope_with_different_habits():
    # €120 of entertainment. One person went out on every other Saturday of
    # the last three months (6 days: twice a month); another on Fridays and
    # Saturdays, four times a month.
    twice = rhythm.history_cadence(days_on({5}, every=2), SEP_TO_NOV)
    assert (twice.occasions_per_month, twice.weekdays) == (2, (5,))
    one = plan_of(
        rhythm.LineInput("entertainment events", D("120"), D("0"), history=twice)
    )
    assert shown(one) == [("2026-12-12", "60.00"), ("2026-12-26", "60.00")]

    # the first two Fridays and the first two Saturdays of each month
    fri_sat = [
        d
        for month in SEP_TO_NOV
        for weekday in (4, 5)
        for d in days_on({weekday}, [month])[:2]
    ]
    four = rhythm.history_cadence(fri_sat, SEP_TO_NOV)
    assert (four.occasions_per_month, four.weekday_counts[4:6]) == (4, (6, 6))
    other = plan_of(
        rhythm.LineInput("entertainment events", D("120"), D("0"), history=four)
    )
    assert [o.amount for o in other.opportunities] == [D("30.00")] * 4
    assert {o.day.weekday() for o in other.opportunities} == {4, 5}


def test_fuel_is_never_a_daily_purchase():
    # €200 of fuel and nothing said or recorded about it: no date at all —
    # never 31 × €6.45. Held, with a question.
    held = plan_of(rhythm.LineInput("transport gas", D("200"), D("0"), rhythm.ROUTINE))
    assert (held.opportunities, held.held, held.held_reason) == (
        (),
        D("200"),
        "no_cadence",
    )
    # "Every Saturday": December 2026's four Saturdays, €50 each.
    saturdays = tuple(
        purchase_dates(SpendingPattern("planned", "weekly", weekdays=(5,)), 2026, 12)
    )
    weekly = plan_of(
        rhythm.LineInput(
            "transport gas", D("200"), D("0"), rhythm.ROUTINE, purchase_dates=saturdays
        )
    )
    assert shown(weekly) == [
        ("2026-12-05", "50.00"),
        ("2026-12-12", "50.00"),
        ("2026-12-19", "50.00"),
        ("2026-12-26", "50.00"),
    ]
    # €70 spent on the 5th; on Monday the 7th the €130 left is re-paced over
    # the three Saturdays ahead — without the plan's own amounts (a pure
    # split): 43.34 + 43.33 + 43.33 = 130.00.
    after = plan_of(
        rhythm.LineInput(
            "transport gas",
            D("200"),
            D("70"),
            rhythm.ROUTINE,
            purchase_dates=saturdays,
        ),
        today=date(2026, 12, 7),
    )
    assert shown(after) == [
        ("2026-12-12", "43.34"),
        ("2026-12-19", "43.33"),
        ("2026-12-26", "43.33"),
    ]
    # With the plan's own amounts on those dates (what the calendar passes):
    # the line settled itself — the 20.00 over on the 5th came out of the
    # 12th — and 30 / 50 / 50 hold exactly the 130.00 left, so the
    # suggestions ARE those amounts: one figure per purchase.
    sat = dict(zip((5, 12, 19, 26), saturdays))
    settled = plan_of(
        rhythm.LineInput(
            "transport gas",
            D("200"),
            D("70"),
            rhythm.ROUTINE,
            purchase_dates=saturdays,
            purchase_amounts=(
                (sat[5], D("70")),
                (sat[12], D("30")),
                (sat[19], D("50")),
                (sat[26], D("50")),
            ),
        ),
        today=date(2026, 12, 7),
    )
    assert shown(settled) == [
        ("2026-12-12", "30.00"),
        ("2026-12-19", "50.00"),
        ("2026-12-26", "50.00"),
    ]
    # €40 spent on the 5th: each Saturday ahead keeps the 50.00 it was planned
    # at, and the 10.00 the 5th did not use is the line's money with no date
    # (until 2.13.2 it made them 53.34 + 53.33 + 53.33).
    under = plan_of(
        rhythm.LineInput(
            "transport gas",
            D("200"),
            D("40"),
            rhythm.ROUTINE,
            purchase_dates=saturdays,
            purchase_amounts=tuple((day, D("50")) for day in saturdays),
        ),
        today=date(2026, 12, 7),
    )
    assert shown(under) == [
        ("2026-12-12", "50.00"),
        ("2026-12-19", "50.00"),
        ("2026-12-26", "50.00"),
    ]
    assert (under.held, under.held_reason) == (D("10.00"), "not_used")
    assert under.not_used == D("10.00")


def test_clothing_and_reserves_are_held_never_dated():
    clothing = plan_of(
        rhythm.LineInput("clothing", D("60"), D("0"), rhythm.rhythm_of("clothing"))
    )
    assert (clothing.opportunities, clothing.held_reason) == ((), "no_cadence")
    medical = plan_of(
        rhythm.LineInput(
            "out of pocket medical",
            D("40"),
            D("0"),
            rhythm.rhythm_of("out of pocket medical"),
        )
    )
    assert (medical.opportunities, medical.held, medical.held_reason) == (
        (),
        D("40"),
        "reserve",
    )
    # a user's own line takes the rhythm of the MITA line it replaces
    assert rhythm.rhythm_of("my:Car service", ("transport gas",)) == "routine"
    assert rhythm.rhythm_of("my:Car service") == "unknown"


def test_history_is_a_habit_only_when_it_repeats():
    once = rhythm.history_cadence([date(2026, 11, 7), date(2026, 11, 14)], SEP_TO_NOV)
    assert (once.source, once.months_with_spending) == ("none", 1)
    assert rhythm.history_cadence(days_on({5}), [(2026, 11)]).source == "none"


def test_never_more_than_is_safe_to_spend():
    saturdays = tuple(
        purchase_dates(SpendingPattern("planned", "weekly", weekdays=(5,)), 2026, 12)
    )
    fridays = rhythm.history_cadence(days_on({4}), SEP_TO_NOV)
    found = rhythm.month_suggestions(
        [
            rhythm.LineInput(
                "transport gas", D("200"), D("0"), purchase_dates=saturdays
            ),
            rhythm.LineInput("dining out", D("120"), D("0"), history=fridays),
        ],
        2026,
        12,
        DEC_1,
        limit=D("160.00"),
    )
    # 160 shared 200 : 120 → 100.00 and 60.00, each re-split over its days
    by_line = {line.line: line for line in found.lines}
    assert found.capped and found.total == D("160.00")
    assert [o.amount for o in by_line["transport gas"].opportunities] == [
        D("25.00")
    ] * 4
    assert by_line["transport gas"].withheld == D("100.00")
    assert by_line["dining out"].withheld == D("60.00")


@pytest.mark.parametrize(
    "year, month, days",
    [(2027, 2, 28), (2028, 2, 29), (2026, 11, 30), (2026, 12, 31)],
)
def test_every_cent_in_28_29_30_and_31_day_months(year, month, days):
    first = date(year, month, 1)
    last = date(year, month, days)
    saturdays = tuple(
        purchase_dates(SpendingPattern("planned", "weekly", weekdays=(5,)), year, month)
    )
    habit = rhythm.history_cadence(days_on({2, 5}), SEP_TO_NOV)
    for today in (first, date(year, month, 15), last):
        for item in (
            rhythm.LineInput(
                "transport gas", D("200.01"), D("12.34"), purchase_dates=saturdays
            ),
            rhythm.LineInput("groceries", D("333.33"), D("0.01"), history=habit),
        ):
            result = rhythm.line_suggestions(item, year, month, today)
            assert all(
                first <= o.day <= last and o.day >= today for o in result.opportunities
            )
            suggested = sum((o.amount for o in result.opportunities), D("0"))
            assert suggested + result.held == item.planned - item.spent
            assert all(
                o.amount == o.amount.quantize(D("0.01")) for o in result.opportunities
            )
    # a month ahead: every occasion; a month ended: none
    ahead = rhythm.line_suggestions(
        rhythm.LineInput("transport gas", D("100"), D("0"), purchase_dates=saturdays),
        year,
        month,
        first - timedelta(days=1),
    )
    assert len(ahead.opportunities) == len(saturdays)
    ended = rhythm.line_suggestions(
        rhythm.LineInput("transport gas", D("100"), D("0"), purchase_dates=saturdays),
        year,
        month,
        last + timedelta(days=1),
    )
    assert (ended.opportunities, ended.held) == ((), D("0.00"))


# --- 4. personas through the tools (preview → save → calendar) ---------------


async def save(m, token, draft):
    saved = await call(
        m,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    assert saved["status"] in ("saved", "replaced"), saved
    return saved


def amounts(draft):
    return {a["category"]: a["amount"] for a in draft["category_allocations"]}


def bases(draft):
    return {
        a["category"]: a["amount_basis"]["basis"] for a in draft["category_allocations"]
    }


def share(draft, line):
    return (D(amounts(draft)[line]) / D(draft["stated_monthly_income"])).quantize(
        D("0.0001")
    )


async def test_income_class_changes_amounts_where_evidence_exists(
    mcp, seed, connection
):
    """Three single adults in Bulgaria. Groceries, eating out and clothing
    come from the household budget survey for their income fifth; every
    other MITA line is MITA's generic share — the same for every class."""
    await store(connection)
    drafts = {}
    for income in (400, 800, 2500):
        _u, m, token = await person(mcp, seed, income=income)
        drafts[income] = await call(m, token, "preview_monthly_budget")
    low, middle, high = drafts[400], drafts[800], drafts[2500]
    assert [d["income_position"]["tier"] for d in (low, middle, high)] == [
        "low",
        "middle",
        "high",
    ]
    assert amounts(low) == {
        "groceries": "123.00",  # 122.79, bottom fifth, whole units
        # generic 0.15 × 0.3 × 400: the national figure is for households
        # that buy fuel, and nobody said this one does
        "transport gas": "18.00",
        "transport public": "42.00",  # generic: 0.15 × 0.7 × 400
        "entertainment events": "24.00",  # generic: 0.06 × 400
        "insurance medical": "16.80",  # generic: 0.07 × 0.6 × 400
        "hobbies": "12.80",  # generic: 0.08 × 0.4 × 400
        "out of pocket medical": "11.20",  # generic: 0.07 × 0.4 × 400
        "dining out": "5.00",  # 4.85, bottom fifth
        "clothing": "4.00",  # 3.53, bottom fifth
    }
    assert amounts(high)["groceries"] == "182.00"  # 181.97, top fifth
    assert amounts(high)["dining out"] == "60.00"  # 59.75
    assert amounts(high)["clothing"] == "25.00"  # 25.24
    assert amounts(middle)["groceries"] == "164.00"  # 164.09, middle fifth
    # Engel's law, measured: groceries take 30.75 % of the lowest income and
    # 7.28 % of the highest, while their amount rises; eating out rises as a
    # share too. The generic lines keep one share for everyone.
    assert [share(d, "groceries") for d in (low, middle, high)] == [
        D("0.3075"),
        D("0.2050"),
        D("0.0728"),
    ]
    assert share(low, "dining out") < share(high, "dining out")
    assert {share(d, "transport public") for d in (low, middle, high)} == {D("0.1050")}
    for draft in (low, middle, high):
        b = bases(draft)
        assert {k for k, v in b.items() if v == "regional_statistics"} == {
            "groceries",
            "dining out",
            "clothing",
        }
        assert b["transport gas"] == "mita_default"  # no car confirmed
        statistics = next(
            a for a in draft["category_allocations"] if a["category"] == "groceries"
        )["amount_basis"]["reference"]
        assert statistics["households"] == "income_fifth"
        assert statistics["source"].startswith("Source: Eurostat")
    # money left unassigned stays unassigned: never spread over the lines
    assert high["unallocated"] == "1453.00"
    assert D(high["plan_total"]) + D(high["unallocated"]) == D("2500.00")


async def test_a_family_is_budgeted_as_a_household(mcp, seed, connection):
    await store(connection)
    _u, m, token = await person(mcp, seed, income=2000, household=4, children=2)
    family = await call(m, token, "preview_monthly_budget")
    pos = family["income_position"]
    assert (pos["tier"], pos["adult_equivalents"], pos["per_adult_equivalent"]) == (
        "upper_middle",
        "2.1",
        "952.38",
    )
    # 168.24 × 2.1 = 353.30; 16.92 × 2.1 = 35.53; 30.37 × 2.1 = 63.78
    assert {k: amounts(family)[k] for k in ("groceries", "clothing", "dining out")} == {
        "groceries": "353.00",
        "clothing": "36.00",
        "dining out": "64.00",
    }
    _u, m2, token2 = await person(mcp, seed, income=2000)
    alone = await call(m2, token2, "preview_monthly_budget")
    assert amounts(alone)["groceries"] == "182.00"  # the top fifth, one adult
    # ages not stated: provisional, everyone else counted as 14+, and asked
    _u, m3, token3 = await person(mcp, seed, income=2000, household=4)
    unknown = await call(m3, token3, "preview_monthly_budget")
    assert unknown["income_position"]["status"] == "provisional"
    assert amounts(unknown)["groceries"] == "410.00"  # middle fifth 164.09 × 2.5
    assert any(
        "Ask how many are children under 14" in a for a in unknown["assumptions"]
    )


async def test_children_are_stated_with_the_household(mcp, seed, connection):
    _u, m, token = await person(mcp, seed, income=1000, household=None)
    refused = await m.call(token, "update_financial_profile", {"children_under_14": 1})
    assert refused.is_error and "household size" in refused.content[0].text
    await call(m, token, "update_financial_profile", {"household_size": 3})
    too_many = await m.call(token, "update_financial_profile", {"children_under_14": 3})
    assert too_many.is_error and "at least one person aged 14 or over" in (
        too_many.content[0].text
    )
    ok = await call(m, token, "update_financial_profile", {"children_under_14": 2})
    assert ok["updated_fields"] == ["children_under_14"]
    assert ok["profile"]["children_under_14"] == 2
    # a smaller household than its stated children forgets them, never guesses
    smaller = await call(m, token, "update_financial_profile", {"household_size": 2})
    assert smaller["updated_fields"] == ["household_size", "children_under_14"]
    assert smaller["profile"]["children_under_14"] is None


async def test_the_same_income_in_two_countries(mcp, seed, connection):
    """€1,500 in Bulgaria and in Germany, both with a car (they said so: the
    national fuel figure is for households that buy fuel)."""
    await store(connection)
    car = {"spending_patterns": [{"line": "transport gas", "kind": "flexible"}]}
    _u, m, token = await person(mcp, seed, income=1500)
    bg = await call(m, token, "preview_monthly_budget", car)
    _u, m2, token2 = await person(
        mcp, seed, income=1500, country="DE", tz="Europe/Berlin"
    )
    de = await call(m2, token2, "preview_monthly_budget", car)
    assert (bg["income_position"]["tier"], de["income_position"]["tier"]) == (
        "high",
        "low",
    )
    assert (amounts(bg)["groceries"], amounts(de)["groceries"]) == ("182.00", "228.00")
    assert (amounts(bg)["transport gas"], amounts(de)["transport gas"]) == (
        "42.00",
        "117.00",
    )


async def test_without_evidence_no_class_and_no_us_dollar_numbers(
    mcp, seed, connection
):
    await store(connection)
    # Japan: no official distribution MITA may use. ¥300,000 used to be
    # compared with US-dollar numbers and called "high"; now: not classified,
    # MITA's generic shares (groceries 0.13 × 0.6 = 7.8 % of the income).
    _u, m, token = await person(
        mcp, seed, income=300000, country="JP", currency="JPY", tz="Asia/Tokyo"
    )
    jp = await call(m, token, "preview_monthly_budget")
    assert jp["income_position"]["status"] == "not_classified"
    assert jp["income_position"]["tier"] is None
    assert amounts(jp)["groceries"] == "23400.00"
    # The US (2.12, owner brief 2026-12-18, §6): a household is placed only
    # among its STATE's household incomes by the gross annual income the
    # user stated (Census ACS) — never by MITA's own thresholds on the
    # monthly net income, which gave a provisional "low" label for $1,000 a
    # month up to 2.11. Without the state and the gross income: not
    # classified, and the lines keep the generic shares either way
    # (independent review 2026-12-02: no US per-class shares have a source).
    _u, m2, token2 = await person(
        mcp, seed, income=1000, country="US", currency="USD", tz="America/New_York"
    )
    us = await call(m2, token2, "preview_monthly_budget")
    assert (
        us["income_position"]["status"],
        us["income_position"]["basis"],
        us["income_position"]["tier"],
    ) == ("not_classified", "none", None)
    assert [r["code"] for r in us["income_position"]["reasons"]] == [
        "no_us_state",
        "no_gross_income",
    ]
    assert amounts(us)["groceries"] == "78.00"  # 0.13 × 0.6 × 1,000
    assert any("Not classified" in a for a in us["assumptions"])
    # Statistics turned off: not classified, generic shares — the US label too
    _u, m3, token3 = await person(mcp, seed, income=1000)
    await call(m3, token3, "update_financial_profile", {"regional_comparisons": False})
    off = await call(m3, token3, "preview_monthly_budget")
    assert off["income_position"]["reasons"][0]["code"] == "turned_off"
    assert amounts(off)["groceries"] == "78.00"  # 0.13 × 0.6 × 1,000
    await call(m2, token2, "update_financial_profile", {"regional_comparisons": False})
    us_off = await call(m2, token2, "preview_monthly_budget")
    assert (us_off["income_position"]["status"], us_off["income_position"]["tier"]) == (
        "not_classified",
        None,
    )


async def test_without_a_class_lines_set_by_national_figures_say_so(
    mcp, seed, connection
):
    """Independent review 2026-12-02 (blocker): with national spending figures
    but no income distribution — what staging holds today — the preview told
    the model MITA used "its own shares, not regional statistics" for lines
    the statistics had set."""
    await store(connection, without={catalog.INCOME_CUTOFF})
    _u, m, token = await person(mcp, seed, income=800)
    draft = await call(m, token, "preview_monthly_budget")
    position = draft["income_position"]
    assert (position["status"], position["reasons"][0]["code"]) == (
        "not_classified",
        "no_distribution",
    )
    got = bases(draft)
    assert (got["groceries"], got["clothing"]) == (
        "regional_statistics",
        "regional_statistics",
    )
    assert got["dining out"] == "mita_default"  # no national figure for it
    said = draft["assumptions"]
    assert not any("not regional statistics" in a for a in said)
    assert any(
        "Official national figures for Bulgaria set Clothing, Groceries" in a
        for a in said
    )
    assert NATIONAL_FIGURES_NOTE in said and INCOME_BANDS_NOTE not in said
    # nothing from statistics at all (turned off): the old wording, truthfully
    await call(m, token, "update_financial_profile", {"regional_comparisons": False})
    off = await call(m, token, "preview_monthly_budget")
    assert set(bases(off).values()) == {"mita_default"}
    assert INCOME_BANDS_NOTE in off["assumptions"]
    assert NATIONAL_FIGURES_NOTE not in off["assumptions"]


async def test_an_average_over_non_buyers_says_so(mcp, seed, connection):
    """Dining out and clothing by income fifth are averages over every
    household of the fifth, including those that spent nothing (70 % of
    Bulgarian households had any catering spending in 2020): the line's
    detail says so and asks; food at home needs no such caveat."""
    await store(connection)
    _u, m, token = await person(mcp, seed, income=800)
    draft = await call(m, token, "preview_monthly_budget")
    got = lines(draft)
    caveat = "includes households that spent nothing on it"
    assert caveat in got["dining out"]["amount_basis"]["detail"]
    assert caveat in got["clothing"]["amount_basis"]["detail"]
    assert caveat not in got["groceries"]["amount_basis"]["detail"]


async def test_the_users_own_amount_always_wins(mcp, seed, connection):
    await store(connection)
    _u, m, token = await person(mcp, seed, income=800)
    draft = await call(
        m,
        token,
        "preview_monthly_budget",
        {
            "budget_lines": [
                {"label": "Groceries", "amount": "250.00", "replaces": ["groceries"]}
            ]
        },
    )
    assert "groceries" not in amounts(draft)
    mine = next(a for a in draft["category_allocations"] if a["source"] == "set_by_you")
    assert (mine["amount"], mine["amount_basis"]["basis"]) == ("250.00", "user_amount")


async def test_a_stated_purchase_sets_the_line(mcp, seed, connection):
    await store(connection)
    _u, m, token = await person(mcp, seed, income=800)
    draft = await call(
        m,
        token,
        "preview_monthly_budget",
        {
            "spending_patterns": [
                {
                    "line": "transport gas",
                    "kind": "planned",
                    "frequency": "weekly",
                    "weekdays": ["saturday"],
                    "typical_amount": "50.00",
                }
            ]
        },
    )
    fuel = next(
        a for a in draft["category_allocations"] if a["category"] == "transport gas"
    )
    # four Saturdays in December 2026 × the usual €50 — before the 42.00 statistic
    assert (fuel["amount"], fuel["amount_basis"]["basis"]) == (
        "200.00",
        "planned_pattern",
    )
    assert [p["date"] for p in fuel["purchases"]] == [
        "2026-12-05",
        "2026-12-12",
        "2026-12-19",
        "2026-12-26",
    ]
    assert fuel["cadence"]["source"] == "stated"


async def records_begin(seed, user, day=date(2026, 9, 1)):
    """The user's records begin on ``day``: one €1.00 expense with no MITA
    line (pets), so the month of ``day`` counts as fully recorded
    (``spending_rhythm.first_full_month``). Without it, the histories below
    begin on 2 September (a Wednesday), and September is not counted."""
    await seed.txn(
        user,
        "1.00",
        "pets",
        datetime(day.year, day.month, day.day, 8, tzinfo=timezone.utc),
    )


async def grocery_history(seed, user, *, months=SEP_TO_NOV, amount="25.00"):
    """Groceries on every Wednesday and Saturday of the given months."""
    count = 0
    for day in days_on({2, 5}, months):
        await seed.txn(
            user,
            amount,
            "groceries",
            datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc),
        )
        count += 1
    return count


async def test_history_sets_the_line_when_it_repeats(mcp, seed, connection):
    await store(connection)
    user, m, token = await person(mcp, seed, income=800)
    await records_begin(seed, user)
    count = await grocery_history(seed, user)
    assert count == 26  # 9 + 9 + 8 Wednesdays and Saturdays
    draft = await call(m, token, "preview_monthly_budget")
    groceries = next(
        a for a in draft["category_allocations"] if a["category"] == "groceries"
    )
    # 26 × 25.00 = 650.00 over three complete months = 216.67 — before the
    # 164.00 statistic; its cadence is the user's own: 9 a month (26 ÷ 3),
    # Wednesdays and Saturdays.
    assert (groceries["amount"], groceries["amount_basis"]["basis"]) == (
        "216.67",
        "history",
    )
    assert groceries["amount_basis"]["months"] == 3
    assert (
        groceries["cadence"]["source"],
        groceries["cadence"]["occasions_per_month"],
        groceries["cadence"]["weekdays"],
    ) == ("history", 9, ["Wednesday", "Saturday"])
    # one month is not a habit: the statistic stays
    other, m2, token2 = await person(mcp, seed, income=800)
    await grocery_history(seed, other, months=[(2026, 11)])
    single = await call(m2, token2, "preview_monthly_budget")
    assert bases(single)["groceries"] == "regional_statistics"


async def test_history_counts_only_fully_recorded_months(mcp, seed, connection):
    """Independent review 2026-12-02: a month begun part-way read low, and
    spending in two of three months made a habit of a stray month."""
    await store(connection)
    # The same groceries, records beginning on 2 September: September is not
    # a complete record — October and November: 17 × 25.00 = 425.00 ÷ 2 =
    # 212.50; 17 ÷ 2 = 8.5 → 9 occasions a month (half up)
    user, m, token = await person(mcp, seed, income=800)
    await grocery_history(seed, user)
    draft = await call(m, token, "preview_monthly_budget")
    groceries = lines(draft)["groceries"]
    assert (groceries["amount"], groceries["amount_basis"]["months"]) == ("212.50", 2)
    assert groceries["cadence"]["occasions_per_month"] == 9
    assert draft["history"]["months_used"] == 2  # one window: recorded_average too
    # Records from 1 September, groceries in September and November only:
    # three months read, two with groceries — not a habit, the statistic stays
    other, m2, token2 = await person(mcp, seed, income=800)
    await records_begin(seed, other)
    await grocery_history(seed, other, months=[(2026, 9), (2026, 11)])
    gaps = await call(m2, token2, "preview_monthly_budget")
    assert gaps["history"]["months_used"] == 3
    assert bases(gaps)["groceries"] == "regional_statistics"
    assert lines(gaps)["groceries"]["cadence"]["source"] == "none"
    # Two €5.00 grocery entries, one in October and one in November: a
    # partial record as likely as a habit — the 164.00 statistic stays, and
    # MITA asks when the user shops
    few, m3, token3 = await person(mcp, seed, income=800)
    await records_begin(seed, few, date(2026, 10, 1))  # October and November read
    for day in (date(2026, 10, 7), date(2026, 11, 4)):
        await seed.txn(
            few,
            "5.00",
            "groceries",
            datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc),
        )
    sparse = await call(m3, token3, "preview_monthly_budget")
    assert sparse["history"]["months_used"] == 2
    assert (lines(sparse)["groceries"]["amount"], bases(sparse)["groceries"]) == (
        "164.00",
        "regional_statistics",
    )
    assert lines(sparse)["groceries"]["cadence"]["source"] == "none"


async def test_the_weakest_evidence_gives_way_first(mcp, seed, connection):
    """High fixed obligations: €1,200 (fourth fifth), rent €600 on the 15th,
    €200 a month saved — €400 left for MITA's lines. Statistics ask for
    168 + 17 + 30 = 215 and keep it; MITA's generic shares ask for 0.15 × 0.7,
    0.15 × 0.3, 0.06, 0.08 × 0.4, 0.07 × 0.6 and 0.07 × 0.4 of 1,200 = 126 +
    54 + 72 + 38.40 + 50.40 + 33.60 = 374.40 and share the 185.00 left, to
    the cent (largest remainder): every one of them says it was scaled."""
    await store(connection)
    user, m, token = await person(mcp, seed, income=1200)
    await call(
        m, token, "update_financial_profile", {"monthly_savings_target": "200.00"}
    )
    await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": "Rent",
            "category": "rent",
            "amount": "600.00",
            "recurrence": "monthly",
            "day_of_month": 15,
            "idempotency_key": "rent-key-0001",
        },
    )
    draft = await call(m, token, "preview_monthly_budget")
    got = amounts(draft)
    assert {k: got[k] for k in ("groceries", "clothing", "dining out")} == {
        "groceries": "168.00",
        "clothing": "17.00",
        "dining out": "30.00",
    }
    generic = {
        "transport public": ("126.00", "62.26"),
        "transport gas": ("54.00", "26.68"),
        "entertainment events": ("72.00", "35.58"),
        "hobbies": ("38.40", "18.98"),
        "insurance medical": ("50.40", "24.90"),
        "out of pocket medical": ("33.60", "16.60"),
    }
    by_line_ = {a["category"]: a for a in draft["category_allocations"]}
    for line, (asked, kept) in generic.items():
        basis = by_line_[line]["amount_basis"]
        assert (by_line_[line]["amount"], basis["requested"]) == (kept, asked)
        assert basis["basis"] == "mita_default" and basis["scaled_to_fit"] is True
    assert sum(D(kept) for _a, kept in generic.values()) == D("185.00")
    assert not any(
        by_line_[k]["amount_basis"]["scaled_to_fit"]
        for k in ("groceries", "clothing", "dining out")
    )
    assert draft["savings_allocation"] == "200.00"
    assert draft["fixed_obligations_total"] == "600.00"
    assert draft["unallocated"] == "0.00"  # every cent of the 400.00 placed
    assert draft["unfunded_lines"] == []


async def test_a_line_left_with_nothing_is_said_not_dropped(mcp, seed, connection):
    """The independent review's household: Bulgaria, 2 adults and 2 children,
    €1,800, rent €1,350, €100 saved — €350 left. The survey's figures for its
    fifth take it all (groceries, eating out, clothing); MITA's generic lines
    get nothing and are listed as unfunded, with a warning, never dropped
    silently."""
    await store(connection)
    _u, m, token = await person(mcp, seed, income=1800, household=4, children=2)
    await call(
        m, token, "update_financial_profile", {"monthly_savings_target": "100.00"}
    )
    await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": "Rent",
            "category": "rent",
            "amount": "1350.00",
            "recurrence": "monthly",
            "day_of_month": 15,
            "idempotency_key": "rent-key-0003",
        },
    )
    draft = await call(m, token, "preview_monthly_budget")
    funded = sum(D(a["amount"]) for a in draft["category_allocations"])
    assert funded == D("350.00") and draft["unallocated"] == "0.00"
    unfunded = {u["category"]: u for u in draft["unfunded_lines"]}
    assert {"transport public", "entertainment events", "hobbies"} <= set(unfunded)
    assert all(u["basis"] == "mita_default" for u in unfunded.values())
    assert unfunded["transport public"]["requested"] == "189.00"  # 0.15 × 0.7 × 1,800
    assert any("got nothing" in w for w in draft["warnings"])
    # and in a personalized plan the lines the user never mentioned are still
    # listed, freeing 0.00 (they would get nothing this month)
    await call(
        m,
        token,
        "update_financial_profile",
        {"setup_answers": [{"topic": "everyday_spending", "answer": "described"}]},
    )
    groceries_only = {"spending_patterns": [{"line": "groceries", "kind": "flexible"}]}
    personal = await call(m, token, "preview_monthly_budget", groceries_only)
    listed = {n["category"]: n["would_suggest"] for n in personal["not_included"]}
    assert {"transport public", "entertainment events", "hobbies"} <= set(listed)


# --- 5. the calendar shows the same engine's suggestions ---------------------


def by_line(month):
    return {line["category"]: line for line in month["suggestions"]["lines"]}


def suggestion_days(month, line):
    return [
        (day["date"], item["amount"], item["source"])
        for day in month["suggestions"]["days"]
        for item in day["items"]
        if item["category"] == line
    ]


async def dining_fridays(seed, user):
    """Dining out on every Friday of September to November: 13 days, €15."""
    for day in days_on({4}):
        await seed.txn(
            user,
            "15.00",
            "dining",
            datetime(day.year, day.month, day.day, 18, tzinfo=timezone.utc),
        )


async def test_identical_incomes_different_habits_different_days(mcp, seed, connection):
    """Two people on €800 in Bulgaria. One has eaten out every Friday for
    three months; the other says 'every Tuesday'. MITA suggests different
    days — and, from the first one's records, a different amount."""
    await store(connection)
    friday, m, token = await person(mcp, seed, income=800)
    await records_begin(seed, friday)
    await dining_fridays(seed, friday)
    await save(m, token, await call(m, token, "preview_monthly_budget"))
    month = await call(m, token, "get_calendar_month")
    # 13 × 15.00 = 195.00 ÷ 3 = 65.00 a month; 13 ÷ 3 → 4 occasions: the
    # four Fridays of December 2026
    assert suggestion_days(month, "dining out") == [
        ("2026-12-04", "16.25", "history"),
        ("2026-12-11", "16.25", "history"),
        ("2026-12-18", "16.25", "history"),
        ("2026-12-25", "16.25", "history"),
    ]

    _u, m2, token2 = await person(mcp, seed, income=800)
    tuesday = {
        "line": "dining out",
        "kind": "planned",
        "frequency": "weekly",
        "weekdays": ["tuesday"],
    }
    draft = await call(
        m2, token2, "preview_monthly_budget", {"spending_patterns": [tuesday]}
    )
    await save(m2, token2, draft)
    month2 = await call(m2, token2, "get_calendar_month")
    # the middle fifth's 20.00 over December's five Tuesdays — today (the
    # 1st, a Tuesday, nothing spent yet) included
    assert suggestion_days(month2, "dining out") == [
        (f"2026-12-{d:02d}", "4.00", "stated") for d in (1, 8, 15, 22, 29)
    ]
    assert by_line(month2)["dining out"]["cadence"]["source"] == "stated"


async def test_a_new_user_gets_questions_not_invented_days(mcp, seed, connection):
    await store(connection)
    _u, m, token = await person(mcp, seed, income=800)
    await save(m, token, await call(m, token, "preview_monthly_budget"))
    month = await call(m, token, "get_calendar_month")
    found = month["suggestions"]
    assert found["days"] == [] and found["total"] == "0.00"
    lines = by_line(month)
    fuel = lines["transport gas"]
    # €36.00 of fuel (0.15 × 0.3 × 800) is never 31 × €1.16: held, and MITA asks
    assert (fuel["held"], fuel["held_reason"], fuel["occasions_left"]) == (
        "36.00",
        "no_cadence",
        0,
    )
    assert fuel["cadence"]["question"].startswith(
        "How often do you usually spend on fuel"
    )
    assert lines["out of pocket medical"]["held_reason"] == "reserve"
    assert lines["out of pocket medical"]["cadence"]["question"] is None
    # every line's money is accounted for: held = what is left of it
    assert all(line["held"] == line["remaining"] for line in found["lines"])


async def test_an_expense_re_paces_what_is_left(mcp, seed, connection):
    await store(connection)
    user, m, token = await person(mcp, seed, income=800)
    groceries_weekly = {
        "line": "groceries",
        "kind": "planned",
        "frequency": "weekly",
        "weekdays": ["saturday"],
        "typical_amount": "50.00",
    }
    draft = await call(
        m, token, "preview_monthly_budget", {"spending_patterns": [groceries_weekly]}
    )
    await save(m, token, draft)
    before = await call(m, token, "get_calendar_month")
    assert suggestion_days(before, "groceries") == [
        (f"2026-12-{d:02d}", "50.00", "stated") for d in (5, 12, 19, 26)
    ]
    # €70 of groceries on Saturday the 5th, seen on Monday the 7th
    monday = mcp.at(datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc))
    recorded = await call(
        monday,
        token,
        "add_transaction",
        {
            "amount": "70.00",
            "category": "groceries",
            "date": "2026-12-05",
            "idempotency_key": "groceries-2026-12-05",
        },
    )
    assert (recorded["status"], recorded["transactions"][0]["amount"]) == (
        "recorded",
        "70.00",
    )
    after = await call(monday, token, "get_calendar_month")
    # 200.00 - 70.00 = 130.00 over the three Saturdays ahead, as the plan now
    # holds it: the line settles itself (R2) — the 20.00 over on the 5th comes
    # out of the next Saturday — and the suggestions follow the stored plan,
    # so a date never shows two figures for one purchase (the rendered
    # calendar caught 30.00 in the cell beside an even 43.34 suggestion)
    assert suggestion_days(after, "groceries") == [
        ("2026-12-12", "30.00", "stated"),
        ("2026-12-19", "50.00", "stated"),
        ("2026-12-26", "50.00", "stated"),
    ]
    scheduled = {
        d["date"]: d["planned_scheduled_everyday"]
        for d in after["days"]
        if d["date"] in ("2026-12-12", "2026-12-19", "2026-12-26")
    }
    assert scheduled == {
        "2026-12-12": "30.00",
        "2026-12-19": "50.00",
        "2026-12-26": "50.00",
    }
    line = by_line(after)["groceries"]
    assert (line["remaining"], line["suggested"], line["held"]) == (
        "130.00",
        "130.00",
        "0.00",
    )
    # the expense itself is unchanged: suggestions never touch the past
    assert [
        (t["date"], t["amount"])
        for t in (await call(monday, token, "list_transactions"))["transactions"]
    ] == [("2026-12-05", "70.00")]


async def test_suggestions_follow_the_line_as_the_calendar_shows_it(
    mcp, seed, connection
):
    """Fuel is recorded as 'gas' while MITA's plan line is 'transport gas'
    (F-2, open): the rebalancer covers the 'gas' spending from other lines,
    so the Fuel line holds more than its own €200. The suggestions use the
    line's figures exactly as the calendar shows them — consistent with the
    month, never a second calculation."""
    await store(connection)
    _u, m, token = await person(mcp, seed, income=800)
    fuel_weekly = {
        "line": "transport gas",
        "kind": "planned",
        "frequency": "weekly",
        "weekdays": ["saturday"],
        "typical_amount": "50.00",
    }
    draft = await call(
        m, token, "preview_monthly_budget", {"spending_patterns": [fuel_weekly]}
    )
    await save(m, token, draft)
    monday = mcp.at(datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc))
    await call(
        monday,
        token,
        "add_transaction",
        {
            "amount": "70.00",
            "category": "gas",
            "date": "2026-12-05",
            "idempotency_key": "fuel-2026-12-05",
        },
    )
    month = await call(monday, token, "get_calendar_month")
    fuel = next(c for c in month["categories"] if c["category"] == "transport gas")
    line = by_line(month)["transport gas"]
    assert line["remaining"] == fuel["remaining"]
    assert D(line["suggested"]) + D(line["held"]) + D(line["withheld"]) == D(
        fuel["remaining"]
    )
    assert [d for d, _a, _s in suggestion_days(month, "transport gas")] == [
        "2026-12-12",
        "2026-12-19",
        "2026-12-26",
    ]


async def counts(connection, user):
    result = await connection.execute(
        text(
            "SELECT (SELECT count(*) FROM transactions WHERE user_id = :u), "
            "(SELECT count(*) FROM daily_plan WHERE user_id = :u), "
            "(SELECT coalesce(sum(planned_amount), 0) FROM daily_plan WHERE user_id = :u), "
            "(SELECT count(*) FROM spending_patterns WHERE user_id = :u)"
        ),
        {"u": user.id},
    )
    return tuple(result.one())


async def test_suggestions_are_never_stored_or_recorded(mcp, seed, connection):
    await store(connection)
    user, m, token = await person(mcp, seed, income=800)
    await grocery_history(seed, user)
    await save(m, token, await call(m, token, "preview_monthly_budget"))
    before = await counts(connection, user)
    first = await call(m, token, "get_calendar_month")
    await call(m, token, "show_financial_calendar")
    second = await call(m, token, "get_calendar_month")
    assert await counts(connection, user) == before
    assert first["suggestions"] == second["suggestions"]
    assert suggestion_days(first, "groceries")  # there are suggestions to read
    # never in a date's amount: what is scheduled on a date is unchanged
    for day in first["days"]:
        assert day["planned_scheduled_everyday"] == "0.00"


async def test_suggestions_match_the_approved_budget(mcp, seed, connection):
    await store(connection)
    user, m, token = await person(mcp, seed, income=800)
    await records_begin(seed, user)
    await grocery_history(seed, user)
    await dining_fridays(seed, user)
    draft = await call(m, token, "preview_monthly_budget")
    await save(m, token, draft)
    month = await call(m, token, "get_calendar_month")
    planned = {line["category"]: line for line in month["categories"]}
    for line in month["suggestions"]["lines"]:
        # the line's money is the approved plan's, and every cent of what is
        # left is either suggested on a date, held, or withheld
        assert line["category"] in amounts(draft)
        assert planned[line["category"]]["planned"] == amounts(draft)[line["category"]]
        assert D(line["suggested"]) + D(line["held"]) + D(line["withheld"]) == D(
            line["remaining"]
        )
    # groceries: 216.67 over December's 5 Wednesdays and 4 Saturdays from the 2nd
    groceries = suggestion_days(month, "groceries")
    assert len(groceries) == 9
    assert sum(D(a) for _d, a, _s in groceries) == D("216.67")
    assert {date.fromisoformat(d).weekday() for d, _a, _s in groceries} == {2, 5}


async def test_bills_and_savings_come_first(mcp, seed, connection):
    """€1,200, rent €600 on the 15th, €200 saved. Suggestions never add up
    to more than what is safe to spend; spending with no plan line (€150)
    lowers that, so the suggestions shrink to the cent."""
    await store(connection)
    user, m, token = await person(mcp, seed, income=1200)
    await call(
        m, token, "update_financial_profile", {"monthly_savings_target": "200.00"}
    )
    await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": "Rent",
            "category": "rent",
            "amount": "600.00",
            "recurrence": "monthly",
            "day_of_month": 15,
            "idempotency_key": "rent-key-0002",
        },
    )
    await grocery_history(seed, user)
    await dining_fridays(seed, user)
    await save(m, token, await call(m, token, "preview_monthly_budget"))
    month = await call(m, token, "get_calendar_month")
    found = month["suggestions"]
    assert D(found["total"]) <= D(found["safe_to_spend"])
    rent = [b for b in month["bills"] if b["name"] == "Rent"]
    assert [(b["date"], b["amount"]) for b in rent] == [("2026-12-15", "600.00")]
    # €150 at the vet: no plan line, so it comes out of what is safe to spend
    await seed.txn(
        user, "150.00", "pets", datetime(2026, 12, 1, 9, tzinfo=timezone.utc)
    )
    tighter = await call(m, token, "get_calendar_month")
    after = tighter["suggestions"]
    assert D(after["safe_to_spend"]) == D(found["safe_to_spend"]) - D("150.00")
    # never more than is safe to spend: suggested AND held money together
    assert D(after["total"]) + D(after["held"]) <= D(after["safe_to_spend"])
    if D(found["total"]) + D(found["held"]) > D(after["safe_to_spend"]):
        assert after["capped"]
        assert D(after["total"]) + D(after["held"]) == D(after["safe_to_spend"])
    assert month["summary"]["set_aside_planned"] == "200.00"


async def test_the_component_gets_the_same_suggestions_as_the_model(
    mcp, seed, connection
):
    """Payload version 3 (component v6): the calendar component is handed the
    suggestions get_calendar_month gives the model — the same figures, never
    a second calculation — and still no flexible budget's daily share."""
    await store(connection)
    user, m, token = await person(mcp, seed, income=800)
    await records_begin(seed, user)
    await grocery_history(seed, user)
    await save(m, token, await call(m, token, "preview_monthly_budget"))
    result = await m.call(token, "show_financial_calendar", {})
    payload = result.meta["mita/calendar"]
    assert payload["version"] == 3
    month = await call(m, token, "get_calendar_month")
    assert payload["month"]["suggestions"] == month["suggestions"]
    assert suggestion_days(month, "groceries")  # there is something to draw


async def test_next_month_across_the_boundary(mcp, seed, connection):
    """On 30 November, the user saves December: every December occasion is
    ahead, and the money is exact. The history read is the preview's own
    window — the complete months among the three before December —
    September and October (November has not ended)."""
    await store(connection)
    nov_30 = datetime(2026, 11, 30, 10, 0, tzinfo=timezone.utc)
    user, m, token = await person(mcp, seed, income=800, now=nov_30)
    await grocery_history(seed, user, months=[(2026, 8), (2026, 9), (2026, 10)])
    draft = await call(m, token, "preview_monthly_budget", {"month": "2026-12"})
    groceries = next(
        a for a in draft["category_allocations"] if a["category"] == "groceries"
    )
    # September and October: 9 + 9 = 18 days × 25.00 = 450.00 ÷ 2 = 225.00 —
    # the same figure the preview shows as recorded_average (one window)
    assert draft["history"]["months_used"] == 2
    assert (groceries["amount"], groceries["amount_basis"]["basis"]) == (
        "225.00",
        "history",
    )
    assert groceries["recorded_average"] == groceries["amount"]
    assert groceries["amount_basis"]["months"] == 2
    await save(m, token, draft)
    month = await call(m, token, "get_calendar_month", {"year": 2026, "month": 12})
    days = suggestion_days(month, "groceries")
    assert len(days) == 9 and days[0][0] == "2026-12-02"
    assert sum(D(a) for _d, a, _s in days) == D("225.00")


def test_the_weakest_evidence_gives_way_to_the_cent():
    from app.services.core.engine.budget_logic import scale_by_rank

    lines_ = {
        "groceries": D("150.00"),  # rank 2: the user's history
        "clothing": D("17.00"),  # rank 3: statistics
        "hobbies": D("33.33"),  # no rank: MITA's generic shares
        "entertainment events": D("33.33"),
        "transport public": D("33.34"),
    }
    ranks = {"groceries": 2, "clothing": 3}
    fitted = scale_by_rank(lines_, ranks, D("267.00"))
    # history and statistics keep 167.00; the generic lines share 100.00
    # exactly: 99.99 + 0.01 to the largest remainder
    assert fitted["groceries"] == D("150.00") and fitted["clothing"] == D("17.00")
    generic = [
        fitted[k] for k in ("hobbies", "entertainment events", "transport public")
    ]
    assert sum(generic) == D("100.00")
    assert sorted(generic) == [D("33.33"), D("33.33"), D("33.34")]
    # too little even for history: statistics and generic get nothing
    tight = scale_by_rank(lines_, ranks, D("120.00"))
    assert tight["groceries"] == D("120.00")
    assert all(tight[k] == 0 for k in lines_ if k != "groceries")
    assert sum(tight.values()) == D("120.00")


# --- 6. the independent review's findings (2026-12-02), kept fixed -----------


def test_the_engine_never_reads_evidence_from_a_clients_answers():
    """The app's onboarding passes a client's payload as ``answers``; the
    2.11 evidence is a keyword of its own and is validated."""
    from app.services.core.engine.budget_logic import generate_budget_from_answers

    base = {
        "region": "ZZ",
        "income": {"monthly_income": 1000},
        "fixed_expenses": {},
        "goals": {},
    }
    injected = dict(
        base,
        income_tier="bogus",
        line_amounts={"groceries": "2000", "dining out": "-1500"},
        line_ranks={"groceries": "x"},
    )
    plain = generate_budget_from_answers(base)
    assert generate_budget_from_answers(injected) == plain
    checked = generate_budget_from_answers(
        base,
        evidence={
            "income_tier": "bogus",
            "line_amounts": {
                "groceries": "abc",
                "clothing": "NaN",
                "hobbies": "-5",
                "dining out": "30",
            },
            "line_ranks": {"dining out": "x"},
        },
    )
    assert checked["income_tier"] == "not_classified"
    assert checked["discretionary_breakdown"]["dining out"] == 30.0
    assert checked["discretionary_breakdown"]["groceries"] == 78.0  # its share


def test_the_plan_never_exceeds_the_income_by_a_cent():
    """The review's case (7,706.27 − 3,826.73 = 3,879.54 left; evidence
    396.53 + 277.20) and 3,000 seeded random months on both scale-down
    paths: MITA's lines + savings + bills + unallocated = the income, to the
    cent."""
    import random

    from app.services.monthly_plan_service import allocations_from_profile

    def check(income, fixed, savings, amounts=None, ranks=None, tier=False):
        kwargs = dict(
            monthly_income=income,
            savings_goal=savings,
            region="ZZ",
            fixed_expenses={"rent": fixed},
        )
        if tier:
            kwargs.update(income_tier=None, line_amounts=amounts, line_ranks=ranks)
        a = allocations_from_profile(**kwargs)
        lines = sum(a.discretionary.values(), D("0"))
        assert lines + a.savings + fixed + a.unallocated == income, (
            income,
            fixed,
            savings,
            amounts,
        )

    check(
        D("7706.27"),
        D("3826.73"),
        D("0"),
        {"hobbies": D("396.53"), "insurance medical": D("277.20")},
        {"hobbies": 1, "insurance medical": 1},
        tier=True,
    )
    rng = random.Random(20261202)
    for _ in range(3000):
        income = D(rng.randint(10000, 900000)) / 100
        fixed = (income * D(rng.randint(0, 95)) / 100).quantize(D("0.01"))
        savings = ((income - fixed) * D(rng.randint(0, 30)) / 100).quantize(D("0.01"))
        if rng.random() < 0.5:
            check(income, fixed, savings)
        else:
            amounts = {
                line: D(rng.randint(1, 60000)) / 100
                for line in rng.sample(
                    ["groceries", "dining out", "clothing", "hobbies"], 2
                )
            }
            ranks = {line: rng.randint(1, 3) for line in amounts}
            check(income, fixed, savings, amounts, ranks, tier=True)


def test_held_money_counts_against_what_is_safe_to_spend():
    saturdays = tuple(
        purchase_dates(SpendingPattern("planned", "weekly", weekdays=(5,)), 2026, 12)
    )
    found = rhythm.month_suggestions(
        [
            rhythm.LineInput("out of pocket medical", D("100"), D("0"), rhythm.RESERVE),
            rhythm.LineInput(
                "groceries", D("300"), D("0"), rhythm.ROUTINE, purchase_dates=saturdays
            ),
        ],
        2026,
        12,
        DEC_1,
        limit=D("150.00"),
    )
    # 150 shared 100 : 300 → 37.50 held and 112.50 suggested
    lines_ = {line.line: line for line in found.lines}
    assert found.capped and found.total + found.held == D("150.00")
    assert lines_["out of pocket medical"].held == D("37.50")
    assert [o.amount for o in lines_["groceries"].opportunities] == [
        D("28.13"),
        D("28.13"),
        D("28.12"),
        D("28.12"),
    ]
    assert lines_["groceries"].withheld == D("187.50")


def test_never_a_zero_cent_suggestion():
    saturdays = tuple(
        purchase_dates(SpendingPattern("planned", "weekly", weekdays=(5,)), 2026, 12)
    )
    tiny = rhythm.line_suggestions(
        rhythm.LineInput("groceries", D("0.03"), D("0"), purchase_dates=saturdays),
        2026,
        12,
        DEC_1,
    )
    assert [o.amount for o in tiny.opportunities] == [D("0.01")] * 3
    assert all(o.amount > 0 for o in tiny.opportunities)


async def test_history_in_another_currency_is_never_an_amount(mcp, seed, connection):
    """A euro budget with Romanian-leu groceries recorded through the app:
    MITA converts nothing, so that history sets no euro amount."""
    await store(connection)
    user, m, token = await person(mcp, seed, income=800)
    for day in days_on({5}):
        await seed.txn(
            user,
            "300.00",
            "groceries",
            datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc),
            currency="RON",
        )
    draft = await call(m, token, "preview_monthly_budget")
    assert bases(draft)["groceries"] == "regional_statistics"
    assert amounts(draft)["groceries"] == "164.00"


async def test_a_saved_bills_category_history_is_not_budgeted_twice(
    mcp, seed, connection
):
    """A €30 public-transport pass saved as a bill and paid without a link
    every month: its category's history may be that bill, so MITA's public
    transport line keeps its share rather than budget the pass twice."""
    await store(connection)
    user, m, token = await person(mcp, seed, income=800)
    await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": "Transport card",
            "category": "public_transport",
            "amount": "30.00",
            "recurrence": "monthly",
            "day_of_month": 28,
            "idempotency_key": "card-key-0001",
        },
    )
    for month in SEP_TO_NOV:
        await seed.txn(
            user,
            "30.00",
            "public_transport",
            datetime(month[0], month[1], 2, 12, tzinfo=timezone.utc),
        )
    draft = await call(m, token, "preview_monthly_budget")
    assert bases(draft)["transport public"] == "mita_default"


async def test_the_fuel_figure_needs_a_car(mcp, seed, connection):
    """'Households that buy fuel' fits only someone who said they do."""
    await store(connection)
    _u, m, token = await person(mcp, seed, income=800)
    unknown = await call(m, token, "preview_monthly_budget")
    assert (bases(unknown)["transport gas"], amounts(unknown)["transport gas"]) == (
        "mita_default",
        "36.00",
    )
    car = await call(
        m,
        token,
        "preview_monthly_budget",
        {"spending_patterns": [{"line": "transport gas", "kind": "flexible"}]},
    )
    assert (bases(car)["transport gas"], amounts(car)["transport gas"]) == (
        "regional_statistics",
        "42.00",
    )


# --- the third review (verification of 4452e26, 2026-12-02) -----------------


async def test_lines_set_by_history_are_not_called_generic_shares(
    mcp, seed, connection
):
    """F1: a grocery habit sets groceries; the class sentence names the
    lines official figures set and says what sets the rest."""
    await store(connection)
    user, m, token = await person(mcp, seed, income=800)
    await records_begin(seed, user)
    await grocery_history(seed, user)
    draft = await call(m, token, "preview_monthly_budget")
    assert bases(draft)["groceries"] == "history"
    said = " ".join(draft["assumptions"])
    assert (
        "Official spending figures set Clothing, Dining out; the other lines the "
        "user's history or stated purchases where amount_basis says so" in said
    )
    assert "generic shares (the same for every class) the rest" not in said


async def test_without_a_class_the_household_scale_is_said_and_asked(
    mcp, seed, connection
):
    """F1: no income distribution (staging today), four people, ages not
    stated: the national figure is per adult equivalent × 2.5 (152 × 2.5 =
    380.00), so the preview says so and asks about children under 14."""
    await store(connection, without={catalog.INCOME_CUTOFF})
    _u, m, token = await person(mcp, seed, income=800, household=4)
    draft = await call(m, token, "preview_monthly_budget")
    assert draft["income_position"]["status"] == "not_classified"
    groceries = lines(draft)["groceries"]
    assert (groceries["amount"], groceries["amount_basis"]["basis"]) == (
        "380.00",
        "regional_statistics",
    )
    household = [a for a in draft["assumptions"] if a.startswith("Household:")]
    assert len(household) == 1
    assert "4 people = 2.5 adult equivalents" in household[0]
    assert "the official figures use it" in household[0]
    assert "income class" not in household[0]
    assert "Ask how many are children under 14" in household[0]
    assert not any("do not change with it" in a for a in draft["assumptions"])


async def test_recorded_average_and_history_amount_read_the_same_expenses(
    mcp, seed, connection
):
    """F2: a $300.00 grocery entry beside a euro habit — MITA converts
    nothing, so neither the amount nor the recorded average counts it (was:
    recorded 316.67 against 216.67 planned, and a warning about it)."""
    await store(connection)
    user, m, token = await person(mcp, seed, income=800)
    await records_begin(seed, user)
    await grocery_history(seed, user)
    await seed.txn(
        user,
        "300.00",
        "groceries",
        datetime(2026, 10, 14, 12, tzinfo=timezone.utc),
        currency="USD",
    )
    draft = await call(m, token, "preview_monthly_budget")
    groceries = lines(draft)["groceries"]
    assert (
        groceries["amount"],
        groceries["amount_basis"]["basis"],
        groceries["recorded_average"],
    ) == ("216.67", "history", "216.67")
    assert not any(
        w.startswith("Groceries: recorded average") for w in draft["warnings"]
    )


async def test_comparisons_use_the_evidence_the_line_would_get(mcp, seed, connection):
    """F3: Bulgaria €800 — official figures give dining out 20.00 and
    clothing 11.00. Clothing marked "does not apply" frees 11.00 (was 38.40,
    MITA's generic share); a personalized plan's unconfirmed lines say what
    MITA would really suggest."""
    await store(connection)
    _u, m, token = await person(mcp, seed, income=800)
    plain = await call(m, token, "preview_monthly_budget")
    assert (amounts(plain)["dining out"], amounts(plain)["clothing"]) == (
        "20.00",
        "11.00",
    )
    left_out = await call(
        m,
        token,
        "preview_monthly_budget",
        {"spending_patterns": [{"line": "clothing", "kind": "not_applicable"}]},
    )
    assert left_out["freed_money"]["total"] == "11.00"
    await call(
        m,
        token,
        "update_financial_profile",
        {"setup_answers": [{"topic": "everyday_spending", "answer": "described"}]},
    )
    personal = await call(
        m,
        token,
        "preview_monthly_budget",
        {"spending_patterns": [{"line": "groceries", "kind": "flexible"}]},
    )
    would = {n["category"]: n["would_suggest"] for n in personal["not_included"]}
    assert (would["dining out"], would["clothing"]) == ("20.00", "11.00")


async def test_no_us_label_without_a_confirmed_country(mcp, seed, connection):
    """F4: the app's registration stores "US" by default — not a statement —
    so an app user in dollars who never confirmed a country gets no label."""
    await store(connection)
    m = mcp.at(NOON)
    user = await seed.user(
        currency="USD",
        income="1000.00",
        onboarded=True,
        country="US",
        tz="America/New_York",
    )
    token = m.token(user)
    position = (await call(m, token, "preview_monthly_budget"))["income_position"]
    assert (position["status"], position["tier"], position["basis"]) == (
        "not_classified",
        None,
        "none",
    )
    assert position["reasons"][0]["code"] == "no_country"


def test_relabelled_waves_are_stale_in_the_statistics_too():
    """Note: get_regional_context's stale flag counts the year a budget-survey
    figure was collected; only budget-survey datasets are affected."""
    assert catalog.collected_start(catalog.HBS, "FR", date(2020, 1, 1)) == date(
        2015, 1, 1
    )
    assert catalog.collected_start(catalog.HBS, "BG", date(2020, 1, 1)) == date(
        2020, 1, 1
    )
    hicp = catalog.collected_start(catalog.HICP_ANNUAL_INDEX, "FR", date(2020, 1, 1))
    assert hicp == date(2020, 1, 1)

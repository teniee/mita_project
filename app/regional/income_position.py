"""Where a household's income places it in its own country — the income
class MITA plans with (owner brief 2026-12-01, "restore the real economic
personalization"; docs/chatgpt-app/economic-personalization.md).

The class is the household's **national income quintile**, from the
official distribution of the country's equivalised net disposable income
(Eurostat EU-SILC ``ilc_di01``: the top cut-off of each of the first four
fifths). MITA's five tiers are the five fifths:

    bottom fifth → low · second → lower_middle · third → middle ·
    fourth → upper_middle · top fifth → high

Method, every step from official figures:

1. **Per adult equivalent.** The monthly net income MITA plans with is taken
   as the whole household's (the survey counts every member's income,
   benefits and extra monthly salaries over the year — a household that
   states one of two salaries reads too low); it is divided by the
   household's adult equivalents on the
   modified OECD scale the survey itself uses (1 for the first adult, 0.5 for
   each other person aged 14 or over, 0.3 for each child under 14). With the
   household's size but not its children, the others are counted as aged 14
   or over — the larger scale, so never a higher class than the household's
   real one — and the position is *provisional*.
2. **In the survey's money.** The survey of year N measures the income of
   year N-1. The income is taken back to that year's prices with the
   country's all-items consumer price index (HICP annual averages, the
   latest complete year ÷ the income year). Incomes have grown faster than
   prices since — in Bulgaria the cut-offs rose 12–16 % between the incomes
   of 2023 and 2024 against 2.6 % prices — and that growth is not known for
   the years after the survey, so it is not guessed: a position measured
   against incomes two or more years old is *provisional*, with the
   distribution's own latest growth and the price change beside it
   (``distribution_growth``, ``price_growth``), and can read one fifth
   higher than a current distribution would place it.
3. **The fifth.** The income per adult equivalent a month, in the income
   year's money, against each cut-off ÷ 12: at or below the first → the
   bottom fifth, and so on; above the fourth → the top fifth.

Only for a country Eurostat's data may be used for (EU, EFTA, candidates),
in the user's own currency when it is the country's currency now — never a
conversion. Otherwise the household is **not classified** and MITA says so:
it never compares an income with numbers set in another currency (the old
rule compared every income with US-dollar figures).

Pure and deterministic: no database, no network, no clock.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, Iterable, Optional, Tuple

from app.regional import catalog
from app.regional.observations import is_stale
from app.regional.reference import OTHER_AGED_14_PLUS, equivalence_scale

CENT = Decimal("0.01")
RATIO = Decimal("0.000001")
ONE = Decimal("1")

CLASSIFIED = "classified"
PROVISIONAL = "provisional"
NOT_CLASSIFIED = "not_classified"

# MITA's tier (IncomeTier values) for each income fifth.
TIER_OF_QUINTILE: Dict[int, str] = {
    1: "low",
    2: "lower_middle",
    3: "middle",
    4: "upper_middle",
    5: "high",
}

# How the household's adult equivalents were counted.
SCALE_STATED = "stated"  # size and children under 14 stated
SCALE_ONE_PERSON = "one_person"
SCALE_AGES_ASSUMED = "others_counted_as_aged_14_plus"
SCALE_SIZE_UNKNOWN = "one_adult_assumed"

REASONS: Dict[str, str] = {
    # not classified
    "no_income": "the user has not stated a monthly net income",
    "no_country": "the user has not confirmed a country",
    "turned_off": "the user turned regional statistics off",
    "no_currency": "the user has not stated their currency",
    "not_covered": (
        "MITA has no official income distribution it may use for this country "
        "(Eurostat's license covers EU, EFTA and candidate countries)"
    ),
    "currency_mismatch": (
        "the distribution is in the country's own currency and the budget is in "
        "another one; MITA never converts currencies"
    ),
    "no_distribution": "MITA holds no income distribution for this country",
    "low_reliability": "the provider marks the distribution as of low reliability",
    # provisional
    "household_unknown": (
        "the household's size is not known, so it is counted as one adult"
    ),
    "household_ages_assumed": (
        "the number of children under 14 is not known, so everyone else in the "
        "household is counted as aged 14 or over"
    ),
    "distribution_old": "the latest income distribution is more than three years old",
    "prices_not_adjusted": (
        "no price index covers the survey's income year, so the income is "
        "compared without taking prices back to that year"
    ),
    "prices_old": "the latest price index is too old to bring today's money back",
    "incomes_older": (
        "the distribution measures incomes of two or more years ago; incomes "
        "have grown faster than prices since, so the household can read one "
        "fifth higher than today's incomes would place it"
    ),
    # the United States (2.12, owner brief 2026-12-18, §6): the state's
    # household income fifths (Census ACS), from the gross annual income only
    "no_us_state": (
        "MITA has no US state (or DC) for the household — optional, only the "
        "user can name it"
    ),
    "no_gross_income": (
        "the user has not stated the household's gross annual income — optional, "
        "only for this comparison; MITA never derives it from the monthly net income"
    ),
    "range_spans_fifths": (
        "the stated income range spans more than one of the state's fifths"
    ),
    "near_cutoff": (
        "the income is within the survey's 90 % margin of error of a fifth's limit, "
        "so it could belong to the neighbouring fifth"
    ),
    "income_year_differs": (
        "the state's fifths are of 2025 incomes (ACS 2025) and the stated income "
        "is two or more years later; it is compared without adjustment, so the "
        "household can read one fifth higher than today's incomes would place it"
    ),
}

METHOD_US = (
    "Census Bureau ACS 2025 1-year (B19080): the household's gross annual income "
    "as stated, before tax, against the inclusive upper limits of the state's "
    "household income fifths (P20, P40, P60, P80); a range gives a range of "
    "fifths. Never the monthly net income times twelve, never per person, no "
    "tax factor."
)
LIMITATION_US = (
    "A position among the state's households by income before tax in 2025 "
    "dollars, not equivalised for household size and not a judgment. The "
    "position itself sets no amount: MITA's groceries, dining out and clothing "
    "take national BLS spending of the household's NATIONAL income fifth, at "
    "the state's price level, for its size (amount_basis regional_statistics); "
    "fuel can use an estimate only when the household confirms that expense. "
    "Check amount_basis for the source used on each line."
)

METHOD = (
    "EU-SILC (Eurostat ilc_di01): the household's monthly net income ÷ its "
    "adult equivalents (modified OECD scale: 1 first adult, 0.5 each other "
    "person aged 14+, 0.3 each child under 14), taken back to the survey's "
    "income year with the country's all-items HICP, against the top cut-offs "
    "of the national income fifths ÷ 12."
)
LIMITATION = (
    "A position in the national distribution of incomes of the year before "
    "the survey: income growth since then is not counted (see "
    "distribution_growth against price_growth), so it can read one fifth "
    "higher than today's distribution would. The stated monthly net income is "
    "taken as the whole household's: other members' income, benefits and "
    "extra monthly salaries (13th, 14th) that the survey counts are missing "
    "unless included. National, never a city. A class shapes MITA's "
    "suggested amounts, never the user's own."
)


@dataclass(frozen=True)
class IncomePosition:
    status: str  # classified | provisional | not_classified
    tier: Optional[str] = None  # low … high (IncomeTier values)
    quintile: Optional[int] = None  # 1 (bottom fifth) … 5 (top fifth)
    reasons: Tuple[str, ...] = ()
    country: Optional[str] = None
    currency: Optional[str] = None
    monthly_income: Optional[Decimal] = None
    household_size: Optional[int] = None
    children_under_14: Optional[int] = None
    scale: Optional[Decimal] = None
    scale_basis: Optional[str] = None
    # income ÷ scale, in today's money; and in the survey's income-year money
    equivalised_monthly: Optional[Decimal] = None
    in_income_year_money: Optional[Decimal] = None
    price_factor: Optional[Decimal] = None  # HICP latest year ÷ income year
    price_year: Optional[int] = None
    # how the distribution's cut-offs grew in its latest year (median of the
    # four, %) and consumer prices over the same incomes' years (%)
    distribution_growth: Optional[Decimal] = None
    price_growth: Optional[Decimal] = None
    survey_year: Optional[int] = None
    income_year: Optional[int] = None
    # the four cut-offs a month per adult equivalent, in the user's currency
    cutoffs_monthly: Tuple[Decimal, ...] = ()
    quality_flags: Tuple[str, ...] = ()
    # the United States (2.12): the state's fifths of gross household income
    area: Optional[str] = None  # US-XX
    area_name: Optional[str] = None
    quintile_high: Optional[int] = None  # a range's top fifth, when higher
    gross_annual_income: Optional[Decimal] = None
    gross_annual_income_to: Optional[Decimal] = None
    annual_cutoffs: Tuple[int, ...] = ()

    @property
    def classified(self) -> bool:
        """True when MITA has a class for the household, provisional or not."""
        return self.tier is not None


def _year(row) -> int:
    return int(str(row.period)[:4])


def _flags(row) -> Tuple[str, ...]:
    return tuple(row.quality_flags or ())


def not_classified(reason: str, **extra) -> IncomePosition:
    return IncomePosition(NOT_CLASSIFIED, reasons=(reason,), **extra)


def household(
    size: Optional[int], children: Optional[int]
) -> Tuple[Decimal, str, Tuple[str, ...]]:
    """``(adult equivalents, how they were counted, provisional reasons)``."""
    if size is None:
        return ONE, SCALE_SIZE_UNKNOWN, ("household_unknown",)
    if size == 1:
        return ONE, SCALE_ONE_PERSON, ()
    if children is not None:
        return equivalence_scale(size, children), SCALE_STATED, ()
    older = ONE + OTHER_AGED_14_PLUS * Decimal(size - 1)
    return older, SCALE_AGES_ASSUMED, ("household_ages_assumed",)


def income_position(
    rows: Iterable,
    *,
    country: Optional[str],
    currency: Optional[str],
    monthly_income: Optional[Decimal],
    household_size: Optional[int],
    children_under_14: Optional[int],
    today: date,
    enabled: bool = True,
) -> IncomePosition:
    """The household's income position. ``rows`` are ``regional_observations``
    (or anything with the same attributes); rows of other countries are
    ignored."""
    base = dict(
        country=country,
        currency=currency,
        monthly_income=monthly_income,
        household_size=household_size,
        children_under_14=children_under_14,
    )
    if monthly_income is None or monthly_income <= 0:
        return not_classified("no_income", **base)
    if not country:
        return not_classified("no_country", **base)
    if not enabled:
        return not_classified("turned_off", **base)
    if not currency:
        return not_classified("no_currency", **base)
    if country not in catalog.EUROSTAT_COUNTRIES:
        return not_classified("not_covered", **base)
    current = catalog.national_currency(country, today.year)
    if current is None or currency != current:
        return not_classified("currency_mismatch", **base)

    mine = [r for r in rows if r.geo_code == country and r.provider == catalog.EUROSTAT]
    by_year: Dict[int, Dict[int, object]] = defaultdict(dict)
    # Lowest series key first: unit EUR before NAC when both are in euro
    # (the same figures), so the choice never depends on row order.
    for row in sorted(
        (
            r
            for r in mine
            if r.indicator == catalog.INCOME_CUTOFF and r.currency == currency
        ),
        key=lambda r: r.series_key,
    ):
        quintile = catalog.quintile_of(row.series_key)
        if quintile in (1, 2, 3, 4):
            by_year[_year(row)].setdefault(quintile, row)
    complete = sorted(
        (year for year, found in by_year.items() if len(found) == 4), reverse=True
    )
    if not complete:
        return not_classified("no_distribution", **base)
    survey_year = complete[0]
    cutoff_rows = [by_year[survey_year][q] for q in (1, 2, 3, 4)]
    if any("low_reliability" in _flags(r) for r in cutoff_rows):
        return not_classified("low_reliability", survey_year=survey_year, **base)
    income_year = survey_year - 1
    reasons = []

    scale, basis, household_reasons = household(household_size, children_under_14)
    reasons += household_reasons
    equivalised = monthly_income / scale

    indices = {
        _year(r): r
        for r in sorted(mine, key=lambda r: r.series_key)
        if r.indicator == catalog.PRICE_INDEX_ANNUAL and r.category == "CP00"
    }
    usable = sorted(year for year in indices if year >= income_year)
    factor = price_year = None
    if income_year in indices and usable:
        price_year = usable[-1]
        factor = (
            Decimal(str(indices[price_year].value))
            / Decimal(str(indices[income_year].value))
        ).quantize(RATIO, ROUND_HALF_UP)
        in_year = equivalised / factor
        if is_stale(catalog.HICP_ANNUAL_INDEX, indices[price_year].period_start, today):
            reasons.append("prices_old")
    else:
        reasons.append("prices_not_adjusted")
        in_year = equivalised

    cutoffs = tuple(Decimal(str(r.value)) / Decimal(12) for r in cutoff_rows)
    quintile = 1 + sum(1 for cut in cutoffs if in_year > cut)
    growth = prices = None
    before = by_year.get(survey_year - 1, {})
    if len(before) == 4:
        rates = sorted(
            Decimal(str(by_year[survey_year][q].value)) / Decimal(str(before[q].value))
            - ONE
            for q in (1, 2, 3, 4)
        )
        growth = ((rates[1] + rates[2]) / 2 * 100).quantize(
            Decimal("0.1"), ROUND_HALF_UP
        )
    if income_year in indices and income_year - 1 in indices:
        prices = (
            (
                Decimal(str(indices[income_year].value))
                / Decimal(str(indices[income_year - 1].value))
                - ONE
            )
            * 100
        ).quantize(Decimal("0.1"), ROUND_HALF_UP)
    if income_year <= today.year - 2:
        reasons.append("incomes_older")
    if is_stale(catalog.INCOME_DISTRIBUTION, cutoff_rows[0].period_start, today):
        reasons.append("distribution_old")
    flags = []
    for row in cutoff_rows + [indices.get(income_year), indices.get(price_year)]:
        for flag in _flags(row) if row is not None else ():
            if flag not in flags:
                flags.append(flag)
    return IncomePosition(
        PROVISIONAL if reasons else CLASSIFIED,
        tier=TIER_OF_QUINTILE[quintile],
        quintile=quintile,
        reasons=tuple(reasons),
        scale=scale,
        scale_basis=basis,
        equivalised_monthly=equivalised.quantize(CENT, ROUND_HALF_UP),
        in_income_year_money=in_year.quantize(CENT, ROUND_HALF_UP),
        price_factor=factor,
        price_year=price_year,
        distribution_growth=growth,
        price_growth=prices,
        survey_year=survey_year,
        income_year=income_year,
        cutoffs_monthly=tuple(c.quantize(CENT, ROUND_HALF_UP) for c in cutoffs),
        quality_flags=tuple(flags),
        **base,
    )

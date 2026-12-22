"""What US households spend, for MITA's own lines (2.12, owner briefs
2026-12-19 §2 and 2026-12-20 §4). Pure: no database, no network.

The amount for a line is national BLS Consumer Expenditure Survey 2025
spending of consumer units in the household's CE income group, for a
household of the user's size, at the user's state's price level::

    monthly = annual mean of the CE income group (per consumer unit)
              × sqrt(household size ÷ mean persons per consumer unit)
              × BEA regional price parity of the state ÷ 100
              ÷ 12, whole dollars

* **The CE group is BLS's own, chosen apart from the state position.** A
  state's fifth (``us_reference``, ACS B19080) says where the household
  stands in its state; the CE group is the quintile of income before taxes
  BLS published for the survey: lower limits $32,623 / $60,056 / $99,007 /
  $160,635 (release USDL-26-1619, Technical Note "Income Quintiles", and the
  workbook's "Lower limit" row), a limit being the lowest income of its
  group. Until 2026-12-20 MITA used the Census ACS national household fifths
  as a stand-in, which put $63,000 in the second group, BLS's third. Never
  the monthly net income × 12.
* **Prices once.** CE means are national; the state's RPP for that kind of
  spending (goods for groceries, clothing and fuel, other services for dining
  out) is applied once. The income is never deflated as well.
* **Household size** on the OECD square-root scale against the CE group's
  mean persons per consumer unit (ages are not used).
* **A gross-income range across two CE groups** has no group: the
  all-consumer-unit figures apply (groceries, clothing, fuel; dining out only
  by group, as in Europe).
* **Fuel** is "Gasoline and other fuels" from BLS's 2025 Table 1101 workbook
  (FRED carries no 2025 series; the retired GASOIL item is never used): an
  average over every consumer unit of the group, including those that bought
  none, so below what a household that drives spends. It applies only to a
  fuel line the user confirmed (``queries/personalization.CONFIRMED_ONLY``),
  never as a car cost for someone who may not drive.
* **2025 dollars, a bounded freshness policy** (``price_status``): the
  figures are used as they are through the end of the year after the survey
  (2026); during the next year (2027, the data gap until BLS publishes the
  2026 survey and MITA's dataset is rebuilt) they are used as PROVISIONAL
  2025-dollar estimates, flagged and said so wherever they set a line; after
  that they are refused (``prices_not_carried_forward``) and MITA's lines
  keep their generic share. MITA carries no US price index, so nothing is
  ever "inflated" to a later year, and nothing switches off at midnight:
  the year a figure is judged by is the plan's month (a January plan
  previewed in December is already provisional). Saved plans never change.

Every figure is a model estimate (``confidence`` low), labelled with its
sources; the user's own amounts are never changed by it.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional, Tuple

from app.regional import reference as reference_engine
from app.regional import us_reference

logger = logging.getLogger(__name__)

DATA = Path(__file__).with_name("data") / "us_spending_2025.json"
CONTENT_SHA256 = "29474603c11acc34c60b151d52e47a714547050cd2beaa59ee1f8ab89c2810fb"
SURVEY_YEAR = 2025
PROVIDER = "bls_ce"

# MITA's reference key -> (CE item, label, the state's price parity used)
ITEMS: Dict[str, Tuple[str, str, str]] = {
    "food": ("FOODHOME", "Food at home", "goods"),
    "restaurants": ("FOODAWAY", "Food away from home", "other"),
    "clothing": ("APPAREL", "Apparel and services", "goods"),
    "fuel": ("GASFUEL", "Gasoline and other fuels", "goods"),
}
# Every consumer unit: groceries, clothing and fuel (dining out only by
# group).
ALL_UNITS = ("food", "clothing", "fuel")
# The workbook's columns, for an item FRED does not carry (its provenance)
TABLE_1101_COLUMNS = (
    "All consumer units",
    "Lowest 20 percent",
    "Second 20 percent",
    "Third 20 percent",
    "Fourth 20 percent",
    "Highest 20 percent",
)

# The freshness of the survey's dollars on the date a figure is for
PRICES_CURRENT = "current"
PRICES_PROVISIONAL = "provisional"
PRICES_REFUSED = "refused"

FLAG_MODEL = "model_estimate"
FLAG_STATE_PRICES = "national_figure_at_state_prices"
FLAG_SIZE_UNKNOWN = "household_size_unknown"
FLAG_NONBUYERS = "includes_households_that_spent_nothing"
FLAG_PROVISIONAL = "provisional_survey_year_dollars"

REASONS = {
    "no_us_state": (
        "MITA has no US state for the household, so it has no price level for "
        "it. It is optional: only the user can name it."
    ),
    "no_gross_income": (
        "Spending by income group needs the household's gross annual income "
        "(before tax), which the user has not stated."
    ),
    "range_spans_groups": (
        "The stated gross income range spans two of BLS's income groups: MITA "
        "uses the figure for every household instead."
    ),
    "no_verified_figure": (
        "MITA holds no verified figure for this spending in a source it can read."
    ),
    "prices_not_carried_forward": (
        "The survey's dollars are more than a year past their provisional use "
        "and MITA holds no newer US survey or price update: no figure is used."
    ),
    "currency_mismatch": "US figures are in US dollars; the budget is not.",
    "us_data_unavailable": (
        "MITA's US spending figures are not available in this version, so "
        "MITA's own shares apply and nothing is estimated from statistics."
    ),
}
METHOD = (
    "BLS Consumer Expenditure Surveys 2025: the annual mean spending of consumer "
    "units in BLS's income group (quintile of income before taxes, 2025 lower "
    "limits $32,623 / $60,056 / $99,007 / $160,635) of the household's stated "
    "gross annual income (never the monthly net income × 12), × the square root "
    "of (household size ÷ that group's mean persons per consumer unit), × the "
    "state's BEA regional price parity for this kind of spending ÷ 100 "
    "(applied once), ÷ 12, whole dollars."
)
LIMITATION = (
    "An estimate: a national average for households with a similar gross "
    "income, including those that spent nothing on it, adjusted to the state's "
    "average price level and the household's size — not spending observed in "
    "the user's state or group, not a city figure, not a shop price and not "
    "the user's own cost. In 2025 dollars. When a line's amount_basis is "
    "regional_statistics, it set that line's default amount; the user's own "
    "amount replaces it."
)
PROVISIONAL_NOTE = (
    "Provisional: in {survey} dollars, not carried forward to {year} prices "
    "(MITA holds no newer US survey or price update yet)."
)


class SpendingDataError(RuntimeError):
    """The packaged dataset is missing or not the one MITA reviewed."""


@dataclass(frozen=True)
class Group:
    number: int  # 0 = every consumer unit, 1..5 = income fifths
    persons: Decimal
    income_before_taxes: Decimal
    items: Dict[str, Decimal]


def _canonical(data: dict) -> str:
    content = {k: v for k, v in data.items() if k != "retrieved"}
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


@lru_cache(maxsize=1)
def _load() -> dict:
    try:
        data = json.loads(DATA.read_text())
    except (OSError, ValueError) as exc:
        raise SpendingDataError(
            f"us_spending_2025.json cannot be read ({type(exc).__name__})"
        ) from None
    if _canonical(data) != CONTENT_SHA256:
        raise SpendingDataError(
            "us_spending_2025.json does not match its pinned SHA-256"
        )
    return data


def group(number: int) -> Group:
    raw = _load()["groups"][str(number)]
    return Group(
        number=number,
        persons=Decimal(str(raw["persons"])),
        income_before_taxes=Decimal(str(raw["income_before_taxes"])),
        items={k: Decimal(str(v)) for k, v in raw["items"].items()},
    )


def ce_lower_limits() -> Tuple[Decimal, ...]:
    """BLS's lower limits of CE income groups 2..5 (inclusive)."""
    return tuple(Decimal(v) for v in _load()["ce_income_groups"]["lower_limits"])


def survey_year() -> int:
    return int(_load()["survey_year"])


def price_status(as_of: date) -> str:
    """How the survey's dollars may be used for a figure meant for
    ``as_of``: current through the end of the year after the survey,
    provisional during the next year (the data gap), refused after."""
    gap = as_of.year - survey_year()
    if gap <= 1:
        return PRICES_CURRENT
    if gap == 2:
        return PRICES_PROVISIONAL
    return PRICES_REFUSED


def sources() -> list:
    return list(_load()["sources"])


def ce_group(low: Decimal, high: Optional[Decimal] = None) -> Optional[int]:
    """BLS's CE income group (1..5) of a gross annual household income: 1 +
    the number of BLS lower limits at or below it (a limit is the lowest
    income of its group). A range whose ends fall in different groups has
    none."""
    limits = ce_lower_limits()

    def number(income: Decimal) -> int:
        return 1 + sum(1 for limit in limits if income >= limit)

    first = number(low)
    last = number(high if high is not None else low)
    return first if first == last else None


def scale(household_size: int, persons: Decimal) -> Decimal:
    """sqrt(household size ÷ mean persons per consumer unit), 6 decimals."""
    with localcontext() as context:
        context.prec = 28
        return (
            (Decimal(household_size) / persons)
            .sqrt()
            .quantize(Decimal("0.000001"), ROUND_HALF_UP)
        )


def _unavailable(key: str, code: str, label: str, reason: str, **extra):
    return reference_engine.Reference(
        key,
        code,
        label,
        reference_engine.INSUFFICIENT,
        reason=reason,
        provider=PROVIDER,
        **extra,
    )


def _series(code: str, number: int) -> Tuple[str, ...]:
    """Where each input comes from: FRED's series id, or the row and column
    of BLS's Table 1101 for an item FRED does not carry."""
    persons = f"CXU980010LB01{number + 1:02d}M"
    if _load().get("item_sources", {}).get(code, "fred") == "fred":
        return (f"CXU{code}LB01{number + 1:02d}M", persons)
    label = next(v[1] for v in ITEMS.values() if v[0] == code)
    return (
        f"BLS CE {survey_year()} Table 1101: {label}, {TABLE_1101_COLUMNS[number]}",
        persons,
    )


def _reference(
    key: str,
    found: Group,
    state: us_reference.StateReference,
    size: Optional[int],
    as_of: Optional[date] = None,
) -> reference_engine.Reference:
    code, label, price_line = ITEMS[key]
    annual = found.items[code]
    people = size if size else 1
    factor = scale(people, found.persons)
    rpp = Decimal(str(state.rpp[price_line]))
    exact = (annual * factor * rpp / Decimal(100) / Decimal(12)).quantize(
        Decimal("0.01"), ROUND_HALF_UP
    )
    flags = [FLAG_MODEL, FLAG_STATE_PRICES, FLAG_NONBUYERS]
    if not size:
        flags.append(FLAG_SIZE_UNKNOWN)
    if as_of is not None and price_status(as_of) == PRICES_PROVISIONAL:
        flags.append(FLAG_PROVISIONAL)
    return reference_engine.Reference(
        key,
        code,
        label,
        reference_engine.AVAILABLE,
        currency="USD",
        household_size=people,
        survey_year=survey_year(),
        price_year=survey_year(),
        price_factor=(rpp / Decimal(100)).quantize(Decimal("0.000001")),
        quality_flags=tuple(flags),
        scope="income_quintile" if found.number else "all_households",
        quintile=found.number or None,
        household_scale=factor,
        household_amount=exact.quantize(Decimal("1"), ROUND_HALF_UP),
        provider=PROVIDER,
        geography=state.code,
        geography_name=state.name,
        annual_mean=annual,
        cu_persons=found.persons,
        rpp=rpp,
        rpp_line=price_line,
        exact_monthly=exact,
        series=_series(code, found.number),
    )


def references(
    *,
    state_code: Optional[str],
    currency: Optional[str],
    gross_low: Optional[Decimal],
    gross_high: Optional[Decimal],
    household_size: Optional[int],
    today: date,
    as_of: Optional[date] = None,
) -> Tuple[
    Dict[str, reference_engine.Reference], Dict[str, reference_engine.Reference]
]:
    """``(by income group, every consumer unit)``, keyed like the EU
    references (food, restaurants, clothing, fuel). ``as_of``: the date the
    figures are for — the plan's month when later than today (a January plan
    previewed in December is judged as January's); ``today`` otherwise."""
    when = max(today, as_of) if as_of is not None else today

    def refuse(reason: str):
        by_class = {k: _unavailable(k, ITEMS[k][0], ITEMS[k][1], reason) for k in ITEMS}
        by_country = {
            k: _unavailable(k, ITEMS[k][0], ITEMS[k][1], reason) for k in ALL_UNITS
        }
        return by_class, by_country

    if currency != "USD":
        return refuse("currency_mismatch")
    try:
        return _references(
            state_code, gross_low, gross_high, household_size, when, refuse
        )
    except SpendingDataError:
        # A dataset that is missing or not the reviewed one never takes a
        # budget down and never yields a figure: MITA's own shares apply and
        # the line says why (the error names no user data).
        logger.error("us_spending dataset unavailable: figures refused")
        return refuse("us_data_unavailable")


def _references(state_code, gross_low, gross_high, household_size, when, refuse):
    """``references`` once the currency is USD; reads the dataset."""
    if price_status(when) == PRICES_REFUSED:
        return refuse("prices_not_carried_forward")
    state = us_reference.state(state_code)
    if state is None:
        return refuse("no_us_state")
    by_country = {
        k: _reference(k, group(0), state, household_size, when) for k in ALL_UNITS
    }
    if gross_low is None:
        reason = "no_gross_income"
    else:
        number = ce_group(gross_low, gross_high)
        if number is not None:
            found = group(number)
            return (
                {k: _reference(k, found, state, household_size, when) for k in ITEMS},
                by_country,
            )
        reason = "range_spans_groups"
    return (
        {k: _unavailable(k, ITEMS[k][0], ITEMS[k][1], reason) for k in ITEMS},
        by_country,
    )

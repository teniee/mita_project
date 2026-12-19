"""What US households spend, for MITA's own lines (2.12, owner brief
2026-12-19, §2). Pure: no database, no network.

The amount for a line is national BLS Consumer Expenditure Survey 2025
spending of consumer units with a similar gross income, for a household of
the user's size, at the user's state's price level::

    monthly = annual mean of the CE income group (per consumer unit)
              × sqrt(household size ÷ mean persons per consumer unit)
              × BEA regional price parity of the state ÷ 100
              ÷ 12, whole dollars

* **The CE group is chosen separately from the state position.** A state's
  fifth (``us_reference``, ACS B19080) says where the household stands in its
  state; the CE group is the NATIONAL fifth of the same stated gross annual
  household income (ACS 2025 national limits — BLS publishes CE's own limits
  in no series MITA can read; every CE group's mean income lies inside the
  matching national fifth, checked when the dataset is built). Never the
  monthly net income × 12.
* **Prices once.** CE means are national; the state's RPP for that kind of
  spending (goods for groceries and clothing, other services for dining out)
  is applied once. The income is never deflated as well.
* **Household size** on the OECD square-root scale against the CE group's
  mean persons per consumer unit (FRED has no 2025 children by group for the
  two lowest fifths, so ages are not used).
* **A gross-income range across two national fifths** has no group: the
  all-consumer-unit figures apply (groceries and clothing; dining out only by
  group, as in Europe).
* **Fuel has no verified figure** (BLS 2025 gasoline by income fifth is not
  on FRED, bls.gov refuses automated requests): never fabricated, never the
  retired item. A fuel line keeps MITA's generic share or the user's amount.
* **2025 dollars.** Until 2026 ends the latest full year of prices is the
  survey's own; from 2027 the figures would need carrying forward with US
  prices, which MITA does not hold yet: then they are refused
  (``prices_not_carried_forward``), never silently stale.

Every figure is a model estimate (``confidence`` low), labelled with its
series ids; the user's own amounts are never changed by it.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional, Tuple

from app.regional import reference as reference_engine
from app.regional import us_reference

DATA = Path(__file__).with_name("data") / "us_spending_2025.json"
CONTENT_SHA256 = "c32706706ca30234100da9a38c26a90e97b9fac7e95cef46719c5a255dcbc538"
SURVEY_YEAR = 2025
PROVIDER = "bls_ce"

# MITA's reference key -> (CE item, label, the state's price parity used)
ITEMS: Dict[str, Tuple[str, str, str]] = {
    "food": ("FOODHOME", "Food at home", "goods"),
    "restaurants": ("FOODAWAY", "Food away from home", "other"),
    "clothing": ("APPAREL", "Apparel and services", "goods"),
}
# Every consumer unit: groceries and clothing (dining out only by group).
ALL_UNITS = ("food", "clothing")
FUEL = ("fuel", "GASFUEL", "Gasoline and motor fuel")

FLAG_MODEL = "model_estimate"
FLAG_STATE_PRICES = "national_figure_at_state_prices"
FLAG_SIZE_UNKNOWN = "household_size_unknown"
FLAG_NONBUYERS = "includes_households_that_spent_nothing"

REASONS = {
    "no_us_state": (
        "MITA does not know which US state the household lives in, so it has no "
        "price level for it: ask for the state."
    ),
    "no_gross_income": (
        "Spending by income group needs the household's gross annual income "
        "(before tax), which the user has not stated."
    ),
    "range_spans_groups": (
        "The stated gross income range spans two national income fifths: MITA "
        "uses the figure for every household instead."
    ),
    "no_verified_figure": (
        "MITA holds no verified 2025 figure for this spending (BLS gasoline by "
        "income fifth is not published in a source MITA can read)."
    ),
    "prices_not_carried_forward": (
        "The 2025 survey's dollars would need carrying forward with US prices, "
        "which MITA does not hold yet: no figure is used."
    ),
    "currency_mismatch": "US figures are in US dollars; the budget is not.",
}
METHOD = (
    "BLS Consumer Expenditure Surveys 2025: the annual mean spending of consumer "
    "units in the national income fifth of the household's stated gross annual "
    "income (Census ACS 2025 national fifth limits; never the monthly net "
    "income × 12), × the square root of (household size ÷ that group's mean "
    "persons per consumer unit), × the state's BEA regional price parity for "
    "this kind of spending ÷ 100 (applied once), ÷ 12, whole dollars."
)
LIMITATION = (
    "A national average for households with a similar gross income, including "
    "those that spent nothing on it, at the state's average price level: not a "
    "city figure, not a shop price and not the user's own cost. When a line's "
    "amount_basis is regional_statistics, it set that line's default amount; "
    "the user's own amount replaces it."
)


class SpendingDataError(RuntimeError):
    """The packaged dataset is not the one MITA reviewed."""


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
    data = json.loads(DATA.read_text())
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


def national_limits() -> Tuple[Decimal, ...]:
    return tuple(Decimal(v) for v in _load()["national_fifth"]["upper_limits"])


def sources() -> list:
    return list(_load()["sources"])


def ce_group(low: Decimal, high: Optional[Decimal] = None) -> Optional[int]:
    """The national income fifth of a gross annual household income (ACS
    limits are inclusive upper limits: fifth = 1 + the limits exceeded); a
    range whose ends fall in different fifths has none."""
    limits = national_limits()
    first = 1 + sum(1 for limit in limits if low > limit)
    last = 1 + sum(1 for limit in limits if (high if high is not None else low) > limit)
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


def _reference(
    key: str, found: Group, state: us_reference.StateReference, size: Optional[int]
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
    return reference_engine.Reference(
        key,
        code,
        label,
        reference_engine.AVAILABLE,
        currency="USD",
        household_size=people,
        survey_year=SURVEY_YEAR,
        price_year=SURVEY_YEAR,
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
        series=(
            f"CXU{code}LB01{found.number + 1:02d}M",
            f"CXU980010LB01{found.number + 1:02d}M",
        ),
    )


def references(
    *,
    state_code: Optional[str],
    currency: Optional[str],
    gross_low: Optional[Decimal],
    gross_high: Optional[Decimal],
    household_size: Optional[int],
    today: date,
) -> Tuple[
    Dict[str, reference_engine.Reference], Dict[str, reference_engine.Reference]
]:
    """``(by income group, every consumer unit)``, keyed like the EU
    references (food, restaurants, clothing; fuel always unavailable)."""
    fuel = _unavailable(*FUEL, "no_verified_figure")
    every = {k: None for k in ALL_UNITS}

    def refuse(reason: str):
        by_class = {k: _unavailable(k, ITEMS[k][0], ITEMS[k][1], reason) for k in ITEMS}
        by_country = {
            k: _unavailable(k, ITEMS[k][0], ITEMS[k][1], reason) for k in every
        }
        by_country["fuel"] = fuel
        return by_class, by_country

    if currency != "USD":
        return refuse("currency_mismatch")
    if today.year - 1 > SURVEY_YEAR:
        return refuse("prices_not_carried_forward")
    state = us_reference.state(state_code)
    if state is None:
        return refuse("no_us_state")
    by_country = {k: _reference(k, group(0), state, household_size) for k in every}
    by_country["fuel"] = fuel
    if gross_low is None:
        reason = "no_gross_income"
    else:
        number = ce_group(gross_low, gross_high)
        if number is not None:
            found = group(number)
            return (
                {k: _reference(k, found, state, household_size) for k in ITEMS},
                by_country,
            )
        reason = "range_spans_groups"
    return (
        {k: _unavailable(k, ITEMS[k][0], ITEMS[k][1], reason) for k in ITEMS},
        by_country,
    )

"""MITA's US reference: the 50 states and DC (owner brief 2026-12-18, §6).

Where a US household's income stands in ITS state: the state's household
income fifths from the Census Bureau's ACS 2025 1-year estimates (table
B19080: the inclusive upper limits P20, P40, P60, P80, with their 90 %
margins of error), compared with the household's GROSS annual income in USD
as the user states it — never a net income times twelve, never per person,
never a tax factor. A range gives a range of fifths. BEA's Regional Price
Parities (2025) describe the state's price level for context only; nothing
here sets an amount.

The data is a packaged file built by ``scripts/mcp/build_us_reference.py``
from the official files (their URLs and SHA-256 inside it). It is activated
only when its content digest equals ``CONTENT_SHA256`` — a changed file is
refused, so a dataset is activated or rolled back as one unit with the code
that pins it. Pure: no I/O after the first load, no clock.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Dict, Mapping, Optional, Tuple

DATA = Path(__file__).with_name("data") / "us_reference_2025.json"
# The content digest of the dataset this code was reviewed with (canonical
# JSON, sorted keys): printed by the builder. Change both together.
CONTENT_SHA256 = "0e51692ff7743b410b0b277d46c8dddeae02353486eb4d6e75a401c7f5d471a2"
DATASET_VERSION = "2025.1"
AREAS = 51
CODE = re.compile(r"US-[A-Z]{2}")  # ISO 3166-2, as the budget engine's regions


class ReferenceError(RuntimeError):
    """The packaged dataset is not the reviewed one, or is malformed."""


@dataclass(frozen=True)
class StateReference:
    code: str  # US-XX
    fips: str
    name: str
    upper_limits: Tuple[int, int, int, int]  # P20, P40, P60, P80, inclusive
    upper_limits_moe90: Tuple[int, int, int, int]
    median: int
    median_moe90: int
    rpp: Mapping[str, float]


def _canonical(doc: dict) -> bytes:
    return json.dumps(doc, sort_keys=True, separators=(",", ":")).encode("utf-8")


@lru_cache(maxsize=1)
def _load() -> Tuple[dict, Dict[str, StateReference]]:
    try:
        doc = json.loads(DATA.read_text())
    except (OSError, ValueError) as error:
        raise ReferenceError(f"US reference unreadable: {error.__class__.__name__}")
    digest = hashlib.sha256(_canonical(doc)).hexdigest()
    if digest != CONTENT_SHA256:
        raise ReferenceError(
            "US reference is not the reviewed dataset (digest differs)"
        )
    if doc.get("version") != DATASET_VERSION or len(doc.get("areas", {})) != AREAS:
        raise ReferenceError("US reference: unexpected version or area count")
    states: Dict[str, StateReference] = {}
    for code, a in doc["areas"].items():
        cut = tuple(int(x) for x in a["quintile_upper_limits"])
        if len(cut) != 4 or any(x >= y for x, y in zip(cut, cut[1:])) or cut[0] <= 0:
            raise ReferenceError(f"US reference: {code} cut-offs malformed")
        states[code] = StateReference(
            code=code,
            fips=a["fips"],
            name=a["name"],
            upper_limits=cut,  # type: ignore[arg-type]
            upper_limits_moe90=tuple(int(x) for x in a["quintile_upper_limits_moe90"]),  # type: ignore[arg-type]
            median=int(a["median"]),
            median_moe90=int(a["median_moe90"]),
            rpp=dict(a["rpp"]),
        )
    return doc, states


def states() -> Dict[str, StateReference]:
    return dict(_load()[1])


def state(code: Optional[str]) -> Optional[StateReference]:
    if not code:
        return None
    return _load()[1].get(code.strip().upper())


def names_state(region: Optional[str]) -> bool:
    """Whether an account's free-text region is one US state: its code
    ("US-CA", the budget engine's own) or its name ("California"). Two letters
    alone are a country ("CA" is Canada)."""
    text = (region or "").strip()
    if not text:
        return False
    if CODE.fullmatch(text.upper()):
        return True
    return text.casefold() in {ref.name.casefold() for ref in _load()[1].values()}


def sources() -> list:
    return list(_load()[0]["sources"])


def income_year() -> int:
    return int(_load()[0]["income_year"])


def quintile(income: Decimal, ref: StateReference) -> int:
    """1 + how many of the state's four cut-offs the income strictly exceeds:
    an income equal to a cut-off belongs to the lower fifth (the limits are
    inclusive upper bounds)."""
    if income <= 0:
        raise ValueError("a gross annual income must be above 0")
    return 1 + sum(1 for limit in ref.upper_limits if income > limit)


def quintile_range(
    low: Decimal, high: Optional[Decimal], ref: StateReference
) -> Tuple[int, int]:
    """The fifths a stated income range spans (low <= high)."""
    top = high if high is not None else low
    if top < low:
        raise ValueError("the range's upper end is below its lower end")
    return quintile(low, ref), quintile(top, ref)


def near_cutoff(income: Decimal, ref: StateReference) -> bool:
    """True when the income is within a cut-off's 90 % margin of error: the
    fifth could be the neighbouring one."""
    return any(
        abs(income - limit) <= moe
        for limit, moe in zip(ref.upper_limits, ref.upper_limits_moe90)
    )


__all__ = [
    "AREAS",
    "CONTENT_SHA256",
    "DATASET_VERSION",
    "ReferenceError",
    "StateReference",
    "income_year",
    "near_cutoff",
    "quintile",
    "quintile_range",
    "sources",
    "state",
    "states",
]

"""Build MITA's US spending reference (2.12, owner brief 2026-12-19, §2).

Reads saved FRED series pages (BLS Consumer Expenditure Surveys, republished
by the Federal Reserve Bank of St. Louis) and the Census ACS 2025 B19080
summary file, validates every figure, and writes
``app/regional/data/us_spending_2025.json`` with each input's series id, page
title, observation year, value, URL and page SHA-256. Prints the canonical
content SHA-256 that ``app/regional/us_spending.py`` pins.

What it holds, and why only this:

* BLS CE 2025 annual means per consumer unit (CU), for all CUs and for each
  fifth of CU income before taxes (FRED ``CXU<item>LB01<g>M``, g = 01 all,
  02..06 lowest..highest): food at home (FOODHOME), food away from home
  (FOODAWAY), apparel and services (APPAREL); persons per CU (980010) and
  mean income before taxes (INCBEFTX) for each group.
* Census ACS 2025 national household income fifth upper limits
  (B19080, row 0100000US) — MITA places a household's stated gross income in
  the national fifth to choose the CE group (CE publishes no limits in the
  series MITA can read). The builder checks every CE group's mean income lies
  inside the matching national fifth.
* Fuel: NOT included. BLS's 2025 gasoline item by income fifth is not on FRED
  (no ``CXUGASFUEL`` series; ``CXUGASOIL`` ended in 2023, a retired item) and
  bls.gov answers automated requests with 403. Never fabricated, never taken
  from the retired item.

Fetching (the pages are untrusted input; run this script with ``python -I``)::

    for item in FOODHOME FOODAWAY APPAREL 980010 INCBEFTX; do
      for g in 01 02 03 04 05 06; do
        curl -sS -o "CXU${item}LB01${g}M.html" \\
          "https://fred.stlouisfed.org/series/CXU${item}LB01${g}M"; sleep 1
      done
    done

Usage::

    python -I scripts/mcp/build_us_spending.py <pages_dir> <acsdt1y2025-b19080.dat>
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "app" / "regional" / "data" / "us_spending_2025.json"
SURVEY_YEAR = 2025

ITEMS = {
    "FOODHOME": "Expenditures: Food at Home",
    "FOODAWAY": "Expenditures: Food Away from Home",
    "APPAREL": "Expenditures: Apparel and Services",
}
CHARACTERISTICS = {
    "980010": "Consumer Unit Characteristics: Number of People in CU",
    "INCBEFTX": "Income Before Taxes",
}
GROUPS = {
    "01": (0, "All Consumer Units"),
    "02": (1, "Lowest 20 Percent"),
    "03": (2, "Second 20 Percent"),
    "04": (3, "Third 20 Percent"),
    "05": (4, "Fourth 20 Percent"),
    "06": (5, "Highest 20 Percent"),
}
OBSERVATION = re.compile(
    r"(\d{4}): <span class=\"series-meta-observation-value\">([^<]*)</span> \|\s*([^|]*)\|"
)
TITLE = re.compile(r"<title>([^<]*)</title>")


def fail(message: str) -> None:
    raise SystemExit(f"build_us_spending: {message}")


def read_series(pages: Path, item: str, code: str) -> dict:
    sid = f"CXU{item}LB01{code}M"
    path = pages / f"{sid}.html"
    if not path.is_file():
        fail(f"{sid}: page missing ({path.name})")
    raw = path.read_bytes()
    page = raw.decode("utf-8", errors="replace")
    title_m = TITLE.search(page)
    obs = OBSERVATION.search(page)
    if not title_m or not obs:
        fail(f"{sid}: no title or observation on the page")
    title = html.unescape(title_m.group(1)).split("|")[0].strip()
    expected = ITEMS.get(item) or CHARACTERISTICS[item]
    group_label = GROUPS[code][1]
    if expected not in title or f"({sid})" not in title:
        fail(f"{sid}: unexpected title {title!r}")
    if code != "01" and (
        "Quintiles of Income Before Taxes" not in title or group_label not in title
    ):
        fail(f"{sid}: not the {group_label} of income before taxes: {title!r}")
    if code == "01" and "All Consumer Units" not in title:
        fail(f"{sid}: not all consumer units: {title!r}")
    year = int(obs.group(1))
    if year != SURVEY_YEAR:
        fail(f"{sid}: latest observation is {year}, not {SURVEY_YEAR}")
    text = obs.group(2).replace(",", "").strip()
    try:
        value = float(text)
    except ValueError:
        fail(f"{sid}: value {obs.group(2)!r} is not a number")
    if not value > 0:
        fail(f"{sid}: value {value} is not positive")
    units = obs.group(3).strip()
    return {
        "id": sid,
        "title": title,
        "url": f"https://fred.stlouisfed.org/series/{sid}",
        "observation_year": year,
        "value": int(value) if value == int(value) else value,
        "units": units,
        "page_sha256": hashlib.sha256(raw).hexdigest(),
    }


def national_limits(dat: Path) -> dict:
    lines = dat.read_text().splitlines()
    header = lines[0].split("|")
    for line in lines[1:]:
        cells = line.split("|")
        if cells[0] == "0100000US":
            row = dict(zip(header, cells))
            limits = [int(row[f"B19080_E00{i}"]) for i in range(1, 5)]
            moe = [int(row[f"B19080_M00{i}"]) for i in range(1, 5)]
            if limits != sorted(limits) or len(set(limits)) != 4:
                fail(f"national limits do not rise: {limits}")
            return {
                "upper_limits": limits,
                "upper_limits_moe90": moe,
                "source_sha256": hashlib.sha256(dat.read_bytes()).hexdigest(),
            }
    fail("no national row (0100000US) in the B19080 file")


def canonical(data: dict) -> str:
    content = {k: v for k, v in data.items() if k != "retrieved"}
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def build(pages: Path, dat: Path) -> dict:
    series = []
    groups = {str(g): {"items": {}} for g in range(0, 6)}
    for item in list(ITEMS) + list(CHARACTERISTICS):
        for code, (group, _label) in GROUPS.items():
            found = read_series(pages, item, code)
            series.append(found)
            target = groups[str(group)]
            if item in ITEMS:
                target["items"][item] = found["value"]
            elif item == "980010":
                target["persons"] = found["value"]
            else:
                target["income_before_taxes"] = found["value"]
    national = national_limits(dat)
    limits = national["upper_limits"]
    # Each CE group's mean income must lie in the matching national fifth:
    # what makes the national fifth a fair stand-in for the CE group.
    bounds = [0] + limits + [float("inf")]
    for g in range(1, 6):
        mean = groups[str(g)]["income_before_taxes"]
        if not bounds[g - 1] < mean <= bounds[g]:
            fail(
                f"CE group {g}'s mean income {mean} is outside the national "
                f"fifth ({bounds[g - 1]}, {bounds[g]}]"
            )
    for g in range(1, 5):
        a, b = groups[str(g)], groups[str(g + 1)]
        if not a["income_before_taxes"] < b["income_before_taxes"]:
            fail(f"CE mean incomes do not rise at group {g}")
    data = {
        "dataset": "mita_us_spending",
        "version": "2025.1",
        "survey_year": SURVEY_YEAR,
        "unit": "USD per consumer unit per year (annual mean, including non-buyers)",
        "groups": groups,
        "national_fifth": national,
        "not_available": {
            "GASFUEL": (
                "BLS CE 2025 gasoline by income fifth is not on FRED (no CXUGASFUEL "
                "series; CXUGASOIL is a retired item ending in 2023) and bls.gov "
                "refused automated requests (HTTP 403): no verified figure."
            ),
            "children_by_group": (
                "FRED's 'Number of Children Under 18' has no 2025 value for the two "
                "lowest fifths: household size uses persons per CU only."
            ),
        },
        "sources": sorted(series, key=lambda s: s["id"])
        + [
            {
                "id": "census_acs1_2025_b19080_national",
                "title": "ACS 2025 1-year, B19080 Household income quintile upper "
                "limits, United States",
                "url": "https://www2.census.gov/programs-surveys/acs/summary_file/"
                "2025/table-based-SF/data/1YRData/acsdt1y2025-b19080.dat",
                "sha256": national["source_sha256"],
            }
        ],
        "retrieved": date.today().isoformat(),
    }
    return data


def main(argv) -> None:
    if len(argv) != 3:
        fail("usage: build_us_spending.py <pages_dir> <acsdt1y2025-b19080.dat>")
    data = build(Path(argv[1]), Path(argv[2]))
    OUT.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}")
    print(f"content sha256 {canonical(data)}")


if __name__ == "__main__":
    main(sys.argv)

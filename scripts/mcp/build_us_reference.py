#!/usr/bin/env python3
"""Build MITA's US reference (50 states and DC) from the official files.

Owner brief 2026-12-18, §6. Inputs, downloaded by the operator and checked by
their SHA-256 here (never fetched by the service):

* Census ACS 2025 1-year summary file, table-based:
  https://www2.census.gov/programs-surveys/acs/summary_file/2025/table-based-SF/data/1YRData/acsdt1y2025-b19080.dat
  (household income quintile upper limits P20..P80, with 90 % margins of
  error) and ``acsdt1y2025-b19013.dat`` (median household income);
* BEA Regional Price Parities by state, 2025 (``SARPP.zip`` from
  https://apps.bea.gov/regional/zip/SARPP.zip): all items, goods, housing,
  utilities, other services.

Output: ``app/regional/data/us_reference_2025.json`` — one record per state
code ``US-XX`` (FIPS, name, the four cut-offs and their margins, the median
and its margin, the RPPs) and the national figures, with every source's URL
and checksum. Puerto Rico (FIPS 72) is left out: the brief covers the 50
states and DC. Validation refuses anything else than exactly 51 areas, a
cut-off that does not rise, a missing RPP or a value that is not a positive
number. Prints the content digest to pin in ``app.regional.us_reference``.

Usage:
    python scripts/mcp/build_us_reference.py <dir with the three files> [--out PATH]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "app" / "regional" / "data" / "us_reference_2025.json"

SOURCES = {
    "acsdt1y2025-b19080.dat": {
        "id": "census_acs1_2025_b19080",
        "title": "ACS 2025 1-year, B19080 Household income quintile upper limits",
        "url": "https://www2.census.gov/programs-surveys/acs/summary_file/2025/table-based-SF/data/1YRData/acsdt1y2025-b19080.dat",
    },
    "acsdt1y2025-b19013.dat": {
        "id": "census_acs1_2025_b19013",
        "title": "ACS 2025 1-year, B19013 Median household income",
        "url": "https://www2.census.gov/programs-surveys/acs/summary_file/2025/table-based-SF/data/1YRData/acsdt1y2025-b19013.dat",
    },
    "SARPP.zip": {
        "id": "bea_sarpp_2025",
        "title": "BEA Regional Price Parities by state (SARPP), 2025",
        "url": "https://apps.bea.gov/regional/zip/SARPP.zip",
    },
}

# FIPS of the 50 states and DC (USPS code, name).
STATES = {
    "01": ("AL", "Alabama"),
    "02": ("AK", "Alaska"),
    "04": ("AZ", "Arizona"),
    "05": ("AR", "Arkansas"),
    "06": ("CA", "California"),
    "08": ("CO", "Colorado"),
    "09": ("CT", "Connecticut"),
    "10": ("DE", "Delaware"),
    "11": ("DC", "District of Columbia"),
    "12": ("FL", "Florida"),
    "13": ("GA", "Georgia"),
    "15": ("HI", "Hawaii"),
    "16": ("ID", "Idaho"),
    "17": ("IL", "Illinois"),
    "18": ("IN", "Indiana"),
    "19": ("IA", "Iowa"),
    "20": ("KS", "Kansas"),
    "21": ("KY", "Kentucky"),
    "22": ("LA", "Louisiana"),
    "23": ("ME", "Maine"),
    "24": ("MD", "Maryland"),
    "25": ("MA", "Massachusetts"),
    "26": ("MI", "Michigan"),
    "27": ("MN", "Minnesota"),
    "28": ("MS", "Mississippi"),
    "29": ("MO", "Missouri"),
    "30": ("MT", "Montana"),
    "31": ("NE", "Nebraska"),
    "32": ("NV", "Nevada"),
    "33": ("NH", "New Hampshire"),
    "34": ("NJ", "New Jersey"),
    "35": ("NM", "New Mexico"),
    "36": ("NY", "New York"),
    "37": ("NC", "North Carolina"),
    "38": ("ND", "North Dakota"),
    "39": ("OH", "Ohio"),
    "40": ("OK", "Oklahoma"),
    "41": ("OR", "Oregon"),
    "42": ("PA", "Pennsylvania"),
    "44": ("RI", "Rhode Island"),
    "45": ("SC", "South Carolina"),
    "46": ("SD", "South Dakota"),
    "47": ("TN", "Tennessee"),
    "48": ("TX", "Texas"),
    "49": ("UT", "Utah"),
    "50": ("VT", "Vermont"),
    "51": ("VA", "Virginia"),
    "53": ("WA", "Washington"),
    "54": ("WV", "West Virginia"),
    "55": ("WI", "Wisconsin"),
    "56": ("WY", "Wyoming"),
}
RPP_LINES = {"1": "all", "2": "goods", "3": "housing", "4": "utilities", "5": "other"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def acs_rows(path: Path) -> dict:
    rows = {}
    with path.open() as f:
        head = f.readline().strip().split("|")
        for line in f:
            parts = line.strip().split("|")
            geo = parts[0]
            if geo == "0100000US" or geo.startswith("0400000US"):
                rows[geo] = dict(zip(head, parts))
    return rows


def positive_int(text: str, what: str) -> int:
    value = int(text)
    if value <= 0:
        raise SystemExit(f"{what}: {value} is not a positive number")
    return value


def rpp_table(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        name = next(
            n
            for n in z.namelist()
            if n.startswith("SARPP_STATE_") and n.endswith(".csv")
        )
        text = z.read(name).decode("utf-8", errors="replace")
    out: dict = {}
    for row in csv.reader(io.StringIO(text)):
        if len(row) < 10 or not row[0].strip().strip('"').isdigit():
            continue
        fips5 = row[0].strip().strip('"')
        line = row[4].strip()
        if line not in RPP_LINES:
            continue
        value = row[-1].strip()
        out.setdefault(fips5[:2], {})[RPP_LINES[line]] = float(value)
    return out


def build(src: Path) -> dict:
    files = {name: src / name for name in SOURCES}
    for name, path in files.items():
        if not path.exists():
            raise SystemExit(f"missing source file {path}")
    b80 = acs_rows(files["acsdt1y2025-b19080.dat"])
    b13 = acs_rows(files["acsdt1y2025-b19013.dat"])
    rpp = rpp_table(files["SARPP.zip"])
    areas = {}
    for fips, (usps, name) in sorted(STATES.items()):
        geo = "0400000US" + fips
        r, m = b80[geo], b13[geo]
        cut = [
            positive_int(r[f"B19080_E00{i}"], f"{usps} P{i * 20}") for i in range(1, 5)
        ]
        moe = [
            positive_int(r[f"B19080_M00{i}"], f"{usps} P{i * 20} MOE")
            for i in range(1, 5)
        ]
        if any(a >= b for a, b in zip(cut, cut[1:])):
            raise SystemExit(f"{usps}: cut-offs do not rise: {cut}")
        prices = rpp.get(fips)
        if not prices or set(prices) != set(RPP_LINES.values()):
            raise SystemExit(f"{usps}: RPP lines missing: {prices}")
        areas[f"US-{usps}"] = {
            "fips": fips,
            "name": name,
            "quintile_upper_limits": cut,
            "quintile_upper_limits_moe90": moe,
            "median": positive_int(m["B19013_E001"], f"{usps} median"),
            "median_moe90": positive_int(m["B19013_M001"], f"{usps} median MOE"),
            "rpp": prices,
        }
    if len(areas) != 51:
        raise SystemExit(f"expected 51 areas, got {len(areas)}")
    nat = b80["0100000US"]
    national = {
        "quintile_upper_limits": [int(nat[f"B19080_E00{i}"]) for i in range(1, 5)],
        "quintile_upper_limits_moe90": [
            int(nat[f"B19080_M00{i}"]) for i in range(1, 5)
        ],
        "median": int(b13["0100000US"]["B19013_E001"]),
        "median_moe90": int(b13["0100000US"]["B19013_M001"]),
    }
    return {
        "dataset": "mita_us_reference",
        "version": "2025.1",
        "income_year": 2025,
        "income_definition": (
            "Household income in the past 12 months, before taxes, in 2025 "
            "inflation-adjusted dollars (ACS); quintile upper limits are inclusive"
        ),
        "price_year": 2025,
        "sources": [
            dict(SOURCES[name], sha256=sha256(path)) for name, path in files.items()
        ],
        "national": national,
        "areas": areas,
    }


def canonical(doc: dict) -> bytes:
    return json.dumps(doc, sort_keys=True, separators=(",", ":")).encode("utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("src", type=Path)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    doc = build(args.src)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"wrote {args.out} ({len(doc['areas'])} areas)")
    print("content sha256:", hashlib.sha256(canonical(doc)).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())

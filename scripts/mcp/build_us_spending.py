"""Build MITA's US spending reference (2.12, owner briefs 2026-12-19 §2 and
2026-12-20 §4).

Reads saved FRED series pages (BLS Consumer Expenditure Surveys, republished
by the Federal Reserve Bank of St. Louis) and BLS's own 2025 workbook
``cu-income-quintiles-before-taxes-2025.xlsx`` (CE Table 1101), validates
every figure against both, and writes ``app/regional/data/
us_spending_2025.json`` with each input's series id or table row, page
title, observation year, value, URL and SHA-256. Prints the canonical content
SHA-256 that ``app/regional/us_spending.py`` pins.

What it holds, and why only this:

* BLS CE 2025 annual means per consumer unit (CU), for all CUs and for each
  fifth of CU income before taxes (FRED ``CXU<item>LB01<g>M``, g = 01 all,
  02..06 lowest..highest): food at home (FOODHOME), food away from home
  (FOODAWAY), apparel and services (APPAREL); persons per CU (980010) and
  mean income before taxes (INCBEFTX) for each group. Each equals the
  workbook's "Mean" row for the same item and column (checked).
* Gasoline and other fuels (GASFUEL), from the workbook only (FRED carries
  no 2025 series for it; ``CXUGASOIL`` is a retired item and never used):
  the "Mean" row under "Gasoline and other fuels", annual dollars per CU,
  households that bought none included.
* The CE income groups: BLS's own 2025 lower limits of the second to fifth
  quintile of income before taxes, $32,623 / $60,056 / $99,007 / $160,635
  (news release USDL-26-1619 of 29 Oct 2026, Technical Note, "Income
  Quintiles"; the workbook's "Lower limit" row says the same, checked). A
  limit is the lowest income of its group (inclusive). Before 2026-12-20
  MITA used the Census ACS national household fifths as a stand-in, which put
  $63,000 in the second group instead of BLS's third. Every group's mean
  income lies inside its limits (checked).

Fetching (the pages are untrusted input; run this script with ``python -I``)::

    for item in FOODHOME FOODAWAY APPAREL 980010 INCBEFTX; do
      for g in 01 02 03 04 05 06; do
        curl -sS -o "CXU${item}LB01${g}M.html" \\
          "https://fred.stlouisfed.org/series/CXU${item}LB01${g}M"; sleep 1
      done
    done
    # BLS may refuse scripted requests; a browser download is the same file
    https://www.bls.gov/cex/tables/calendar-year/mean-item-share-average-standard-error/cu-income-quintiles-before-taxes-2025.xlsx

Usage::

    python -I scripts/mcp/build_us_spending.py <pages_dir> <cu-income-quintiles-before-taxes-2025.xlsx>
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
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

RELEASE_URL = "https://www.bls.gov/news.release/archives/cesan_10292026.htm"
RELEASE_QUOTE = (
    "the lower income bounds were $32,623 for the second quintile, $60,056 for "
    "the third quintile, $99,007 for the fourth quintile, and $160,635 for the "
    "highest quintile."
)
# BLS's published lower limits of quintiles 2..5 (the release above); the
# workbook's "Lower limit" row must say the same
RELEASE_LOWER_LIMITS = [32623, 60056, 99007, 160635]
WORKBOOK_URL = (
    "https://www.bls.gov/cex/tables/calendar-year/mean-item-share-average-"
    "standard-error/cu-income-quintiles-before-taxes-2025.xlsx"
)
WORKBOOK_SHEET = "Table 1101"
WORKBOOK_COLUMNS = [
    "All consumer units",
    "Lowest 20 percent",
    "Second 20 percent",
    "Third 20 percent",
    "Fourth 20 percent",
    "Highest 20 percent",
]
# MITA's item code -> the workbook's row label (exact)
WORKBOOK_ITEMS = {
    "FOODHOME": "Food at home",
    "FOODAWAY": "Food away from home",
    "APPAREL": "Apparel and services",
    "GASFUEL": "Gasoline and other fuels",
}
XLSX = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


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


def _cells(row) -> dict:
    return {re.sub(r"\d+", "", c.get("r", "")): c for c in row.findall(f"{XLSX}c")}


def read_workbook(path: Path) -> dict:
    """The workbook's sheet as ``{row number: [A, B, ..., G]}`` (strings),
    with its SHA-256. Stdlib only: the file is untrusted input."""
    if not path.is_file():
        fail(f"workbook missing ({path.name})")
    raw = path.read_bytes()
    with zipfile.ZipFile(path) as z:
        shared = [
            "".join(t.text or "" for t in si.iter(f"{XLSX}t"))
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(f"{XLSX}si")
        ]
        names = [
            s.get("name")
            for s in ET.fromstring(z.read("xl/workbook.xml")).iter(f"{XLSX}sheet")
        ]
        if names != [WORKBOOK_SHEET]:
            fail(f"workbook sheets {names}, expected [{WORKBOOK_SHEET!r}]")
        sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    rows = {}
    for row in sheet.iter(f"{XLSX}row"):
        cells = _cells(row)
        values = []
        for col in "ABCDEFG":
            cell = cells.get(col)
            value = cell.find(f"{XLSX}v") if cell is not None else None
            text = value.text if value is not None and value.text else ""
            if cell is not None and cell.get("t") == "s" and text:
                text = shared[int(text)]
            values.append(" ".join(text.split()))
        rows[int(row.get("r"))] = values
    return {"rows": rows, "sha256": hashlib.sha256(raw).hexdigest()}


def _numbers(cells, what: str) -> list:
    try:
        return [float(v) for v in cells[1:7]]
    except ValueError:
        fail(f"workbook: {what} is not six numbers: {cells}")


def workbook_figures(book: dict) -> dict:
    """Validate the workbook's title, columns, lower limits and the items
    MITA reads; return ``{"items": {code: [6 means]}, "persons": [...],
    "income": [...], "lower_limits": [...]}`` in the columns' order (all,
    then lowest..highest)."""
    rows = book["rows"]
    order = sorted(rows)
    title = rows[order[0]][0]
    if not (
        title.startswith("Table 1101.")
        and "Quintiles of income before taxes" in title
        and "Consumer Expenditure Surveys, 2025" in title
    ):
        fail(f"workbook title {title!r}")
    header = next((rows[r] for r in order if rows[r][0] == "Item"), None)
    if header is None or header[1:7] != WORKBOOK_COLUMNS:
        fail(f"workbook columns {header}")

    def labelled_rows(label: str) -> list:
        found = [r for r in order if rows[r][0] == label]
        if not found:
            fail(f"workbook: no row labelled {label!r}")
        return found

    def labelled(label: str) -> int:
        found = labelled_rows(label)
        if len(found) != 1:
            fail(f"workbook: {len(found)} rows labelled {label!r}")
        return found[0]

    def mean_after(label: str, *, repeated: bool = False) -> list:
        """The Mean row under the item; an item the sheet lists twice
        (income before taxes: under the characteristics and the income
        sources) must have the same means in both places."""
        means = []
        for at in labelled_rows(label) if repeated else [labelled(label)]:
            following = [r for r in order if r > at]
            if not following or rows[following[0]][0] != "Mean":
                fail(f"workbook: no Mean row under {label!r} (row {at})")
            means.append(_numbers(rows[following[0]], f"the Mean of {label!r}"))
        if any(m != means[0] for m in means):
            fail(f"workbook: the rows labelled {label!r} differ: {means}")
        return means[0]

    limits_row = rows[labelled("Lower limit")]
    if limits_row[1:3] != ["n.a.", "n.a."]:
        fail(f"workbook: lower limit of all CUs / the lowest fifth {limits_row[1:3]}")
    limits = [int(float(v)) for v in limits_row[3:7]]
    if limits != RELEASE_LOWER_LIMITS:
        fail(f"workbook lower limits {limits} != the release's {RELEASE_LOWER_LIMITS}")
    return {
        "items": {code: mean_after(label) for code, label in WORKBOOK_ITEMS.items()},
        "persons": _numbers(rows[labelled("People")], "People"),
        "income": mean_after("Income before taxes", repeated=True),
        "lower_limits": limits,
    }


def canonical(data: dict) -> str:
    content = {k: v for k, v in data.items() if k != "retrieved"}
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def build(pages: Path, workbook: Path) -> dict:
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
    book = read_workbook(workbook)
    table = workbook_figures(book)
    # FRED and the workbook are the same survey: every figure MITA reads
    # from FRED must equal the workbook's, column by column
    for code in ITEMS:
        fred = [groups[str(g)]["items"][code] for g in range(6)]
        if [float(v) for v in fred] != table["items"][code]:
            fail(f"{code}: FRED {fred} != workbook {table['items'][code]}")
    if [float(groups[str(g)]["persons"]) for g in range(6)] != table["persons"]:
        fail("persons per consumer unit: FRED and the workbook differ")
    if [float(groups[str(g)]["income_before_taxes"]) for g in range(6)] != table[
        "income"
    ]:
        fail("mean income before taxes: FRED and the workbook differ")
    for g in range(6):
        value = table["items"]["GASFUEL"][g]
        if not value > 0:
            fail(f"GASFUEL column {g} is not positive: {value}")
        groups[str(g)]["items"]["GASFUEL"] = int(value)
    limits = table["lower_limits"]
    # Each CE group's mean income lies inside its own limits (a limit is the
    # lowest income of its group).
    bounds = [0] + limits + [float("inf")]
    for g in range(1, 6):
        mean = groups[str(g)]["income_before_taxes"]
        if not bounds[g - 1] <= mean < bounds[g]:
            fail(
                f"CE group {g}'s mean income {mean} is outside its limits "
                f"[{bounds[g - 1]}, {bounds[g]})"
            )
    for g in range(1, 5):
        a, b = groups[str(g)], groups[str(g + 1)]
        if not a["income_before_taxes"] < b["income_before_taxes"]:
            fail(f"CE mean incomes do not rise at group {g}")
    data = {
        "dataset": "mita_us_spending",
        "version": "2025.2",
        "survey_year": SURVEY_YEAR,
        "unit": "USD per consumer unit per year (annual mean, including non-buyers)",
        "groups": groups,
        "ce_income_groups": {
            "lower_limits": limits,
            "rule": (
                "BLS CE 2025 quintiles of income before taxes: a limit is the "
                "lowest income of its group (inclusive); group = 1 + the "
                "number of limits at or below the income"
            ),
            "release": RELEASE_URL,
            "release_section": "Technical Note, Income Quintiles",
            "release_quote": RELEASE_QUOTE,
            "workbook_row": "Lower limit",
        },
        "item_sources": {
            "FOODHOME": "fred",
            "FOODAWAY": "fred",
            "APPAREL": "fred",
            "GASFUEL": "bls_cex_2025_table_1101",
        },
        "not_available": {
            "children_by_group": (
                "Household size is scaled by persons per consumer unit only "
                "(square-root scale); ages are not used."
            ),
        },
        "sources": sorted(series, key=lambda s: s["id"])
        + [
            {
                "id": "bls_cex_2025_table_1101",
                "title": (
                    "Table 1101. Quintiles of income before taxes: Annual "
                    "expenditure means, shares, standard errors, and relative "
                    "standard errors, Consumer Expenditure Surveys, 2025"
                ),
                "url": WORKBOOK_URL,
                "sha256": book["sha256"],
                "sheet": WORKBOOK_SHEET,
                "rows": {
                    **{code: label for code, label in WORKBOOK_ITEMS.items()},
                    "lower_limits": "Lower limit",
                    "persons": "People",
                    "income": "Income before taxes",
                },
                "columns": WORKBOOK_COLUMNS,
            },
            {
                "id": "bls_cesan_2025",
                "title": "Consumer Expenditures--2025 (USDL-26-1619)",
                "url": RELEASE_URL,
            },
        ],
        "retrieved": date.today().isoformat(),
    }
    return data


def main(argv) -> None:
    if len(argv) != 3:
        fail(
            "usage: build_us_spending.py <pages_dir> "
            "<cu-income-quintiles-before-taxes-2025.xlsx>"
        )
    data = build(Path(argv[1]), Path(argv[2]))
    OUT.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}")
    print(f"content sha256 {canonical(data)}")


if __name__ == "__main__":
    main(sys.argv)

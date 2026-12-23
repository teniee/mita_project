"""The calendar component, rendered: what a date's cell actually shows.

Two briefs, one rule. 2026-11-11 (test L): with a category filter the v3
component drew a flexible budget's stored daily share on every date
(Restaurants 3.33 / 3.34, Groceries 10.67, Car maintenance 6.67), and the
exported image did the same for every date ahead. 2026-11-13 (MCP 2.11.0,
component v5): the fix of 2.10.0 left the calendar almost empty for
flexible spending, and a phone drew a €1.50 coffee as "2". So a date shows
two layers, never merged (docs/chatgpt-app/calendar-guidance-layer.md):

* activity — what was recorded on it and what is scheduled for it (planned
  purchases, bills): the cell's amount, every cent of it;
* the average left per day — on today and the dates ahead: MITA's
  ``summary.flexible_per_day`` for all categories, a flexible budget's own
  ``left_per_day`` under its filter. A pill of its own marked "≈", in words
  in the date's label; never the amount, never in a total; said to be an
  average, never a recommendation (owner brief 2026-11-16: MITA has no
  method that personalizes a daily figure); the user can hide it.

``test_flexible_envelopes_calendar.py`` and ``test_calendar_guidance_layer.py``
prove what MITA sends; this proves what the component DRAWS from it. The
real component runs in an iframe sandboxed with ``allow-scripts`` only under
the MCP Apps restrictive CSP — the host page of
``scripts/mcp/calendar_widget_review.py`` — and is fed real tool results:
every ``tools/call`` it makes goes to MITA's real tools, in process, on the
test's own PostgreSQL transaction. Phone (WebKit, 390 and 320 px) and desktop
(Chromium), light and dark; the exported image is checked through what it
draws (every ``fillText``), not by pixels.

Dependencies: ``requirements-mcp-render.txt`` (playwright 1.50.0, Pillow) and
``playwright install chromium webkit``. MCP CI installs them and sets
``MITA_RENDERING_REQUIRED=1``, which turns a missing dependency into a
failure instead of a skip. ``MITA_CALENDAR_SHOTS`` = a directory keeps
screenshots (``docs/chatgpt-app/review/calendar-v9/``); ``MITA_AXE`` = an
``axe.min.js`` (axe-core 4.10) adds WCAG 2.2 AA checks; ``MITA_SETTLE_SCALE``
stretches the harness's fixed waits on a slow machine.

Component v9 (2.13, owner brief 2026-12-22, §4) moved things, and the checks
moved with them: the inline card draws the month before the suggestions; its
small cells hold marks, so an amount is read in the date's label and in its
day (``said_on``); two suggestions show and the rest is behind "View all"
(``view_all``); the Periods list is in the open calendar only; a date ahead
has a plain outline, no dashes. What each check asserts did not change.
"""

from __future__ import annotations

import asyncio
import importlib.util
import io
import os
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Dict, List, Optional

import pytest

if os.environ.get("MITA_RENDERING_REQUIRED") != "1":
    pytest.importorskip(
        "playwright.sync_api",
        reason="needs requirements-mcp-render.txt (+ `playwright install chromium webkit`)",
    )
    pytest.importorskip("PIL", reason="needs requirements-mcp-render.txt (Pillow)")

from PIL import Image  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from app.mcp.ui import calendar_html  # noqa: E402
from tests_mcp.test_flexible_envelopes_calendar import (  # noqa: E402
    CAR,
    COFFEE,
    COFFEE_DAILY,
    FUN,
    GROCERIES,
    RESTAURANTS,
    call,
    key,
    noon,
    november,
)

D = Decimal
ROOT = Path(__file__).resolve().parents[1]
SHOTS = os.environ.get("MITA_CALENDAR_SHOTS")
AXE = os.environ.get("MITA_AXE")
AXE_RUN = """async () => {
  const r = await axe.run(document, {runOnly: {type: 'tag',
    values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}});
  return r.violations.map(v => v.id + ' (' + v.impact + '): ' +
    v.nodes.slice(0, 3).map(n => n.target.join(' ')).join(' | '));
}"""
# What 2.9.0 drew on the dates of the four flexible budgets.
DAILY_SHARE = re.compile(r"\b(10\.6[67]|6\.6[67]|3\.3[34])\b")
PHONE = {"width": 390, "height": 844}
NARROW = {"width": 320, "height": 640}
DESKTOP = {"width": 1280, "height": 900}
GUIDE_INK = "#3d44b0"  # the image's guide colour (canvas reports lowercase hex)
SCHEDULED_INK = "#55544f"  # the image's colour for what is scheduled ahead
ROUNDED_NOTE = "Amounts of 100 or more are shown without cents"
# Since component v7 (owner brief 2026-12-09) the daily average is OFF until
# the user turns it on; a host restores that choice from its widget state, so
# a scenario about the average layer opens with it on, as the user left it.
GUIDE_ON = (
    "window.openai = {widgetState: {privateContent: {guide: true}},"
    " setWidgetState: function (s) { (window.__saved = window.__saved"
    " || []).push(s); }};"
)
# How a date's label says the average left per day (never as advice).
ALL_LABEL = (
    "average left per day for your flexible budgets about €{v}, what is left "
    "divided by the days left, not a plan or a recommendation"
)


def _harness():
    spec = importlib.util.spec_from_file_location(
        "calendar_widget_review", ROOT / "scripts" / "mcp" / "calendar_widget_review.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class InProcessBridge:
    """What the harness's host page needs from an MCP session: ``call(tool,
    args)`` returning the ``tools/call`` result as JSON. The browser runs in
    a worker thread; each call runs MITA's real tool on the test's event
    loop, one at a time (the test's database connection is one session)."""

    def __init__(self, loop, m, token: str):
        self.loop, self.m, self.token = loop, m, token
        self.lock = asyncio.Lock()
        self.calls: List[str] = []

    async def _call(self, tool: str, arguments: dict):
        async with self.lock:
            return await self.m.call(self.token, tool, arguments)

    def call(self, tool: str, args: Optional[dict] = None) -> dict:
        self.calls.append(tool)
        result = asyncio.run_coroutine_threadsafe(
            self._call(tool, args or {}), self.loop
        ).result(60)
        return result.model_dump(mode="json", by_alias=True, exclude_none=True)


CELLS = """() => [...document.querySelectorAll('.grid .cell[data-date]')].map(c => {
  const amt = c.querySelector('.amt');
  const v = c.querySelector('.amt .v');
  const g = c.querySelector('.guide');
  return {day: Number(c.dataset.date.slice(-2)), text: amt ? amt.textContent.trim() : '',
          exact: v ? v.dataset.amount : null, label: c.getAttribute('aria-label'),
          over: c.classList.contains('over'), meter: !!c.querySelector('.meter'),
          guide: g ? g.dataset.guide : null, guideText: g ? g.textContent.trim() : null};
})"""
# A small cell: its number, one mark per thing the date holds, the "≈" pill
# when the user has it on — never an amount (v9). ``said`` is what is read out.
MINI = """() => [...document.querySelectorAll('.mini .mcell:not(.blank)')].map(c => {
  const g = c.querySelector('.guide');
  return {number: c.querySelector('b').textContent.trim(), said: c.getAttribute('aria-label'),
          marks: [...c.querySelectorAll('.mark')].map(m => m.className.replace(/^mark /, '')),
          text: c.textContent.trim(), guide: g ? g.textContent.trim() : '',
          value: g ? g.dataset.guide : null};
})"""
# A guide inside an amount, or an amount inside a guide: the layers merged.
MERGED = """() => document.querySelectorAll(
  '.guide [data-amount], .guide .v, .amt .guide, .mk .guide, .v .guide').length"""
# Every text the exported image draws, with where and in which colour.
RECORD_FILLS = """() => {
  window.__fills = [];
  const fill = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function (t, x, y) {
    window.__fills.push({t: String(t), x: x, y: y, ink: String(this.fillStyle)});
    return fill.apply(this, arguments);
  };
}"""


def cells(host) -> Dict[int, dict]:
    return {c["day"]: c for c in host.frame.evaluate(CELLS)}


def shown(host) -> Dict[int, str]:
    """``{day: the exact amount in its cell}`` for the cells that hold one."""
    return {
        day: c["exact"] for day, c in cells(host).items() if c["text"] and c["exact"]
    }


def guides(host) -> Dict[int, str]:
    """``{day: MITA's guide figure}`` for the cells that show the average left per day."""
    return {day: c["guide"] for day, c in cells(host).items() if c["guide"] is not None}


def from_day(first: int, value: str, last: int = 30) -> Dict[int, str]:
    return {day: value for day in range(first, last + 1)}


def text_of(host, selector: str) -> str:
    return host.frame.evaluate(
        "(s) => { const n = document.querySelector(s); return n ? n.innerText : ''; }",
        selector,
    )


def unfolded(host, selector: str) -> str:
    """A block's text with its folded lists opened, by the clicks a person
    makes: what a closed list holds is not on the screen (nor in innerText)."""
    for fold in host.frame.query_selector_all(
        f"{selector} details:not([open]) > summary"
    ):
        fold.click()
    host.settle(100)
    return text_of(host, selector)


def page_text(host) -> str:
    return host.frame.evaluate("() => document.body.innerText")


def view_all(host) -> None:
    """Everything MITA suggests, as the inline card keeps it behind "View
    all": a picked date is closed first (its day takes that place)."""
    back = host.frame.query_selector("#show-suggestions")
    if back is not None:
        back.click()
        host.settle(200)
    more = host.frame.query_selector("#view-all[aria-expanded=false]")
    if more is not None:
        more.click()
        host.settle(200)


def said_on(mini: List[dict], expected: Dict[int, str]) -> None:
    """The small cells hold no amount: each date's figure is in its label, to
    the cent, and the visible cell is its number (and the average's pill)."""
    for day, words in expected.items():
        assert words in mini[day - 1]["said"], (day, mini[day - 1])
    for number, cell in enumerate(mini, 1):
        assert cell["text"] == f"{number}{cell['guide']}", cell


def set_filter(host, label: Optional[str]) -> None:
    if label is None:
        host.frame.click("#filter-all")
    else:
        more = host.frame.query_selector("#filter-more[aria-expanded=false]")
        if more is not None:
            more.click()
        host.frame.click(f'.filters .fchip:has-text("{label}")')
    host.settle(250)


def switch_guide(host, on: bool) -> None:
    toggle = host.frame.query_selector("#guide-toggle")
    assert toggle is not None, "no daily average switch"
    if (toggle.get_attribute("aria-checked") == "true") != on:
        toggle.click()
        host.settle(250)
    assert host.frame.get_attribute("#guide-toggle", "aria-checked") == (
        "true" if on else "false"
    )


# What the user sees once the screen is still: nothing loading (opening a
# date fetches the month's expenses and draws again) and every finite
# animation finished (``.enter`` fades content in from opacity 0). Without
# it axe could measure a frame mid-fade — the nondeterministic contrast
# failure of one CI run (2026-12-01) and of a run on 2026-12-20.
STILL = """async () => {
  for (let i = 0; i < 50 && document.querySelector('[aria-busy="true"]'); i++) {
    await new Promise(r => setTimeout(r, 100));
  }
  const finite = document.getAnimations().filter(
    a => a.effect && a.effect.getComputedTiming().endTime !== Infinity);
  await Promise.all(finite.map(a => a.finished.catch(() => null)));
  return true;
}"""


def accessible(host, where: str) -> None:
    """No WCAG 2.2 AA violation in what is on screen (when MITA_AXE is set),
    measured once the screen is still (``STILL``)."""
    if not AXE:
        return
    host.frame.evaluate(STILL)
    host.frame.add_script_tag(content=Path(AXE).read_text())
    violations = host.frame.evaluate(AXE_RUN)
    assert not violations, (where, violations)


def wait_title(host, month: str) -> None:
    """Until the component shows that month (the frame's CSP forbids the
    string evaluation ``wait_for_function`` uses, so poll)."""
    for _ in range(100):
        title = host.frame.evaluate(
            "() => (document.querySelector('.fhead .title') || {}).textContent || ''"
        )
        if month in title:
            return
        host.page.wait_for_timeout(100)
    raise AssertionError(f"the calendar never showed {month}")


def keep(host, name: str, *, full: bool = False) -> None:
    if not SHOTS:
        return
    out = Path(SHOTS)
    out.mkdir(parents=True, exist_ok=True)
    if full:
        host.frame_shot(out, name)
    else:
        host.shot(out, name, full=True)


def export(host) -> List[dict]:
    """Save as PNG; returns every text the image drew."""
    host.frame.evaluate(RECORD_FILLS)
    before = len(host.downloads)
    host.frame.click("#export")
    for _ in range(60):
        if len(host.downloads) > before:
            break
        host.settle(100)
    assert len(host.downloads) == before + 1, "no image was delivered"
    image = Image.open(io.BytesIO(host.downloads[-1]))
    assert image.format == "PNG" and image.width == 1080 and image.height > 900
    return host.frame.evaluate("() => window.__fills")


def no_console_error(host) -> None:
    assert not [m for m in host.console if "error" in m.lower()], host.console


def amount_at(text: str, exact: str) -> bool:
    """A phone cell's amount: the exact figure ("271.50", "40" for 40.00), or —
    only for 100 or more, when it cannot fit — whole units."""
    value = D(exact)
    whole = f"{int(value.quantize(D('1'), ROUND_HALF_UP)):,}"
    exact_text = f"{value:,.2f}".removesuffix(".00")
    return text == exact_text or (value >= 100 and text == whole)


def calc_rows(host) -> Dict[str, str]:
    """The rows of "How is this worked out?", ``{label: value}``."""
    rows = host.frame.evaluate(
        "() => [...document.querySelectorAll('#calc > div')].map("
        "d => [...d.children].map(s => s.textContent.trim()))"
    )
    return {label: value for label, value in rows}


# The coffee month read out: what was spent and what is planned, to the cent.
COFFEE_SAID = {
    3: "spent €1.50",
    4: "spent €1.50",
    10: "spent €40.00",
    13: "planned €1.50",
    15: "planned €271.50",
    20: "planned €1.50",
    25: "planned €71.50",
}


def _review_with_coffee(harness, bridge, result: dict) -> None:
    """12 Nov. Coffee every day (stated), 40.00 at a restaurant on the 10th,
    two coffees, the two loans ahead; Groceries, Car maintenance,
    Entertainment and Restaurants are flexible budgets.

    The guide, by hand: 19 days from the 12th to the 30th, today included —
    Restaurants 60.00 / 19 = 3.16, Groceries 320 / 19 = 16.84, Car maintenance
    200 / 19 = 10.53, Entertainment 100 / 19 = 5.26; together 35.79 (680.00
    left). The safe average a day is 722.00 / 18 = 40.11 (1,605 planned − 43
    spent − 500 savings − 340 held for the loans, ÷ the 18 days after
    today): more, so the guide is the envelopes' own sum."""
    month = result["_meta"]["mita/calendar"]["month"]
    summary = month["summary"]
    assert summary["flexible_per_day"] == "35.79"
    assert summary["flexible_left"] == "680.00"
    assert summary["average_per_day"] == "40.11"
    assert summary["flexible_per_day_capped"] is False
    per_line = {c["category"]: c for c in month["categories"]}
    assert {
        code: per_line[code]["left_per_day"]
        for code in (RESTAURANTS, GROCERIES, CAR, FUN)
    } == {RESTAURANTS: "3.16", GROCERIES: "16.84", CAR: "10.53", FUN: "5.26"}
    assert per_line[COFFEE]["spending_type"] == "planned"
    widget = calendar_html()
    with sync_playwright() as p:
        chromium = p.chromium.launch()
        webkit = p.webkit.launch()
        try:
            # --- v7: by default the daily average is OFF --------------------
            # No "≈" on any date, inline or fullscreen, and no average in the
            # summary; the money available leads; the switch reads Off.
            host = harness.HostPage(
                chromium, bridge, widget, result, {}, viewport=DESKTOP, theme="light"
            )
            host.wait_for(".inline")
            host.settle(300)
            assert [c["guide"] for c in host.frame.evaluate(MINI)] == [""] * 30
            assert host.frame.query_selector("#mini-guide-note") is None
            assert host.frame.query_selector("#flex-guidance") is None
            assert host.frame.query_selector("#hero-average") is None
            assert text_of(host, "#money-available") == "€722.00"
            host.frame.click("#open-full")
            host.wait_for(".full")
            host.settle(400)
            assert guides(host) == {}
            assert host.frame.get_attribute("#guide-toggle", "aria-checked") == "false"
            assert host.frame.query_selector("#flex-note") is None
            assert text_of(host, "#money-available") == "€722.00"
            host.frame.click("#day-2026-11-15")
            host.settle(250)
            assert host.frame.query_selector("#day-guide") is None
            budgets = unfolded(host, "#flex-budgets")
            assert "€320.00 left of €320.00 this month" in budgets  # Groceries
            assert "a day" not in budgets
            visible = page_text(host).lower()
            assert "≈" not in visible
            host.close()

            # --- desktop, inline then fullscreen, light; the layer ON -------
            host = harness.HostPage(
                chromium,
                bridge,
                widget,
                result,
                {},
                viewport=DESKTOP,
                theme="light",
                init_script=GUIDE_ON,
            )
            host.wait_for(".inline")
            mini = host.frame.evaluate(MINI)
            assert len(mini) == 30
            # the inline card shows the guide too, from today, labelled
            assert [c["value"] for c in mini] == [None] * 11 + ["35.79"] * 19
            assert all(c["guide"] == "≈35.79" for c in mini[11:])
            assert "Average left per day in your flexible budgets" in text_of(
                host, "#mini-guide-note"
            )
            host.frame.click("#open-full")
            host.wait_for(".full")
            host.settle(400)

            # All categories, ACTIVITY: spent so far, scheduled ahead — the
            # coffee the user said they buy every day, and the two loans on
            # their dates. (A begun date whose planned coffee was not
            # recorded shows 0.)
            everything = shown(host)
            assert everything == {
                **{day: "0" for day in (1, 2, 5, 6, 7, 8, 9, 11, 12)},
                3: "1.50",
                4: "1.50",
                10: "40.00",
                **{day: "1.50" for day in range(13, 31)},
                15: "271.50",
                25: "71.50",
            }
            # GUIDANCE: one aggregate on today and every date ahead, apart.
            assert guides(host) == from_day(12, "35.79")
            assert host.frame.evaluate(MERGED) == 0
            found = cells(host)
            assert all(found[d]["guideText"] == "≈35.79" for d in range(12, 31))
            assert ALL_LABEL.format(v="35.79") in found[15]["label"]
            assert "average left per day" not in found[10]["label"]  # past: history
            # labelled where it is drawn
            caption = text_of(host, "#grid-caption")
            assert (
                "≈ marks the average left per day from today: an average of what is "
                "left, not a plan." in caption
            )
            assert "Average left per day: not a plan or a recommendation" in text_of(
                host, ".legend"
            )
            # an average is never presented as advice (owner brief 2026-11-16)
            visible = page_text(host).lower()
            assert "guidance" not in visible and "daily guide" not in visible
            assert "recommended" not in visible
            note = text_of(host, "#flex-note")
            assert "Flexible budgets are monthly limits with no purchase dates" in note
            assert (
                "Average left per day in your flexible budgets: €680.00 left ÷ 19 "
                "days (today included) ≈ €35.79 a day." in note
            )
            guidance = text_of(host, "#flex-guidance")
            assert "Flexible budgets (monthly limits, no dates)" in guidance
            assert "≈ €35.79 a day on average" in guidance
            assert "an average, not a recommendation or a daily limit" in guidance
            # never in a scheduled total: the tile counts the dates ahead's
            # planned purchases and bills only (18 × 1.50 + 270 + 70)
            assert summary["scheduled_after_today"] == "367.00"
            tiles = page_text(host)
            assert "Scheduled on the days left" in tiles and "€367.00" in tiles
            assert "€1,011.22" not in tiles  # 367.00 + 18 × 35.79
            keep(host, "desktop-all-categories", full=True)

            # How it is worked out: both daily figures, both divisors named.
            host.frame.click("#calc-toggle")
            host.settle(200)
            assert calc_rows(host) == {
                "Plan": "€1,605.00",
                "− Spent": "€43.00",
                "− Protected savings": "€500.00",
                "− Held for bills": "€340.00",
                "= Left to spend": "€722.00",
                "÷ Days after today": "18",
                "= On average a day": "€40.11",
                "Flexible budgets left": "€680.00",
                "÷ Days left, today included": "19",
                "= Average left per day": "≈ €35.79",
            }
            assert "never part of a date’s amount" in text_of(host, "#calc-guide")
            host.frame.click("#calc-toggle")
            host.settle(150)

            # Each flexible budget, filtered: only what was really spent is
            # an amount (2.9.0 drew 3.33 / 3.34, 10.67 and 6.67 on all of
            # them); its own average left per day is on today and every date ahead.
            per_filter = {}
            for label, code, spent in (
                ("Restaurants", RESTAURANTS, {10: "40.00"}),
                ("Groceries", GROCERIES, {}),
                ("Car maintenance", CAR, {}),
                ("Entertainment", FUN, {}),
            ):
                set_filter(host, label)
                found = cells(host)
                per_filter[code] = shown(host)
                assert per_filter[code] == spent, label
                assert guides(host) == from_day(12, per_line[code]["left_per_day"])
                assert host.frame.evaluate(MERGED) == 0
                assert not DAILY_SHARE.search(
                    " ".join(c["text"] for c in found.values())
                ), label
                assert all(not c["over"] and not c["meter"] for c in found.values())
                assert all(not DAILY_SHARE.search(c["label"]) for c in found.values())
                banner = text_of(host, "#filter-banner")
                assert "flexible budget" in banner and "no purchase dates" in banner
                assert f"≈ €{per_line[code]['left_per_day']} a day on average" in banner
                assert "all flexible budgets together" not in banner  # not capped
                flex_note = text_of(host, "#flex-note")
                assert f"{label} is a flexible budget" in flex_note
                assert f"Average left per day for {label}:" in flex_note
                if label == "Restaurants":
                    assert "spent €40.00 of €100.00 this month" in banner
                    assert "€60.00 left" in banner
                    assert (
                        "Average left per day for Restaurants: €60.00 left ÷ 19 days "
                        "(today included) = €3.16 a day." in flex_note
                    )
                    # a date ahead, read out: no amount, why, and the guide
                    assert "nothing is planned for this date" in found[20]["label"]
                    assert (
                        "average left per day for Restaurants about €3.16, what is left "
                        "divided by the days left, not a plan or a recommendation"
                        in found[20]["label"]
                    )
                    assert "spent €40.00 from its monthly budget" in found[10]["label"]
                    # a filter changes no scheduled event: the 15th still holds
                    # the loan and the coffee, and its guide is the line's
                    host.frame.click("#day-2026-11-15")
                    host.settle(300)
                    detail = text_of(host, "#day-detail")
                    assert "Scheduled for the date" in detail and "€271.50" in detail
                    day_guide = text_of(host, "#day-guide")
                    assert "≈ €3.16" in day_guide
                    assert "a day on average for Restaurants" in day_guide
                    assert "All your flexible budgets together: ≈ €35.79 a day." in (
                        day_guide
                    )
                    assert "not part of the €271.50 scheduled for this date" in (
                        day_guide
                    )
                    keep(host, "desktop-filter-restaurants", full=True)
                    accessible(host, "desktop, Restaurants filter")

            # The coffee: a stated daily purchase, on every date ahead — its
            # money is on its dates already, so it has no guide of its own.
            set_filter(host, "Coffee")
            per_filter[COFFEE] = shown(host)
            assert {d: a for d, a in per_filter[COFFEE].items() if d >= 13} == {
                day: "1.50" for day in range(13, 31)
            }
            assert per_filter[COFFEE][3] == per_filter[COFFEE][4] == "1.50"
            assert "flexible budget" not in text_of(host, "#filter-banner")
            assert guides(host) == {}
            keep(host, "desktop-filter-coffee", full=True)

            # The loans: on their due dates only, no guide.
            set_filter(host, "Car loan")
            per_filter["car loan"] = shown(host)
            assert per_filter["car loan"] == {15: "270.00"}
            assert guides(host) == {}
            set_filter(host, "Laptop loan")
            per_filter["laptop loan"] = shown(host)
            assert per_filter["laptop loan"] == {25: "70.00"}

            # J, drawn: the filters' dates add up to "All categories"; the
            # flexible budgets' guides add up to the aggregate (not capped).
            set_filter(host, None)
            for day, amount in everything.items():
                parts = sum(
                    (D(view[day]) for view in per_filter.values() if day in view),
                    D("0"),
                )
                assert parts == D(amount), day
            for view in per_filter.values():
                for day, amount in view.items():
                    if D(amount) > 0:
                        assert day in everything, day
            assert sum(
                D(per_line[c]["left_per_day"])
                for c in (RESTAURANTS, GROCERIES, CAR, FUN)
            ) == D(summary["flexible_per_day"])

            # A date ahead, selected: what is scheduled (activity), then the
            # average left per day, then the budgets as the month's.
            host.frame.click("#day-2026-11-20")
            host.settle(300)
            detail = text_of(host, "#day-detail")
            assert "PLANNED FOR THIS DATE" in detail.upper()
            assert "€1.50" in detail and "planned purchases and bills" in detail
            day_guide = text_of(host, "#day-guide")
            assert "≈ €35.79" in day_guide
            assert "a day on average in your flexible budgets" in day_guide
            assert "not a recommendation" in day_guide
            assert "not part of the €1.50 scheduled for this date" in day_guide
            assert "nothing is taken from your balance" in day_guide
            # v7: every everyday budget's remaining balance this month, the
            # same on every date — never an amount for this date
            budgets = unfolded(host, "#flex-budgets")
            assert "LEFT IN YOUR BUDGETS THIS MONTH" in budgets.upper()
            assert "€60.00 left of €100.00 this month" in budgets
            assert "≈ €3.16 a day" in budgets and "≈ €16.84 a day" in budgets
            assert "To spend on flexible budgets" not in detail
            assert not DAILY_SHARE.search(detail)
            # activity first, then the guidance
            upper = detail.upper()
            assert upper.index("PLANNED FOR THIS DATE") < upper.index(
                "AVERAGE LEFT PER DAY"
            )
            keep(host, "desktop-date-ahead", full=True)
            accessible(host, "desktop, a date ahead")

            # The loan's date: purchases + bills = what is scheduled; the
            # guide apart, never added (271.50 + 35.79 = 307.29 is nowhere).
            host.frame.click("#day-2026-11-15")
            host.settle(300)
            detail = text_of(host, "#day-detail")
            assert "Planned purchases" in detail and "Scheduled for the date" in detail
            assert "€271.50" in detail and "€270.00" in detail
            assert "Everyday plan" not in detail
            assert "not part of the €271.50 scheduled for this date" in text_of(
                host, "#day-guide"
            )
            assert "307.29" not in page_text(host)

            # The restaurant's date: the expense; nothing "left for the date";
            # a past date has no guide.
            host.frame.click("#day-2026-11-10")
            host.settle(600)
            detail = text_of(host, "#day-detail")
            assert "€40.00" in detail and "of €1.50 planned" in detail
            assert "Within what was planned and your monthly budgets" in detail
            assert "of the everyday plan left" not in detail
            assert "daily share" not in detail
            assert "from its monthly budget" in detail
            assert "Bistro" in detail  # the expense itself, from list_transactions
            assert host.frame.query_selector("#day-guide") is None
            keep(host, "desktop-date-spent", full=True)

            # What the model is told about the selection: no per-date share;
            # the guide, said to be guidance.
            context = " ".join(
                item["content"][0]["text"] for item in host.log()["context"][-1:]
            )
            assert "monthly limits on no date" in context
            assert "daily share" not in context
            assert (
                "The user turned on the daily average: the calendar shows the average left per day (about 35.79 EUR a day)"
                in context
            )
            assert "never part of a date's amount" in context

            # The image: the guide in its own pill beside, never inside, a
            # date's amount — every text it draws is recorded.
            fills = export(host)
            texts = [f["t"] for f in fills]
            guide_fills = [f for f in fills if f["t"] == "≈ 35.79"]
            assert len(guide_fills) == 19  # the 12th to the 30th
            assert {f["ink"].lower() for f in guide_fills} == {GUIDE_INK}
            ahead = [f for f in fills if f["ink"].lower() == SCHEDULED_INK]
            assert sorted(
                f["t"] for f in ahead if f["t"] in ("1.50", "71.50", "271.50")
            ) == (sorted(["1.50"] * 16 + ["71.50", "271.50"]))
            loan = next(f for f in fills if f["t"] == "271.50")
            assert any(
                abs(g["x"] - (loan["x"] + 4)) < 0.5 and 0 < g["y"] - loan["y"] < 40
                for g in guide_fills
            ), "the 15th has its own guide pill under its amount"
            for merged in ("307.29", "37.29", "107.29", "35.79 + "):
                assert not any(merged in t for t in texts), merged
            assert (
                "Average left per day: flexible budgets’ left ÷ days left — not a plan "
                "or a recommendation" in texts
            )
            if SHOTS:
                Path(SHOTS, "exported-month.png").write_bytes(host.downloads[-1])

            # The switch: activity alone, identical; the choice is said, and
            # the image follows it.
            switch_guide(host, False)
            assert guides(host) == {}
            assert shown(host) == everything
            # off is the default (v7): the caption no longer mentions it
            assert "≈" not in text_of(host, "#grid-caption")
            assert "Average left per day:" not in text_of(host, ".legend")
            host.frame.click("#day-2026-11-20")
            host.settle(300)
            assert host.frame.query_selector("#day-guide") is None
            assert "€60.00 left" in unfolded(host, "#flex-budgets")
            assert "≈" not in text_of(host, "#day-detail")
            context = host.log()["context"][-1]["content"][0]["text"]
            assert "The daily average is off (the default)" in context
            fills = export(host)
            assert not [f for f in fills if f["t"].startswith("≈")]
            assert "271.50" in [f["t"] for f in fills]
            keep(host, "desktop-guide-off", full=True)
            switch_guide(host, True)
            assert guides(host) == from_day(12, "35.79")

            # Month navigation: December has no plan (no guide); back again.
            host.frame.click("#next-month")
            wait_title(host, "December 2026")
            host.settle(300)
            assert "No saved plan for December 2026" in page_text(host)
            assert shown(host) == {} and guides(host) == {}
            assert host.frame.query_selector("#guide-toggle") is None
            host.frame.click("#prev-month")
            wait_title(host, "November 2026")
            host.settle(300)
            assert shown(host) == everything
            assert guides(host) == from_day(12, "35.79")
            no_console_error(host)
            host.close()

            # --- phone: inline and fullscreen, light and dark ---------------
            for theme in ("light", "dark"):
                host = harness.HostPage(
                    webkit,
                    bridge,
                    widget,
                    result,
                    {},
                    viewport=PHONE,
                    theme=theme,
                    mobile=True,
                    init_script=GUIDE_ON,
                )
                host.wait_for(".inline")
                host.settle(500)
                applied = host.frame.evaluate(
                    "() => document.documentElement.getAttribute('data-theme')"
                )
                assert applied == theme
                mini = host.frame.evaluate(MINI)
                assert len(mini) == 30
                # every cent on a phone: the coffee is 1.50, never "2"
                said_on(mini, COFFEE_SAID)
                # a mark per thing a date holds: what was spent (three
                # dates), the two loans, and nothing on the 1st but the
                # periods that start on it
                assert [n for n, c in enumerate(mini, 1) if "spent" in c["marks"]] == [
                    3,
                    4,
                    10,
                ]
                assert [n for n, c in enumerate(mini, 1) if "mbill" in c["marks"]] == [
                    15,
                    25,
                ]
                assert set(mini[0]["marks"]) <= {"mper"}, mini[0]
                # the guide: whole units on a phone ("about"), from today
                assert [c["guide"] for c in mini] == [""] * 11 + ["≈36"] * 19
                fit = host.frame.evaluate(harness.NARROW_FIT)
                assert fit["overflow"] <= 0 and not fit["cut"], fit
                keep(host, f"phone-inline-{theme}")
                # a date's day, in the card: the loan and the coffee, each
                # with its own exact figure, never one sum of both
                host.frame.click("#mday-2026-11-15")
                host.settle(250)
                picked = text_of(host, "#inline-day")
                assert "Car loan" in picked and "€270.00" in picked, picked
                assert "Coffee" in picked and "€1.50" in picked, picked
                assert "€271.50" not in picked, picked

                host.frame.click("#open-full")
                host.wait_for(".full")
                host.settle(500)
                found = cells(host)
                assert found[20]["text"] == "1.50" and found[3]["text"] == "1.50"
                assert amount_at(found[15]["text"], "271.50")
                assert found[25]["text"] == "71.50" and found[10]["text"] == "40"
                assert guides(host) == from_day(12, "35.79")
                assert found[20]["guideText"] == "≈36"
                set_filter(host, "Restaurants")
                found = cells(host)
                assert {d: c["text"] for d, c in found.items() if c["text"]} == {
                    10: "40"
                }
                assert guides(host) == from_day(12, "3.16")
                assert found[20]["guideText"] == "≈3"
                fit = host.frame.evaluate(harness.NARROW_FIT)
                assert fit["overflow"] <= 0 and not fit["cut"], fit
                keep(host, f"phone-filter-restaurants-{theme}", full=True)
                accessible(host, f"phone {theme}, Restaurants filter")
                switch_guide(host, False)
                assert guides(host) == {}
                fit = host.frame.evaluate(harness.NARROW_FIT)
                assert fit["overflow"] <= 0 and not fit["cut"], fit
                no_console_error(host)
                host.close()

            # --- the switch is the user's choice, kept by the host ----------
            # (ChatGPT's widget state: a card opened again starts as it was)
            host = harness.HostPage(
                webkit,
                bridge,
                widget,
                result,
                {},
                viewport=PHONE,
                mobile=True,
                init_script=(
                    "window.openai = {widgetState: {privateContent: {guide: false}},"
                    " setWidgetState: function (s) { (window.__saved = window.__saved"
                    " || []).push(s); }};"
                ),
            )
            host.wait_for(".inline")
            host.settle(400)
            assert [c["guide"] for c in host.frame.evaluate(MINI)] == [""] * 30
            host.frame.click("#open-full")
            host.wait_for(".full")
            host.settle(400)
            assert guides(host) == {}
            assert host.frame.get_attribute("#guide-toggle", "aria-checked") == "false"
            switch_guide(host, True)
            assert guides(host) == from_day(12, "35.79")
            saved = host.frame.evaluate("() => window.__saved || []")
            assert saved and saved[-1]["privateContent"]["guide"] is True
            host.close()

            # --- the narrowest phone (a 360 dp Android's chat column) -------
            # Every date's detail, with and without a filter, guide on and
            # off: nothing may push the page sideways or cut a figure, and an
            # amount under 100 keeps its cents.
            host = harness.HostPage(
                webkit,
                bridge,
                widget,
                result,
                {},
                viewport=NARROW,
                theme="light",
                mobile=True,
                init_script=GUIDE_ON,
            )
            host.wait_for(".inline")
            host.settle(400)
            said_on(host.frame.evaluate(MINI), COFFEE_SAID)
            fit = host.frame.evaluate(harness.NARROW_FIT)
            assert fit["overflow"] <= 0 and not fit["cut"], fit
            keep(host, "narrow-inline")
            host.frame.click("#open-full")
            host.wait_for(".full")
            host.settle(500)
            found = cells(host)
            assert found[20]["text"] == "1.50" and found[25]["text"] == "71.50"
            assert amount_at(found[15]["text"], "271.50")
            if found[15]["text"] != "271.50":  # rounded to fit: said so
                assert ROUNDED_NOTE in page_text(host)
            assert guides(host) == from_day(12, "35.79")
            keep(host, "narrow-fullscreen", full=True)
            for on in (True, False):
                switch_guide(host, on)
                for label in (None, "Restaurants", "Coffee"):
                    set_filter(host, label)
                    for day in (10, 12, 15, 20):
                        host.frame.click(f"#day-2026-11-{day:02d}")
                        host.settle(250)
                        fit = host.frame.evaluate(harness.NARROW_FIT)
                        assert fit["overflow"] <= 0 and not fit["cut"], (
                            on,
                            label,
                            day,
                            fit,
                        )
            no_console_error(host)
            host.close()
        finally:
            chromium.close()
            webkit.close()


def _review_empty_month(harness, bridge, result: dict) -> None:
    """2 Nov, no pattern stated for anything: every line is a flexible
    budget. The dates have no amount but the two loans — and the guide on
    every date from today: 29 days, today included — Groceries 320 / 29 =
    11.03, Car maintenance 6.90, Entertainment and Restaurants 3.45 each,
    Coffee 45 / 29 = 1.55; together 26.38 (765.00 left), under the safe
    average 765.00 / 28 = 27.32."""
    summary = result["_meta"]["mita/calendar"]["month"]["summary"]
    assert summary["flexible_per_day"] == "26.38"
    assert summary["average_per_day"] == "27.32"
    assert summary["flexible_per_day_capped"] is False
    widget = calendar_html()
    with sync_playwright() as p:
        chromium = p.chromium.launch()
        try:
            host = harness.HostPage(
                chromium,
                bridge,
                widget,
                result,
                {},
                viewport=DESKTOP,
                theme="light",
                init_script=GUIDE_ON,
            )
            host.wait_for(".inline")
            mini = host.frame.evaluate(MINI)
            said_on(mini, {15: "planned €270.00", 25: "planned €70.00"})
            assert [n for n, c in enumerate(mini, 1) if "planned €" in c["said"]] == [
                15,
                25,
            ]
            assert [c["value"] for c in mini] == [None] + ["26.38"] * 29
            host.frame.click("#open-full")
            host.wait_for(".full")
            host.settle(400)
            assert shown(host) == {15: "270.00", 25: "70.00"}
            empty = [d for d, c in cells(host).items() if not c["text"]]
            assert len(empty) == 28
            # not an empty calendar: the guide is on every date from today
            assert guides(host) == from_day(2, "26.38")
            # an empty date, selected: nothing scheduled — it says why — and
            # the guide, apart
            host.frame.click("#day-2026-11-20")
            host.settle(300)
            detail = text_of(host, "#day-detail")
            assert "Nothing scheduled" in detail
            assert "No purchase or bill is planned for this date." in detail
            # v7: no invented purchase on it. v7 also listed the five budgets
            # under "No date yet: 5 budgets, €765.00"; since 2.12 MITA splits
            # a budget with no days named into periods, so that €765.00 is in
            # the periods this date is in — once, never again under "No date
            # yet" (owner brief 2026-12-20, §1; test_the_calendar_says_what_
            # the_chat_says reproduced the double listing on 2ee310b4)
            assert "No suggestion for this date." in detail
            assert "No date yet" not in detail, detail
            periods = unfolded(host, "#day-periods")
            # "Groceries" and "Coffee" are MITA's lines of the same name since
            # 2.13.2, and those are bought again and again: a period a week
            month, week = "Nov 2 – Nov 30", "Nov 16 – Nov 22"
            expected = (
                ("Groceries", week, "€80.00", "€320.00"),
                ("Car maintenance", month, "€200.00", "€200.00"),
                ("Entertainment", month, "€100.00", "€100.00"),
                ("Restaurants", month, "€100.00", "€100.00"),
                ("Coffee", week, "€11.25", "€45.00"),
            )
            for label, dates, amount, limit in expected:
                shown_as = (
                    f"{label} · {dates}\n{amount} left\nMITA suggests · {amount} "
                    f"for the period · monthly limit {limit}"
                )
                assert shown_as in periods.replace("\xa0", " "), (label, periods)
            assert sum(Decimal(x[-1][1:]) for x in expected) == Decimal("765.00")
            day_guide = text_of(host, "#day-guide")
            assert (
                "≈ €26.38" in day_guide and "nothing is scheduled for it" in day_guide
            )
            assert "€320.00 left of €320.00 this month" in unfolded(
                host, "#flex-budgets"
            )
            label = cells(host)[20]["label"]
            assert "no purchase or bill planned" in label
            assert ALL_LABEL.format(v="26.38") in label
            for name, guide in (
                ("Groceries", "11.03"),
                ("Car maintenance", "6.90"),
                ("Entertainment", "3.45"),
                ("Coffee", "1.55"),
            ):
                set_filter(host, name)
                assert shown(host) == {}, name
                assert guides(host) == from_day(2, guide), name
            set_filter(host, None)
            keep(host, "desktop-empty-dates", full=True)
            accessible(host, "desktop, empty dates")
            no_console_error(host)
            host.close()

            # Spending outside the flexible budgets: €300 of shopping nobody
            # planned. The budgets' own limits still add up to 765.00, but the
            # month as a whole has 465.00 left after bills and savings, and
            # that is what is said to be left (owner decision 2026-12-23;
            # before, 765.00). 465.00 / 28 = 16.61 a day, under their 26.38 —
            # so the guide is the safe average, and the calendar says why.
            bridge.call(
                "add_transaction",
                {
                    "amount": "300.00",
                    "category": "shopping",
                    "date": "2026-11-02",
                    "idempotency_key": key(),
                },
            )
            capped = bridge.call("show_financial_calendar", {"year": 2026, "month": 11})
            summary = capped["_meta"]["mita/calendar"]["month"]["summary"]
            assert summary["flexible_left"] == summary["left_to_spend"] == "465.00"
            assert summary["average_per_day"] == "16.61"
            assert summary["flexible_per_day"] == "16.61"
            assert summary["flexible_per_day_capped"] is True
            host = harness.HostPage(
                chromium,
                bridge,
                widget,
                capped,
                {},
                viewport=DESKTOP,
                theme="light",
                init_script=GUIDE_ON,
            )
            host.wait_for(".inline")
            host.frame.click("#open-full")
            host.wait_for(".full")
            host.settle(400)
            assert guides(host) == from_day(2, "16.61")
            note = text_of(host, "#flex-note")
            assert (
                "€16.61 a day — the safe average a day: after bills and savings the "
                "month as a whole has less left than these budgets’ own amounts."
                in note
            )
            assert "765" not in note
            assert "(the safe average)" in text_of(host, "#flex-guidance")
            set_filter(host, "Groceries")
            assert guides(host) == from_day(2, "11.03")  # the line's own
            banner = text_of(host, "#filter-banner")
            assert (
                "all flexible budgets together ≈ €16.61 a day (the safe average)"
                in banner
            )
            keep(host, "desktop-guide-capped", full=True)
            no_console_error(host)
            host.close()
        finally:
            chromium.close()


# --- G2-D1: a large average left per day on a narrow phone ------------------
# Staging, 2026-11-24: on a 320 px phone the "≈" pill cut a 3-digit average
# at its edge ("≈120"). Measured on 2026-11-29 before the fix: 3 digits were
# cut at 320 px, 4 digits on every phone width up to 430 px and in a fullscreen
# 560–900 px wide ("≈1,418.94") — "≈1419" cut to "≈141" reads as another
# figure. fitText now puts the figure under its "≈" in the same pill, smaller
# if need be, never under 8 px; activity and the average stay apart.
#
# The review's coffee month (coffee 1.50 every day, stated; 1.50 recorded on
# the 3rd and the 4th, 40.00 at a restaurant on the 10th; the car loan 270 on
# the 15th and the laptop loan 70 on the 25th, unpaid) with larger flexible
# budgets. By hand, the days left with today:
#   3 digits, seen on the 12th (19 days) — Groceries 2,000 / 19 = 105.26, Car
#   maintenance 200 / 19 = 10.53, Entertainment 100 / 19 = 5.26, Restaurants
#   (400 − 40) / 19 = 18.95; together 140.00. Safe average: (3,585 planned −
#   43 spent − 500 savings − 340 held for the loans) / 18 days = 150.11.
#   4 digits, seen on the 28th (3 days: the end of a month is where a daily
#   average grows) — Groceries 3,300 / 3 = 1,100.00, Car maintenance 200.00,
#   Entertainment 100.00, Restaurants (1,400 − 40) / 3 = 453.33; together
#   1,853.33. Safe average: (6,485 − 43 − 500 − 340) / 2 = 2,801.00.
# Neither is capped: the safe average is more.
LARGE = {
    3: {
        "today": 12,
        "income": 6000,
        "budgets": (2000, 200, 100, 400),
        "every": "140.00",
        "every_whole": "140",
        "safe": "150.11",
        "groceries": "105.26",
        "groceries_whole": "105",
    },
    4: {
        "today": 28,
        "income": 7000,
        "budgets": (3300, 600, 300, 1400),
        "every": "1853.33",
        "every_whole": "1853",
        "safe": "2801.00",
        "groceries": "1100.00",
        "groceries_whole": "1100",
    },
}
# (engine, viewport width, theme): every phone width the harness checks, both
# engines, dark on the narrowest; two fullscreen widths whose cells were too
# narrow for "≈1,418.94".
LARGE_VIEWS = [
    (engine, width, theme)
    for engine in ("webkit", "chromium")
    for width, theme in (
        (320, "light"),
        (320, "dark"),
        (360, "light"),
        (390, "light"),
        (430, "light"),
        (560, "light"),
        (900, "light"),
    )
]
GUIDE_COLOURS = {  # --guide-ink, --guide-bg
    "light": ("rgb(61, 68, 176)", "rgb(238, 240, 255)"),
    "dark": ("rgb(197, 200, 255)", "rgb(43, 46, 85)"),
}
# Every "≈" pill, measured inside its date: not cut sideways, inside the
# date's box (overflow is hidden at its padding edge), under the date's
# amount and never over it, in its own colours, never under 8 px.
PILL_BOXES = """() => [...document.querySelectorAll('.grid .cell[data-date], .mini .mcell')]
  .filter(c => c.querySelector('.guide')).map(c => {
  // what the pill is under: the date's amount, or in a small cell its number
  const g = c.querySelector('.guide'), a = c.querySelector('.amt, .mcell > b');
  const cr = c.getBoundingClientRect(), gr = g.getBoundingClientRect();
  const cs = getComputedStyle(c), gs = getComputedStyle(g);
  const ar = a && a.textContent.trim() ? a.getBoundingClientRect() : null;
  return {text: g.textContent.trim(), cut: g.scrollWidth > g.clientWidth + 1,
    inside: gr.left >= cr.left + parseFloat(cs.borderLeftWidth) - 0.5
      && gr.right <= cr.right - parseFloat(cs.borderRightWidth) + 0.5
      && gr.bottom <= cr.bottom - parseFloat(cs.borderBottomWidth) + 0.5,
    under: ar ? ar.bottom <= gr.top + 0.5 : true,
    size: parseFloat(gs.fontSize), ink: gs.color, bg: gs.backgroundColor,
    amountInk: ar ? getComputedStyle(a).color : null};
})"""
# What tells the four apart in the grid: what was spent (a begun date, a
# filled box), what is scheduled (a date ahead, an outline — v9: no dashes),
# a bill's mark, the average's pill.
KINDS = """([spent, ahead]) => {
  const cell = d => document.querySelector('.grid .cell[data-date="2026-11-' + d + '"]');
  const ink = (d, s) => getComputedStyle(cell(d).querySelector(s)).color;
  return {spent: ink(spent, '.amt'), scheduled: ink(ahead, '.amt'), average: ink(ahead, '.guide'),
          aheadBorder: getComputedStyle(cell(ahead)).borderTopStyle,
          fills: [spent, ahead].map(d => getComputedStyle(cell(d)).backgroundColor),
          bills: [cell('15'), cell('25')].map(c => !!c.querySelector('.marks .bill'))};
}"""


def _large_lines(budgets) -> List[dict]:
    groceries, car, fun, restaurants = budgets
    return [
        {"label": "Groceries", "amount": groceries},
        {"label": "Car maintenance", "amount": car},
        {"label": "Entertainment", "amount": fun},
        {"label": "Restaurants", "amount": restaurants},
        {"label": "Coffee", "amount": 45},
    ]


def _large_activity(today: int) -> Dict[int, str]:
    """``{date: its exact amount}``: what was recorded on each date begun (0
    where the planned coffee was not), what is scheduled on each date ahead."""
    activity = {day: "0" for day in range(1, today + 1)}
    activity.update({3: "1.50", 4: "1.50", 10: "40.00"})
    for day in range(today + 1, 31):
        activity[day] = {15: "271.50", 25: "71.50"}.get(day, "1.50")
    return activity


def _pills_apart(host, theme: str, where: str) -> int:
    """Every pill on screen: whole, inside its date, under its amount, in the
    average's own colours. Returns how many there are."""
    ink, bg = GUIDE_COLOURS[theme]
    pills = host.frame.evaluate(PILL_BOXES)
    for pill in pills:
        assert not pill["cut"] and pill["inside"] and pill["under"], (where, pill)
        assert pill["size"] >= 8, (where, pill)
        assert pill["ink"] == ink and pill["bg"] == bg, (where, pill)
        assert pill["amountInk"] != ink, (where, pill)
    assert host.frame.evaluate(MERGED) == 0, where
    return len(pills)


def _fits(harness, host, where: str) -> None:
    """Nothing pushes the page sideways and no figure, tile or button is cut."""
    fit = host.frame.evaluate(harness.NARROW_FIT)
    assert fit["overflow"] <= 0 and not fit["cut"], (where, fit)


def _large_image(host, case: dict) -> None:
    """The exported image: the average in its own pill on today and every date
    ahead (whole units from 1,000, as every figure there), never added to a
    date's amount."""
    fills = export(host)
    texts = [f["t"] for f in fills]
    value = D(case["every"])
    figure = (
        f"{int(value.quantize(D('1'), ROUND_HALF_UP)):,}"
        if value >= 1000
        else case["every"]
    )
    guide_fills = [f for f in fills if f["t"] == "≈ " + figure]
    assert len(guide_fills) == 31 - case["today"], texts
    assert {f["ink"].lower() for f in guide_fills} == {GUIDE_INK}
    ahead = [f for f in fills if f["t"] == "1.50" and f["ink"].lower() == SCHEDULED_INK]
    assert len(ahead) == 30 - case["today"] - (case["today"] < 15) - (
        case["today"] < 25
    )
    for amount in ("1.50", "71.50", "271.50"):
        merged = D(amount) + value
        assert not any(
            f"{merged:,.2f}" in t or f"{merged:.2f}" in t for t in texts
        ), merged


def _review_large_average(harness, bridge, result: dict, digits: int) -> None:
    case = LARGE[digits]
    today, days = case["today"], 31 - case["today"]
    month = result["_meta"]["mita/calendar"]["month"]
    summary = month["summary"]
    assert summary["flexible_per_day"] == case["every"]
    assert summary["flexible_per_day_rounded"] == case["every_whole"]
    assert summary["average_per_day"] == case["safe"]
    assert summary["flexible_per_day_capped"] is False
    per_line = {c["category"]: c for c in month["categories"]}
    assert per_line[GROCERIES]["left_per_day"] == case["groceries"]
    assert per_line[GROCERIES]["left_per_day_rounded"] == case["groceries_whole"]
    every, groceries = D(case["every"]), D(case["groceries"])
    activity = _large_activity(today)
    ahead = f"{today + 1:02d}"  # a date ahead: the coffee scheduled, the average
    widget = calendar_html()
    with sync_playwright() as p:
        engines = {"chromium": p.chromium.launch(), "webkit": p.webkit.launch()}
        try:
            for name, width, theme in LARGE_VIEWS:
                where = f"{digits} digits, {name}, {width} px, {theme}"
                phone = width < 560
                host = harness.HostPage(
                    engines[name],
                    bridge,
                    widget,
                    result,
                    {},
                    viewport={"width": width, "height": 740 if phone else 900},
                    theme=theme,
                    mobile=phone,
                    init_script=GUIDE_ON,
                )
                host.wait_for(".inline")
                host.settle(400)
                # the inline card: the iframe sits in the chat column (16 px
                # gutters), so whole units below 560 px of its own width
                inline_whole = min(width, 780) - 32 < 560
                mini = host.frame.evaluate(MINI)
                assert [c["value"] for c in mini] == [None] * (today - 1) + [
                    case["every"]
                ] * days
                figure = case["every_whole"] if inline_whole else f"{every:,.2f}"
                assert {c["guide"] for c in mini[today - 1 :]} == {"≈" + figure}, where
                # every cent of an amount under 100, the coffee never "2"
                said_on(mini, {3: "spent €1.50", today + 1: "planned €1.50"})
                _fits(harness, host, where + ", inline")
                assert _pills_apart(host, theme, where + ", inline") == days
                if width == 320:
                    keep(host, f"phone-320-average-{digits}-digits-inline-{theme}")
                    accessible(host, where + ", inline")
                if (name, width, theme) == ("webkit", 320, "light"):
                    _large_image(host, case)

                host.frame.click("#open-full")
                host.wait_for(".full")
                host.settle(500)
                found = cells(host)
                figure = case["every_whole"] if phone else f"{every:,.2f}"
                assert guides(host) == from_day(today, case["every"]), where
                assert {found[d]["guideText"] for d in range(today, 31)} == {
                    "≈" + figure
                }, where
                # the exact figure in words, on every date it marks
                words = ALL_LABEL.format(v=f"{every:,.2f}")
                assert all(words in found[d]["label"] for d in range(today, 31))
                # the activity, exact, as before
                assert shown(host) == activity, where
                for day, exact in activity.items():
                    text = found[day]["text"]
                    if phone:
                        assert amount_at(text, exact), (where, day, text)
                    else:  # two decimals; 100 or more may be whole to fit
                        assert text == f"{D(exact):,.2f}" or (
                            D(exact) >= 100 and amount_at(text, exact)
                        ), (where, day, text)
                _fits(harness, host, where + ", fullscreen")
                assert _pills_apart(host, theme, where + ", fullscreen") == days
                kinds = host.frame.evaluate(KINDS, ["10", ahead])
                assert len({kinds["spent"], kinds["scheduled"], kinds["average"]}) == 3
                assert kinds["aheadBorder"] == "solid", (where, kinds)
                assert len(set(kinds["fills"])) == 2, (where, kinds)
                assert kinds["bills"] == [True, True], (where, kinds)
                if width == 320:
                    keep(host, f"phone-320-average-{digits}-digits-{theme}", full=True)
                if width in (320, 900):
                    accessible(host, where + ", fullscreen")

                # a flexible budget's own average, under its filter
                set_filter(host, "Groceries")
                assert guides(host) == from_day(today, case["groceries"]), where
                found = cells(host)
                figure = case["groceries_whole"] if phone else f"{groceries:,.2f}"
                assert found[today + 1]["guideText"] == "≈" + figure, where
                _fits(harness, host, where + ", Groceries")
                assert _pills_apart(host, theme, where + ", Groceries") == days
                set_filter(host, None)

                # the switch: off is the activity alone, unchanged
                switch_guide(host, False)
                assert guides(host) == {} and shown(host) == activity, where
                _fits(harness, host, where + ", average off")
                switch_guide(host, True)
                assert guides(host) == from_day(today, case["every"]), where
                if (name, width, theme) == ("chromium", 900, "light"):
                    _large_image(host, case)
                no_console_error(host)
                host.close()
        finally:
            for engine in engines.values():
                engine.close()


async def test_a_large_average_left_per_day_is_never_cut_off(mcp, seed):
    """G2-D1: a 3- and a 4-digit average left per day, at every phone width
    the harness checks and two fullscreen widths, in Chromium and WebKit,
    light and dark: whole in its pill, apart from the date's amount, and the
    activity unchanged; the exported image too."""
    harness = _harness()
    loop = asyncio.get_running_loop()
    for digits in (3, 4):
        case = LARGE[digits]
        _user, token, _draft = await november(
            mcp,
            seed,
            patterns=[COFFEE_DAILY],
            lines=_large_lines(case["budgets"]),
            income=case["income"],
        )
        seen = mcp.at(noon(case["today"]))
        for amount, line, day, merchant in (
            ("1.50", "Coffee", 3, None),
            ("1.50", "Coffee", 4, None),
            ("40.00", "Restaurants", 10, "Bistro"),
        ):
            arguments = {
                "amount": amount,
                "budget_line": line,
                "date": f"2026-11-{day:02d}",
                "idempotency_key": key(),
            }
            if merchant:
                arguments["merchant"] = merchant
            await call(seen, token, "add_transaction", arguments)
        bridge = InProcessBridge(loop, seen, token)
        result = await asyncio.to_thread(
            bridge.call, "show_financial_calendar", {"year": 2026, "month": 11}
        )
        await asyncio.to_thread(_review_large_average, harness, bridge, result, digits)
        assert set(bridge.calls) <= {
            "show_financial_calendar",
            "get_calendar_month",
            "list_transactions",
        }


async def test_the_rendered_calendar_keeps_activity_and_guidance_apart(mcp, seed):
    harness = _harness()
    loop = asyncio.get_running_loop()

    # 1. The brief's November with a stated daily coffee, seen on the 12th.
    _user, token, _draft = await november(mcp, seed, patterns=[COFFEE_DAILY])
    m12 = mcp.at(noon(12))
    for amount, line, day, merchant in (
        ("1.50", "Coffee", 3, None),
        ("1.50", "Coffee", 4, None),
        ("40.00", "Restaurants", 10, "Bistro"),
    ):
        arguments = {
            "amount": amount,
            "budget_line": line,
            "date": f"2026-11-{day:02d}",
            "idempotency_key": key(),
        }
        if merchant:
            arguments["merchant"] = merchant
        await call(m12, token, "add_transaction", arguments)
    bridge = InProcessBridge(loop, m12, token)
    result = await asyncio.to_thread(
        bridge.call, "show_financial_calendar", {"year": 2026, "month": 11}
    )
    assert result["_meta"]["mita/calendar"]["version"] == 3
    await asyncio.to_thread(_review_with_coffee, harness, bridge, result)
    # the component asked only for MITA's two read tools
    assert set(bridge.calls) <= {
        "show_financial_calendar",
        "get_calendar_month",
        "list_transactions",
    }

    # 2. The same month with nothing said about when: no amount on a date
    #    but the loans, and the guide on every date from today.
    _user2, token2, _draft2 = await november(mcp, seed)
    m2 = mcp.at(noon(2))
    bridge2 = InProcessBridge(loop, m2, token2)
    result2 = await asyncio.to_thread(
        bridge2.call, "show_financial_calendar", {"year": 2026, "month": 11}
    )
    await asyncio.to_thread(_review_empty_month, harness, bridge2, result2)


# --- ME-2: the last day of a month -------------------------------------------
# Owner decision 2026-11-29: with no day after today the average a day cannot
# be calculated. It is not applicable — never "€0.00 a day" as though nothing
# were left — and what is left today is shown apart. Saved on 29 November
# (seven flexible lines, 1,115.00; rent 600 due on the 30th; savings 500), seen
# on the 30th: 1,115.00 left today, and the flexible budgets' ≈ for today is
# 1,115.00 (never more than what is left today).


def _review_last_day(harness, bridge, result: dict) -> None:
    summary = result["_meta"]["mita/calendar"]["month"]["summary"]
    assert summary["average_per_day"] is None and summary["days_remaining"] == 0
    assert summary["left_to_spend"] == "1115.00"
    assert summary["flexible_per_day"] == "1115.00"
    widget = calendar_html()
    with sync_playwright() as p:
        chromium = p.chromium.launch()
        webkit = p.webkit.launch()
        try:
            for engine, viewport, phone in (
                (chromium, DESKTOP, False),
                (webkit, NARROW, True),
            ):
                where = "phone" if phone else "desktop"
                host = harness.HostPage(
                    engine,
                    bridge,
                    widget,
                    result,
                    {},
                    viewport=viewport,
                    mobile=phone,
                    init_script=GUIDE_ON,
                )
                host.wait_for(".inline")
                host.settle(400)
                hero = text_of(host, ".hero")
                assert "€1,115.00" in hero and "left today" in hero, (where, hero)
                assert "no average a day" in hero and "€0.00" not in hero, hero
                pill = "≈1115" if phone else "≈1,115.00"
                assert [
                    c["guide"] for c in host.frame.evaluate(MINI) if c["guide"]
                ] == [pill], where
                fit = host.frame.evaluate(harness.NARROW_FIT)
                assert fit["overflow"] <= 0 and not fit["cut"], (where, fit)
                host.frame.click("#open-full")
                host.wait_for(".full")
                host.settle(400)
                host.frame.click("#calc-toggle")
                host.settle(200)
                rows = calc_rows(host)
                assert rows["= Left to spend"] == "€1,115.00"
                assert rows["÷ Days after today"] == "0"
                assert (
                    rows["= On average a day"] == "not applicable — no day after today"
                )
                assert rows["= Average left per day"] == "≈ €1,115.00"
                assert guides(host) == {30: "1115.00"}
                fit = host.frame.evaluate(harness.NARROW_FIT)
                assert fit["overflow"] <= 0 and not fit["cut"], (where, fit)
                if not phone:
                    texts = [f["t"] for f in export(host)]
                    assert "n/a — last day" in texts and "€1,115.00" in texts
                    assert texts.count("≈ 1,115") == 1
                no_console_error(host)
                host.close()
        finally:
            chromium.close()
            webkit.close()


async def test_the_last_day_shows_what_is_left_today(mcp, seed):
    harness = _harness()
    loop = asyncio.get_running_loop()
    m29 = mcp.at(noon(29))
    user = await seed.user(income="0", onboarded=False, name=None, country="ZZ")
    token = m29.token(user)
    await call(
        m29,
        token,
        "update_financial_profile",
        {
            "monthly_net_income": 3200,
            "currency": "EUR",
            "timezone": "Europe/Sofia",
            "household_size": 1,
            "monthly_savings_target": 500,
            "setup_answers": [{"topic": "everyday_spending", "answer": "described"}],
        },
    )
    await call(
        m29,
        token,
        "add_recurring_expense",
        {
            "name": "Rent",
            "amount": 600,
            "category": "rent",
            "recurrence": "monthly",
            "day_of_month": 31,
            "idempotency_key": key(),
        },
    )
    lines = [
        {"label": label, "amount": amount}
        for label, amount in (
            ("Groceries", 320),
            ("Car maintenance", 200),
            ("Entertainment", 100),
            ("Restaurants", 100),
            ("Coffee", 45),
            ("Fuel", 200),
            ("Clothing", 150),
        )
    ]
    draft = await call(
        m29,
        token,
        "preview_monthly_budget",
        {"month": "2026-11", "budget_lines": lines},
    )
    await call(
        m29,
        token,
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    m30 = mcp.at(noon(30))
    bridge = InProcessBridge(loop, m30, m30.token(user))
    result = await asyncio.to_thread(
        bridge.call, "show_financial_calendar", {"year": 2026, "month": 11}
    )
    await asyncio.to_thread(_review_last_day, harness, bridge, result)


# --- component v6: MITA's suggestions (2.11 economic personalization) ---------

SUGGESTED = """() => [...document.querySelectorAll('.grid .cell[data-date]')].map(c => ({
  date: c.dataset.date, marked: c.dataset.suggested === 'true',
  dot: !!c.querySelector('.sdot'), label: c.getAttribute('aria-label') || ''}))"""
DETAIL_ROWS = """() => [...document.querySelectorAll('#day-suggestions > ul.billrows > li')]
  .map(li => ({name: li.querySelector('.nm').textContent.trim(),
               amount: li.querySelector('.amtc').textContent.trim(),
               why: li.querySelector('.sub').textContent.trim()}))"""


def euro(value: str) -> str:
    return f"€{D(value):,.2f}"


def _review_suggestions(harness, bridge, result: dict) -> None:
    month = result["_meta"]["mita/calendar"]["month"]
    found = month["suggestions"]
    by_date = {d["date"]: d["items"] for d in found["days"]}
    assert by_date, "the scenario has suggestions to draw"
    # "No date yet" folds only money shown nowhere else: since 2.12 a budget
    # MITA splits into periods (or one the user keeps as a monthly limit, or
    # without periods) has its money there, once (owner brief 2026-12-20,
    # §1). v7 folded every held line here (7 budgets in this scenario).
    windows = month["windows"] or {"lines": [], "limit_only": [], "rejected": []}
    placed = (
        {w["line"] for w in windows["lines"]}
        | set(windows["limit_only"])
        | set(windows["rejected"])
    )
    held = [
        line
        for line in found["lines"]
        if line["held"] != "0.00" and line["category"] not in placed
    ]
    in_periods = [
        line
        for line in found["lines"]
        if line["held"] != "0.00"
        and line["category"] in {w["line"] for w in windows["lines"]}
    ]
    assert held and in_periods, "the scenario folds some budgets and splits others"
    groceries = {
        date
        for date, items in by_date.items()
        if any(i["category"] == "groceries" for i in items)
    }
    first_date = sorted(by_date)[0]
    first = by_date[first_date][0]
    quiet = next(
        d["date"]
        for d in month["days"]
        if d["day_kind"] != "past" and d["date"] not in by_date
    )
    widget = calendar_html()
    with sync_playwright() as p:
        chromium = p.chromium.launch()
        webkit = p.webkit.launch()
        try:
            for engine, viewport, phone, theme in (
                (chromium, DESKTOP, False, "light"),
                (chromium, DESKTOP, False, "dark"),
                (webkit, PHONE, True, "light"),
                (webkit, NARROW, True, "dark"),
            ):
                where = f"{'phone' if phone else 'desktop'} {viewport['width']} {theme}"
                host = harness.HostPage(
                    engine,
                    bridge,
                    widget,
                    result,
                    {},
                    viewport=viewport,
                    mobile=phone,
                    theme=theme,
                )
                host.wait_for(".inline")
                host.settle(400)
                # inline: the next suggestion, and a mark per suggested date
                view_all(host)
                nxt = text_of(host, "#next-suggested")
                assert first["category_label"] in nxt, (where, nxt)
                assert euro(first["amount"]) in nxt, (where, nxt)
                marks = host.frame.evaluate(
                    "() => document.querySelectorAll('.mini .msugg').length"
                )
                assert marks == len(by_date), where
                fit = host.frame.evaluate(harness.NARROW_FIT)
                assert fit["overflow"] <= 0 and not fit["cut"], (where, fit)
                keep(host, f"suggestions-inline-{where.replace(' ', '-')}", full=True)
                host.frame.click("#open-full")
                host.wait_for(".full")
                host.settle(400)
                # a mark exactly on the suggested dates; every suggestion in
                # the date's label with every cent; never the date's amount
                drawn = host.frame.evaluate(SUGGESTED)
                assert {c["date"] for c in drawn if c["marked"]} == set(by_date), where
                for cell in drawn:
                    assert cell["dot"] == cell["marked"], (where, cell["date"])
                    for item in by_date.get(cell["date"], ()):
                        words = f"{item['category_label']} {euro(item['amount'])}"
                        assert words in cell["label"], (where, cell["label"])
                amounts = shown(host)
                assert not [d for d in by_date if int(d[-2:]) in amounts], where
                # a suggested date's detail: line by line, exact, with why
                host.frame.click(f"#day-{first_date}")
                host.settle(300)
                rows = host.frame.evaluate(DETAIL_ROWS)
                assert [(r["name"], r["amount"]) for r in rows] == [
                    (i["category_label"], euro(i["amount"]))
                    for i in by_date[first_date]
                ], where
                assert all(r["why"] for r in rows), rows
                keep(host, f"suggestions-{where.replace(' ', '-')}")
                # a date with none says so; the budgets with no date, folded
                host.frame.click(f"#day-{quiet}")
                host.settle(300)
                detail = text_of(host, "#day-suggestions")
                assert "No suggestion for this date" in detail, (where, detail)
                if held:
                    summary = text_of(host, "#day-suggestions details.held summary")
                    assert summary.startswith("No date yet:"), (where, summary)
                    assert f"{len(held)} budget" in summary, (where, summary)
                    host.frame.click("#day-suggestions details.held summary")
                    host.settle(150)
                    opened = text_of(host, "#day-suggestions details.held")
                    for line in held:
                        assert line["category_label"] in opened, (where, opened)
                        assert euro(line["held"]) in opened, (where, opened)
                        question = line["cadence"].get("question")
                        if question:
                            assert question in opened, (where, question)
                    # the budgets in periods: in the Periods list, not here
                    listed = unfolded(host, "#periods")
                    for line in in_periods:
                        assert line["category_label"] not in opened, (where, opened)
                        assert line["category_label"] in listed, (where, listed)
                # under a filter, only that budget's dates are marked
                set_filter(host, "Groceries")
                marked = {
                    c["date"] for c in host.frame.evaluate(SUGGESTED) if c["marked"]
                }
                assert marked == groceries, where
                set_filter(host, None)
                accessible(host, where)
                fit = host.frame.evaluate(harness.NARROW_FIT)
                assert fit["overflow"] <= 0 and not fit["cut"], (where, fit)
                if not phone and theme == "light":
                    # the exported image shows activity and the average only
                    texts = [f["t"] for f in export(host)]
                    assert not [t for t in texts if "uggest" in t], texts
                no_console_error(host)
                host.close()
        finally:
            chromium.close()
            webkit.close()


async def test_the_calendar_draws_mitas_suggestions_as_marks_and_lists(
    mcp, seed, connection
):
    """Component v6 (2.11 economic personalization, owner brief 2026-12-01
    §10, after the model's independent reviews): MITA's suggestions —
    groceries on the user's own Wednesdays and Saturdays, dining out on their
    Fridays — drawn exactly as MITA sends them: a mark on each suggested date
    and nowhere else (under a filter, only that budget's), each suggestion in
    the date's label and its detail with every cent and why, the budgets with
    no date folded with their question; never a date's amount and never in
    the exported image. Phone (WebKit 390 and 320 px) and desktop (Chromium),
    light and dark."""
    from tests_mcp import test_economic_personalization as ep

    harness = _harness()
    loop = asyncio.get_running_loop()
    await ep.store(connection)
    user, m, token = await ep.person(mcp, seed, income=800)
    await ep.records_begin(seed, user)
    await ep.grocery_history(seed, user)
    await ep.dining_fridays(seed, user)
    await ep.save(m, token, await ep.call(m, token, "preview_monthly_budget"))
    bridge = InProcessBridge(loop, m, token)
    result = await asyncio.to_thread(bridge.call, "show_financial_calendar", {})
    await asyncio.to_thread(_review_suggestions, harness, bridge, result)


def _review_re_paced(harness, bridge, result: dict) -> None:
    month = result["_meta"]["mita/calendar"]["month"]
    by_date = {d["date"]: d["items"] for d in month["suggestions"]["days"]}
    assert [i["amount"] for i in by_date["2026-12-12"]] == ["30.00"]
    widget = calendar_html()
    with sync_playwright() as p:
        webkit = p.webkit.launch()
        try:
            host = harness.HostPage(
                webkit, bridge, widget, result, {}, viewport=PHONE, mobile=True
            )
            host.wait_for(".inline")
            host.frame.click("#open-full")
            host.wait_for(".full")
            host.settle(400)
            # one figure per purchase: the cell holds what the plan now has
            # on the 12th (the 20.00 over on the 5th came out of it), and the
            # suggestion is that same money, said to be the reviewed 50.00
            # re-paced — never 50.00 + 30.00 or 30.00 + 30.00
            assert shown(host)[12] == "30.00"
            host.frame.click("#day-2026-12-12")
            host.settle(300)
            rows = host.frame.evaluate(DETAIL_ROWS)
            assert [(r["name"], r["amount"]) for r in rows] == [("Groceries", "€30.00")]
            assert rows[0]["why"] == (
                "on the days you named — €50.00 planned, re-paced to what is left"
            )
            detail = text_of(host, "#day-detail")
            assert "€80.00" not in detail and "€60.00" not in detail
            accessible(host, "phone, a re-paced purchase")
            no_console_error(host)
            host.close()
        finally:
            webkit.close()


async def test_a_re_paced_purchase_says_so_and_is_never_added(mcp, seed, connection):
    """Groceries "every Saturday, about €50" (December: 4 × 50.00); €70 spent
    on Saturday the 5th, seen on Monday the 7th. The line settles itself: the
    20.00 over comes out of the 12th, which now holds 30.00 — the cell's
    amount AND the date's suggestion (one engine, one figure), said to be
    the reviewed 50.00 re-paced; never two figures added together."""
    from datetime import datetime, timezone

    from tests_mcp import test_economic_personalization as ep

    harness = _harness()
    loop = asyncio.get_running_loop()
    await ep.store(connection)
    _user, m, token = await ep.person(mcp, seed, income=800)
    weekly = {
        "line": "groceries",
        "kind": "planned",
        "frequency": "weekly",
        "weekdays": ["saturday"],
        "typical_amount": "50.00",
    }
    draft = await ep.call(
        m, token, "preview_monthly_budget", {"spending_patterns": [weekly]}
    )
    await ep.save(m, token, draft)
    monday = mcp.at(datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc))
    await ep.call(
        monday,
        token,
        "add_transaction",
        {
            "amount": "70.00",
            "category": "groceries",
            "date": "2026-12-05",
            "idempotency_key": "groceries-2026-12-05-rendered",
        },
    )
    bridge = InProcessBridge(loop, monday, token)
    result = await asyncio.to_thread(bridge.call, "show_financial_calendar", {})
    await asyncio.to_thread(_review_re_paced, harness, bridge, result)


# --- component v7: the final release sprint (owner brief 2026-12-09) ---------

DETAIL_IN_VIEW = """() => {
  const n = document.getElementById('day-detail');
  if (!n) return null;
  const r = n.getBoundingClientRect();
  return {top: r.top, bottom: r.bottom, height: window.innerHeight};
}"""
# what the owner called unacceptable, for this scenario's budgets: €200 of
# fuel and €120 of entertainment divided by December's 31 days
EQUAL_DAILY = re.compile(r"€?\b(6\.45|3\.87)\b")
CLICK_VIEWS = (
    ("chromium", 320),
    ("chromium", 390),
    ("chromium", 430),
    ("chromium", 1280),
    ("webkit", 320),
    ("webkit", 390),
    ("webkit", 430),
    ("webkit", 1280),
)


def _review_clicks(harness, bridge, result: dict) -> None:
    month = result["_meta"]["mita/calendar"]["month"]
    assert month["today"] == "2026-12-07"
    left = month["summary"]["left_to_spend"]
    by_date = {d["date"]: d["items"] for d in month["suggestions"]["days"]}
    assert [(i["category_label"], i["amount"]) for i in by_date["2026-12-12"]] == [
        ("Fuel", "30.00")
    ]
    widget = calendar_html()
    with sync_playwright() as p:
        engines = {"chromium": p.chromium.launch(), "webkit": p.webkit.launch()}
        try:
            for name, width in CLICK_VIEWS:
                phone = width < 560
                where = f"{name} {width}"
                host = harness.HostPage(
                    engines[name],
                    bridge,
                    widget,
                    result,
                    {},
                    viewport={"width": width, "height": 740 if phone else 900},
                    mobile=phone,
                )
                host.wait_for(".inline")
                host.settle(400)
                # 1. the money available for the month comes first
                assert text_of(host, "#money-available") == euro(left), where
                order = host.frame.evaluate(
                    "() => ['money-available', 'mday-2026-12-12', 'today-suggestions']"
                    ".map(id => document.getElementById(id).getBoundingClientRect().top)"
                )
                assert order == sorted(order), (where, order)
                inline = page_text(host)
                assert not EQUAL_DAILY.search(inline) and "≈" not in inline, where
                view_all(host)
                # 2. today (Monday the 7th): no purchase suggested for the
                # date; since v8 (owner brief 2026-12-18, §7) the periods MITA
                # proposes that are open today are listed instead of "Nothing
                # suggested for today" (changed deliberately: both at once
                # would contradict each other), and the next dated ones follow
                today = text_of(host, "#today-suggestions")
                assert "Nothing suggested for today." not in today, (where, today)
                periods_today = text_of(host, "#today-periods")
                assert "Public transport · Dec 1 – Dec 7" in periods_today, (
                    where,
                    periods_today,
                )
                assert "MITA suggests" in periods_today, (where, periods_today)
                # en-US (owner override 2026-12-19; was "Sat 12 Dec"): engines
                # format dates their own way: "Sat, Dec 12", "Sat Dec 12"
                assert re.search(r"Sat,? Dec 12 · Fuel €30\.00", today), (where, today)
                # since v8 a flexible budget with no named days gets periods
                # MITA proposes, so it is no longer "No date yet" (changed
                # deliberately, owner brief 2026-12-18, §7): Entertainment is
                # in the Periods list; Fuel, dated by the user, is in neither
                assert text_of(host, "#no-date-yet") == "", where
                # never an equal daily split, never an average by default
                inline = page_text(host)
                assert not EQUAL_DAILY.search(inline), (where, inline)
                assert "≈" not in inline, where
                # 3. pick a date in the inline card: its day, at once
                host.frame.click("#mday-2026-12-12")
                host.settle(300)
                assert (
                    host.frame.get_attribute("#mday-2026-12-12", "aria-selected")
                    == "true"
                )
                picked = text_of(host, "#inline-day")
                assert re.search(r"Saturday,? December 12", picked), (where, picked)
                assert "Fuel" in picked and "€30.00" in picked, (where, picked)
                # one figure per purchase: the suggestion IS the planned
                # purchase, re-paced after the 5th (never €50.00 beside €30.00)
                assert "€50.00 planned, re-paced to what is left" in picked, where
                assert "Planned purchase" not in picked, (where, picked)
                fit = host.frame.evaluate(harness.NARROW_FIT)
                assert fit["overflow"] <= 0 and not fit["cut"], (where, fit)
                if width in (320, 1280):
                    keep(host, f"v7-inline-picked-{name}-{width}", full=True)
                    accessible(host, where + ", inline with a date picked")
                # 4. open that day: the full calendar, its detail in view
                host.frame.click("#open-day")
                host.wait_for(".full")
                host.settle(500)
                detail = text_of(host, "#day-detail")
                assert re.match(r"Saturday,? December 12", detail), (where, detail)
                rows = host.frame.evaluate(DETAIL_ROWS)
                assert [(r["name"], r["amount"]) for r in rows] == [
                    ("Fuel", "€30.00")
                ], where
                box = host.frame.evaluate(DETAIL_IN_VIEW)
                assert box["top"] < box["height"] and box["bottom"] > 0, (where, box)
                assert "€130.00 left of €200.00 this month" in unfolded(
                    host, "#flex-budgets"
                ), where
                periods = unfolded(host, "#periods")
                assert "Entertainment ·" in periods and "Fuel ·" not in periods, (
                    where,
                    periods,
                )
                # 5. any date ahead, the whole cell: the detail follows
                host.frame.click("#day-2026-12-09")
                host.settle(300)
                detail = text_of(host, "#day-detail")
                assert re.match(r"Wednesday,? December 9", detail), (where, detail)
                assert "No suggestion for this date." in detail, where
                assert "No date yet: " in detail, where  # folded, with questions
                box = host.frame.evaluate(DETAIL_IN_VIEW)
                assert box["top"] < box["height"] and box["bottom"] > 0, (where, box)
                # a date before today: what was recorded, nothing suggested
                host.frame.click("#day-2026-12-05")
                host.settle(300)
                detail = text_of(host, "#day-detail")
                assert re.match(r"Saturday,? December 5", detail), (where, detail)
                assert "€70.00" in detail and "SUGGESTED" not in detail.upper(), where
                full = page_text(host)
                assert not EQUAL_DAILY.search(full), where
                assert host.frame.get_attribute("#guide-toggle", "aria-checked") in (
                    None,
                    "false",
                )
                fit = host.frame.evaluate(harness.NARROW_FIT)
                assert fit["overflow"] <= 0 and not fit["cut"], (where, fit)
                if width in (320, 1280):
                    keep(host, f"v7-full-day-{name}-{width}")
                    accessible(host, where + ", fullscreen with a date picked")
                no_console_error(host)
                host.close()
        finally:
            for engine in engines.values():
                engine.close()


async def test_every_date_can_be_picked_and_shows_its_day_at_once(
    mcp, seed, connection
):
    """Component v7 (owner brief 2026-12-09, priority 4), in v9's order (owner
    brief 2026-12-22, §4): the money available first, then the month, then
    MITA's suggestions under it; a date picked in the
    inline card shows its day at once, and "Open this day" brings its full
    detail into view — Chromium and WebKit, 320 / 390 / 430 / 1280 px. €200
    of fuel every Saturday (the user's own line), €120 of entertainment with
    no frequency, €70 of fuel recorded as 'gas' on Saturday the 5th, seen on
    Monday the 7th: the 12th suggests Fuel 30.00 (the 20.00 over came out of
    it, F-2 fixed), entertainment has no date and a question, and no page
    ever shows 200 ÷ 31 = 6.45 or 120 ÷ 31 = 3.87."""
    from datetime import datetime, timezone

    from tests_mcp import test_economic_personalization as ep

    harness = _harness()
    loop = asyncio.get_running_loop()
    _user, m, token = await ep.person(mcp, seed, income=1500)
    draft = await ep.call(
        m,
        token,
        "preview_monthly_budget",
        {
            "budget_lines": [
                {"label": "Fuel", "amount": "200.00", "replaces": ["transport gas"]},
                {
                    "label": "Entertainment",
                    "amount": "120.00",
                    "replaces": ["entertainment events"],
                },
            ],
            "spending_patterns": [
                {
                    "line": "Fuel",
                    "kind": "planned",
                    "frequency": "weekly",
                    "weekdays": ["saturday"],
                }
            ],
        },
    )
    await ep.save(m, token, draft)
    monday = mcp.at(datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc))
    await ep.call(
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
    bridge = InProcessBridge(loop, monday, token)
    result = await asyncio.to_thread(bridge.call, "show_financial_calendar", {})
    await asyncio.to_thread(_review_clicks, harness, bridge, result)


# --- 2.12: periods (component v8, owner brief 2026-12-18, §8) -----------------

PERIOD_CELLS = """() => Array.from(document.querySelectorAll('.cell[data-date]')).map(c => ({
  date: c.getAttribute('data-date'),
  start: c.classList.contains('pstart'),
  label: c.getAttribute('aria-label') || ''
}))"""


def _review_periods(
    harness, bridge, result: dict, *, sign: str = "€", absent=None, name="periods"
) -> None:
    month = result["_meta"]["mita/calendar"]["month"]
    windows = month["windows"]
    fuel = [w for w in windows["items"] if w["line"] == "my:Fuel"]
    assert [w["original_allocation"] for w in fuel] == ["50.00"] * 4
    starts = {w["local_start"] for w in windows["items"] if w["status"] != "closed"}
    widget = calendar_html()
    with sync_playwright() as p:
        chromium = p.chromium.launch()
        webkit = p.webkit.launch()
        try:
            for engine, viewport, phone, theme in (
                (chromium, DESKTOP, False, "light"),
                (chromium, DESKTOP, False, "dark"),
                (webkit, PHONE, True, "light"),
                (webkit, NARROW, True, "dark"),
            ):
                where = f"{'phone' if phone else 'desktop'} {viewport['width']} {theme}"
                host = harness.HostPage(
                    engine,
                    bridge,
                    widget,
                    result,
                    {},
                    viewport=viewport,
                    mobile=phone,
                    theme=theme,
                )
                host.wait_for(".inline")
                host.settle(400)
                # today: the periods open today, each with what is left and
                # until when (v9: one heading for one date), said to be
                # MITA's suggestion
                view_all(host)
                today = text_of(host, "#today-periods")
                assert "Fuel · Dec 1 – Dec 7" in today, (where, today)  # en-US
                assert f"{sign}50.00 left" in today and "MITA suggests" in today, where
                assert "Through Dec 7" in today, (where, today)
                marks = host.frame.evaluate(
                    "() => document.querySelectorAll('.mini .mper').length"
                )
                assert marks == len(starts), where
                assert "No date yet for Fuel" not in page_text(host), where
                fit = host.frame.evaluate(harness.NARROW_FIT)
                assert fit["overflow"] <= 0 and not fit["cut"], (where, fit)
                if absent:
                    assert absent not in page_text(host), where
                keep(host, f"{name}-inline-{where.replace(' ', '-')}", full=True)
                host.frame.click("#open-full")
                host.wait_for(".full")
                host.settle(400)
                listed = unfolded(host, "#periods")
                assert f"Fuel · {sign}200.00 left of {sign}200.00" in listed, (
                    where,
                    listed,
                )
                cells = host.frame.evaluate(PERIOD_CELLS)
                assert {c["date"] for c in cells if c["start"]} == starts, where
                second = next(c for c in cells if c["date"] == "2026-12-08")
                assert f"period for Fuel starts, {sign}50.00" in second["label"], second
                # a period is never a date's amount
                assert "50.00" not in shown(host).values(), where
                host.frame.click("#day-2026-12-10")
                host.settle(300)
                detail = unfolded(host, "#day-periods")
                assert "Fuel · Dec 8 – Dec 14" in detail, (where, detail)  # en-US
                assert "MITA suggests" in detail, where
                if absent:
                    assert absent not in page_text(host), where
                keep(host, f"{name}-{where.replace(' ', '-')}")
                accessible(host, where)
                fit = host.frame.evaluate(harness.NARROW_FIT)
                assert fit["overflow"] <= 0 and not fit["cut"], (where, fit)
                if not phone and theme == "light":
                    texts = [f["t"] for f in export(host)]
                    assert not [t for t in texts if "eriod" in t], texts
                    if absent:
                        assert any(sign in t for t in texts), texts
                        assert not [t for t in texts if absent in t], texts
                no_console_error(host)
                host.close()
        finally:
            chromium.close()
            webkit.close()


async def test_the_calendar_draws_periods_apart_from_amounts(mcp, seed):
    """Component v8: MITA's proposed periods for Fuel (€200, nothing said about
    when) — four weekly periods of €50 — in today's box with "until", a bar on
    each period's first date and its words in the date's label, the date's
    periods in its detail and the list under the calendar; never a date's
    amount and never in the exported image. Phone (WebKit 390 and 320 px)
    and desktop (Chromium), light and dark, axe."""
    from tests_mcp import test_spending_windows_tools as sw

    harness = _harness()
    loop = asyncio.get_running_loop()
    _user, m, token = await sw.planned_user(mcp, seed)
    bridge = InProcessBridge(loop, m, token)
    result = await asyncio.to_thread(bridge.call, "show_financial_calendar", {})
    await asyncio.to_thread(_review_periods, harness, bridge, result)


async def test_a_us_household_sees_dollars_and_us_dates(mcp, seed):
    """US launch, en-US only (owner override 2026-12-19): the same periods for
    a household in California (USD, America/Los_Angeles, state and gross
    income stated) drawn in dollars with US dates — no euro sign on any
    screen or in the exported image. Phone (WebKit 390 and 320 px) and
    desktop (Chromium), light and dark, axe."""
    from tests_mcp import test_spending_windows_tools as sw

    harness = _harness()
    loop = asyncio.get_running_loop()
    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    m = mcp.at(sw.NOV_10)
    token = m.token(user)
    await sw.call(
        m,
        token,
        "update_financial_profile",
        {
            "monthly_net_income": "5200.00",
            "currency": "USD",
            "timezone": "America/Los_Angeles",
            "household_size": 1,
            "monthly_savings_target": "500.00",
            "country": "US",
            "us_state": "US-CA",
            "household_gross_annual_income": "78000.00",
        },
    )
    await sw.call(
        m,
        token,
        "update_financial_profile",
        {"setup_answers": [{"topic": "regular_payments", "answer": "none"}]},
    )
    m = mcp.at(sw.dec(1))  # 02:00 on Dec 1 in Los Angeles
    token = m.token(user)
    await sw.save_plan(m, token, "200.00", "400.00")
    bridge = InProcessBridge(loop, m, token)
    result = await asyncio.to_thread(bridge.call, "show_financial_calendar", {})
    assert result["_meta"]["mita/calendar"]["month"]["currency"] == "USD"
    await asyncio.to_thread(
        _review_periods,
        harness,
        bridge,
        result,
        sign="$",
        absent="€",
        name="us-periods",
    )


# --- 2.12: instances, a date asked about, an earlier template (§4) ------------

# The component keeps nothing outside its host: two calendars in one
# conversation cannot see each other's state.
SHARED_STATE = (
    "localStorage",
    "sessionStorage",
    "indexedDB",
    "BroadcastChannel",
    "document.cookie",
    "SharedWorker",
    "window.top",
    "parent.document",
)
# The components a host may still have cached for up to an hour after a deploy
# (OpenAI, "Other changes"): 2.11.0's (v7) and 2.12.0's (v8, on staging since
# 2026-12-21); read from the repository's history when it is there (a shallow
# CI checkout has no history: that part is then not run, and the test says so).
EARLIER_COMMITS = {"v7": "38a3e6f", "v8": "e17c252"}


def _earlier_template(commit: str) -> Optional[str]:
    import subprocess

    try:
        return subprocess.run(
            ["git", "show", f"{commit}:app/mcp/ui/financial_calendar.html"],
            cwd=ROOT,
            capture_output=True,
            check=True,
            text=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def _review_instances(
    harness, bridge, plain: dict, focused: dict, earlier: Dict[str, str]
) -> None:
    widget = calendar_html()
    for api in SHARED_STATE:
        assert api not in widget, api
    left = plain["_meta"]["mita/calendar"]["month"]["summary"]["left_to_spend"]
    with sync_playwright() as p:
        chromium = p.chromium.launch()
        webkit = p.webkit.launch()
        try:
            for engine, viewport, phone, theme in (
                (chromium, DESKTOP, False, "light"),
                (webkit, PHONE, True, "dark"),
                (webkit, NARROW, True, "light"),
            ):
                where = f"{'phone' if phone else 'desktop'} {viewport['width']} {theme}"
                first = harness.HostPage(
                    engine,
                    bridge,
                    widget,
                    plain,
                    {},
                    viewport=viewport,
                    mobile=phone,
                    theme=theme,
                )
                second = harness.HostPage(
                    engine,
                    bridge,
                    widget,
                    focused,
                    {"focus_date": "2026-12-12"},
                    viewport=viewport,
                    mobile=phone,
                    theme=theme,
                )
                for host in (first, second):
                    host.wait_for(".inline")
                    host.settle(400)
                    assert text_of(host, "#money-available") == euro(left), where
                # the date asked about: its day at once, nothing picked in the other
                picked = text_of(second, "#inline-day")
                assert re.search(r"Saturday,? December 12", picked), (where, picked)
                assert "Fuel" in picked and "€30.00" in picked, (where, picked)
                assert (
                    second.frame.get_attribute("#mday-2026-12-12", "aria-selected")
                    == "true"
                ), where
                assert first.frame.query_selector("#inline-day") is None, where
                keep(second, f"focus-date-{where.replace(' ', '-')}", full=True)
                accessible(second, where + ", a date asked about")
                # the first calendar moves to January and picks a date there;
                # the second stays exactly as it was
                before = page_text(second)
                calls = len(bridge.calls)
                first.frame.click("#open-full")
                first.wait_for(".full")
                first.frame.click("#next-month")
                wait_title(first, "January 2027")
                first.settle(300)
                # (opening the full calendar also reads the month's expenses)
                assert "get_calendar_month" in bridge.calls[calls:], bridge.calls
                second.settle(300)
                assert page_text(second) == before, where
                assert "January 2027" not in page_text(second), where
                for host in (first, second):
                    no_console_error(host)
                    host.close()
            for name, template in earlier.items():
                # an earlier template, cached by a host, with today's payload
                # (version 3; "windows" is additive): it still draws the
                # month and its money; v7 simply shows no periods
                for engine, viewport, phone in (
                    (chromium, DESKTOP, False),
                    (webkit, NARROW, True),
                ):
                    host = harness.HostPage(
                        engine,
                        bridge,
                        template,
                        plain,
                        {},
                        viewport=viewport,
                        mobile=phone,
                    )
                    host.wait_for(".inline")
                    host.settle(400)
                    assert text_of(host, "#money-available") == euro(left), name
                    periods = host.frame.query_selector("#periods")
                    assert (periods is None) == (name == "v7"), name
                    picked = "#mday-2026-12-12"
                    host.frame.click(picked)
                    host.settle(250)
                    assert "€30.00" in text_of(host, "#inline-day"), name
                    keep(
                        host, f"earlier-{name}-template-{viewport['width']}", full=True
                    )
                    no_console_error(host)
                    host.close()
        finally:
            chromium.close()
            webkit.close()


async def test_two_calendars_a_date_asked_about_and_an_earlier_template(mcp, seed):
    """Owner brief 2026-12-19, §4: two calendars in one conversation stay
    apart (one moves to January, the other does not change; the component
    keeps no shared state); a calendar opened for a date (focus_date) shows
    that day at once; 2.11.0's and 2.12.0's templates, which a host may keep
    for up to an hour after a deploy, still draw today's payload. Chromium
    1280 light, WebKit 390 dark and 320 light, axe."""
    from datetime import datetime, timezone

    from tests_mcp import test_economic_personalization as ep

    harness = _harness()
    loop = asyncio.get_running_loop()
    _user, m, token = await ep.person(mcp, seed, income=1500)
    draft = await ep.call(
        m,
        token,
        "preview_monthly_budget",
        {
            "budget_lines": [
                {"label": "Fuel", "amount": "200.00", "replaces": ["transport gas"]},
            ],
            "spending_patterns": [
                {
                    "line": "Fuel",
                    "kind": "planned",
                    "frequency": "weekly",
                    "weekdays": ["saturday"],
                }
            ],
        },
    )
    await ep.save(m, token, draft)
    monday = mcp.at(datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc))
    await ep.call(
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
    bridge = InProcessBridge(loop, monday, token)
    plain = await asyncio.to_thread(bridge.call, "show_financial_calendar", {})
    focused = await asyncio.to_thread(
        bridge.call, "show_financial_calendar", {"focus_date": "2026-12-12"}
    )
    found = {name: _earlier_template(c) for name, c in EARLIER_COMMITS.items()}
    earlier = {name: html for name, html in found.items() if html is not None}
    await asyncio.to_thread(_review_instances, harness, bridge, plain, focused, earlier)
    missing = [EARLIER_COMMITS[name] for name in EARLIER_COMMITS if name not in earlier]
    if missing:
        if os.environ.get("MITA_RENDERING_REQUIRED") == "1":
            pytest.fail(
                f"the calendar template of {missing} is not in this checkout: "
                "the stale-cache render is required (CI fetches the commits)"
            )
        pytest.skip(
            f"instances and focus date checked; the template of {missing} is not "
            "in this checkout's history (shallow clone), so it was not rendered"
        )


# --- 2.12: the calendar says what the chat says (owner brief 2026-12-20, §1) ---

EQUAL_DAILY_USD = re.compile(r"\$?\b(6\.4[56]|6\.6[67])\b")
HELD_FOLD = """() => { const d = document.querySelector('#day-suggestions details.held');
  return d ? d.textContent : ''; }"""


def _review_agreement(harness, bridge, result, filtered, *, name) -> None:
    """Dec 1, a California household, Fuel $200 with no days named: the
    widget shows the same facts as the chat — MITA suggests $50.00 for Fuel
    through Dec 7, the monthly limit $200.00, why nothing is dated, the next
    period — and never the same money twice ("No date yet" holds only the
    reserves) or an even daily split."""
    month = result["_meta"]["mita/calendar"]["month"]
    said = month["today_summary"]
    assert (
        "MITA suggests $50.00 for Fuel through Dec 7. Your monthly Fuel limit is "
        "$200.00." in said
    ), said
    reserves = [
        line
        for line in month["suggestions"]["lines"]
        if line["held_reason"] == "reserve" and Decimal(line["held"]) > 0
    ]
    reserved = sum((Decimal(line["held"]) for line in reserves), Decimal("0"))
    widget = calendar_html()
    with sync_playwright() as p:
        chromium = p.chromium.launch()
        webkit = p.webkit.launch()
        try:
            for engine, viewport, phone, theme in (
                (chromium, DESKTOP, False, "light"),
                (webkit, NARROW, True, "dark"),
            ):
                where = f"{name} {viewport['width']} {theme}"
                host = harness.HostPage(
                    engine,
                    bridge,
                    widget,
                    result,
                    {},
                    viewport=viewport,
                    mobile=phone,
                    theme=theme,
                )
                host.wait_for(".inline")
                host.settle(400)
                if filtered:
                    # the focus date opens its day, with the period it is in
                    picked = text_of(host, "#inline-day")
                    assert re.search(r"Thursday,? December 10", picked), picked
                    assert "Fuel · Dec 8 – Dec 14" in picked, (where, picked)
                view_all(host)
                today = text_of(host, "#today-periods")
                assert "Fuel · Dec 1 – Dec 7" in today, (where, today)
                assert "$50.00 left" in today and "MITA suggests" in today, where
                assert "Through Dec 7" in today, (where, today)
                assert "monthly limit $200.00" in today, (where, today)
                why = text_of(host, "#today-why")
                assert why.startswith("No purchase has a date this month"), (
                    where,
                    why,
                )
                nxt = text_of(host, "#next-periods")
                assert nxt.startswith("Next: from Dec 8, "), (where, nxt)
                assert "Fuel $50.00 until Dec 14" in nxt, (where, nxt)
                assert text_of(host, "#today-none") == "", where
                assert text_of(host, "#no-date-yet") == "", where
                text = page_text(host)
                assert "No date yet for Fuel" not in text, where
                assert not EQUAL_DAILY_USD.search(text), (where, text)
                assert "≈" not in text and "€" not in text, where
                if not filtered:
                    assert text_of(host, "#today-reserves").endswith(
                        f"kept as a reserve with no date (${reserved:,.2f})."
                    ), where
                keep(host, f"{name}-inline-{viewport['width']}-{theme}", full=True)
                accessible(host, where)
                fit = host.frame.evaluate(harness.NARROW_FIT)
                assert fit["overflow"] <= 0 and not fit["cut"], (where, fit)
                host.frame.click("#open-full")
                host.wait_for(".full")
                host.settle(400)
                if filtered:
                    banner = text_of(host, "#filter-banner")
                    assert (
                        re.search(
                            r"MITA suggests \$50\.00 until (\w{3},? )?Dec 7\b", banner
                        )
                        or "MITA suggests $50.00 until Dec 7" in banner
                    ), (where, banner)
                host.frame.click("#day-2026-12-10")
                host.settle(600)
                detail = text_of(host, "#day-detail")
                assert "Fuel · Dec 8 – Dec 14" in unfolded(host, "#day-periods"), where
                if not filtered:
                    # only the reserves are on no date and in no period
                    assert f"No date yet: 2 budgets, ${reserved:,.2f}" in detail, (
                        where,
                        detail,
                    )
                    fold = host.frame.evaluate(HELD_FOLD)
                    for label in ("Fuel", "Groceries", "Dining out", "Clothing"):
                        assert label not in fold, (where, label, fold)
                    assert "Healthcare" in fold and "Medical insurance" in fold, fold
                else:
                    assert "No date yet" not in detail, (where, detail)
                assert not EQUAL_DAILY_USD.search(page_text(host)), where
                if not phone:
                    texts = [f["t"] for f in export(host)]
                    assert not [t for t in texts if EQUAL_DAILY_USD.search(t)], texts
                accessible(host, where + ", full")
                no_console_error(host)
                host.close()
        finally:
            chromium.close()
            webkit.close()


async def test_the_calendar_says_what_the_chat_says(mcp, seed):
    """Reproduced first on 2ee310b4 (owner brief 2026-12-20, §1): the chat
    said "MITA suggests nothing for today" and "No date yet for Fuel" while
    a Fuel period was open, and the date's detail listed Fuel's money again
    under "No date yet". Rendered in Chromium (desktop, light) and WebKit
    (320 px, dark), with axe; all categories, then filtered to Fuel and
    opened for Dec 10."""
    from tests_mcp import test_calendar_agreement as ag

    harness = _harness()
    loop = asyncio.get_running_loop()
    _user, m, token = await ag.us_user(mcp, seed)
    bridge = InProcessBridge(loop, m, token)
    result = await asyncio.to_thread(bridge.call, "show_financial_calendar", {})
    text = result["content"][0]["text"]
    assert "MITA suggests nothing for today" not in text, text
    assert "on screen" not in text, text
    await asyncio.to_thread(
        _review_agreement, harness, bridge, result, False, name="agree-dec1"
    )
    result = await asyncio.to_thread(
        bridge.call,
        "show_financial_calendar",
        {"category": "Fuel", "focus_date": "2026-12-10"},
    )
    await asyncio.to_thread(
        _review_agreement, harness, bridge, result, True, name="agree-fuel"
    )


def _review_owner_month(harness, bridge, result, *, name) -> None:
    month = result["_meta"]["mita/calendar"]["month"]
    open_today = [
        w
        for w in month["windows"]["items"]
        if w["active_today"] and w["status"] != "closed"
    ]
    held = sum(
        (Decimal(line["held"]) for line in month["windows"]["lines"]), Decimal("0")
    )
    widget = calendar_html()
    with sync_playwright() as p:
        webkit = p.webkit.launch()
        chromium = p.chromium.launch()
        try:
            for engine, viewport, phone, theme in (
                (webkit, PHONE, True, "light"),
                (chromium, DESKTOP, False, "dark"),
            ):
                where = f"{name} {viewport['width']} {theme}"
                host = harness.HostPage(
                    engine,
                    bridge,
                    widget,
                    result,
                    {},
                    viewport=viewport,
                    mobile=phone,
                    theme=theme,
                )
                host.wait_for(".inline")
                host.settle(400)
                # the overdue rent is on the card before anything is opened
                folded = page_text(host)
                assert "Rent payment overdue" in folded, (where, folded)
                assert "$700.00" in folded, where
                view_all(host)
                today = text_of(host, "#today-periods")
                for w in open_today:
                    assert f"{w['line_label']} · " in today, (where, w, today)
                assert today.count("monthly limit $") == len(open_today), where
                assert text_of(host, "#today-why").startswith(
                    "No purchase has a date this month"
                ), where
                assert text_of(host, "#today-held").startswith(f"${held:,.2f} left"), (
                    where,
                    text_of(host, "#today-held"),
                )
                assert "kept as a reserve" in text_of(host, "#today-reserves"), where
                assert text_of(host, "#next-periods").startswith(
                    "Next: from Dec 22, "
                ), where
                reminders = page_text(host)
                assert "Rent" in reminders and "$700.00" in reminders, where
                assert text_of(host, "#no-date-yet") == "", where
                assert not EQUAL_DAILY_USD.search(reminders), where
                keep(host, f"{name}-{viewport['width']}-{theme}", full=True)
                accessible(host, where)
                no_console_error(host)
                host.close()
        finally:
            webkit.close()
            chromium.close()


async def test_the_owners_month_is_not_empty(mcp, seed, connection):
    """The owner's empty-looking December on synthetic data, opened on Dec 18
    with no start stamp: every period open today with its monthly limit, the
    money held from the two weekly periods that ended, the reserves, the
    overdue bill nobody confirmed and the next periods — and never a daily
    entry or an even split."""
    from tests_mcp import test_calendar_agreement as ag

    harness = _harness()
    loop = asyncio.get_running_loop()
    user = await ag.owner_like_user(mcp, seed, connection)
    m = mcp.at(ag.la(18))
    token = m.token(user)
    bridge = InProcessBridge(loop, m, token)
    result = await asyncio.to_thread(bridge.call, "show_financial_calendar", {})
    await asyncio.to_thread(
        _review_owner_month, harness, bridge, result, name="owner-dec18"
    )


# --- 2.12: a plan begun mid-month (owner brief 2026-12-20, §3) ---------------

BEFORE_START_FACTS = (
    "Fuel: this month's plan began on Dec 18, after 2 of its 4 purchase dates "
    "(Dec 4 and Dec 12). MITA does not know whether those purchases were made, "
    "so $100.00 is held for them and never moved onto the dates ahead by MITA."
)


def _review_before_start(harness, bridge, result, *, name, held: bool) -> None:
    """Dec 18, Fuel $200 "four times a month", saved that day: two of MITA's
    four dates (Dec 4, Dec 12) passed before the plan began. The chat asks
    once; the widget says the same facts — the plan's first day, those two
    dates, the $100.00 held for them — and never folds that money under "No
    date yet" or moves it onto the dates ahead (Dec 20 and Dec 28 keep $50.00
    each). Once the earlier purchases are recorded (``held`` False) neither
    the chat nor the widget says it again."""
    month = result["_meta"]["mita/calendar"]["month"]
    said = [s for s in month["today_summary"] if s.startswith(BEFORE_START_FACTS)]
    assert len(said) == (1 if held else 0), month["today_summary"]
    widget = calendar_html()
    with sync_playwright() as p:
        chromium = p.chromium.launch()
        webkit = p.webkit.launch()
        try:
            for engine, viewport, phone, theme in (
                (chromium, DESKTOP, False, "light"),
                (webkit, NARROW, True, "dark"),
            ):
                where = f"{name} {viewport['width']} {theme}"
                host = harness.HostPage(
                    engine,
                    bridge,
                    widget,
                    result,
                    {},
                    viewport=viewport,
                    mobile=phone,
                    theme=theme,
                )
                host.wait_for(".inline")
                host.settle(400)
                view_all(host)
                notes = host.frame.evaluate(
                    "() => [...document.querySelectorAll('[data-before-start]')]"
                    ".map(n => [n.dataset.beforeStart, n.innerText])"
                )
                if held:
                    # the chat's facts, word for word; then what to do, said
                    # to the user instead of to the model
                    assert notes == [
                        [
                            "my:Fuel",
                            BEFORE_START_FACTS
                            + " If they were made, record them; if not, tell MITA "
                            "which days are still ahead.",
                        ]
                    ], (where, notes)
                else:
                    assert notes == [], (where, notes)
                text = page_text(host)
                assert "≈" not in text, where
                keep(host, f"{name}-inline-{viewport['width']}-{theme}", full=True)
                accessible(host, where)
                fit = host.frame.evaluate(harness.NARROW_FIT)
                assert fit["overflow"] <= 0 and not fit["cut"], (where, fit)
                host.frame.click("#open-full")
                host.wait_for(".full")
                host.settle(400)
                # a date ahead with MITA's proposed purchase: $50.00, never
                # the held $100.00 moved onto it
                host.frame.click("#day-2026-12-20")
                host.settle(600)
                rows = host.frame.evaluate(DETAIL_ROWS)
                assert [(r["name"], r["amount"]) for r in rows] == [
                    ("Fuel", "$50.00")
                ], (where, rows)
                assert "Fuel" not in host.frame.evaluate(HELD_FOLD), where
                fold = "#day-suggestions details.before-start"
                if held:
                    assert text_of(host, f"{fold} summary") == (
                        "Held for dates before your plan began: 1 budget, $100.00"
                    ), where
                    host.frame.click(f"{fold} summary")
                    host.settle(150)
                    opened = text_of(host, fold)
                    assert "Fuel" in opened and "$100.00" in opened, (where, opened)
                    assert (
                        "Dec 4 and Dec 12, before the plan began: if they were "
                        "made, record them; if not, tell MITA which days are "
                        "still ahead." in opened
                    ), (where, opened)
                else:
                    assert text_of(host, fold) == "", where
                accessible(host, where + ", full")
                no_console_error(host)
                host.close()
        finally:
            chromium.close()
            webkit.close()


async def test_a_plan_begun_mid_month_says_what_the_chat_asks(mcp, seed):
    """Owner brief 2026-12-20, §3, in the widget: before this the widget had
    no words for the money held for purchase dates before a mid-month plan
    began and folded it under "No date yet" with "no date until you say how
    you spend it" — although the user had said how. Rendered in Chromium
    (desktop, light) and WebKit (320 px, dark), with axe; then the two
    earlier purchases recorded, and the hold is gone from both."""
    from tests_mcp import test_us_spending_cases as us

    harness = _harness()
    loop = asyncio.get_running_loop()
    user = await us.person(mcp, seed)
    pattern = {"kind": "planned", "frequency": "times_per_month", "times_per_month": 4}
    m, token, _draft = await us.saved(mcp, seed, user, 18, pattern)
    bridge = InProcessBridge(loop, m, token)
    result = await asyncio.to_thread(bridge.call, "show_financial_calendar", {})
    await asyncio.to_thread(
        _review_before_start, harness, bridge, result, name="before-start", held=True
    )
    for day in ("2026-12-04", "2026-12-12"):
        await us.call(
            m,
            token,
            "add_transaction",
            {
                "amount": "50.00",
                "budget_line": "Fuel",
                "date": day,
                "idempotency_key": us.key(),
            },
        )
    result = await asyncio.to_thread(bridge.call, "show_financial_calendar", {})
    await asyncio.to_thread(
        _review_before_start, harness, bridge, result, name="recorded", held=False
    )

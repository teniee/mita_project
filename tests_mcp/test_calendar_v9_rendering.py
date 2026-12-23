"""Calendar component v9, rendered (2.13, owner brief 2026-12-22, §4 and §5).

What v8 drew for eight suggestions with one deadline: the whole list above
the month and the same list again under it — on a 390 px phone the last week
of the month ended 1,416 px down the card (measured on ``e17c252d``). v9 puts
one figure and one strip over the month, two suggestions and "View all 8
suggestions" under it, and the picked date's day in the same place.

The checks read what is on screen and compare it with MITA's own payload: the
fictional US household of each scenario is built through the real tools, in
process, at a fixed day, and drawn by the real component in Chromium and
WebKit (``test_calendar_rendering.py`` says how, and holds the checks that
older versions brought). Browser emulation, not a real iPhone.
"""

from __future__ import annotations

import asyncio
import io
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Sequence

import pytest

from tests_mcp.conftest import structured
from tests_mcp.test_calendar_rendering import (
    InProcessBridge,
    _harness,
    accessible,
    calc_rows,
    export,
    keep,
    no_console_error,
    page_text,
    text_of,
    unfolded,
    wait_title,
)

if True:  # the browser packages: test_calendar_rendering skips or fails first
    from PIL import Image
    from playwright.sync_api import sync_playwright

from app.mcp.ui import calendar_html

D = Decimal
ENGINES = ("chromium", "webkit")
WIDTHS = (320, 390, 430, 1280)
YELLOW = "rgb(255, 210, 95)"  # --mita-yellow, Figma Brand Guidelines
ON_FIRST_SCREEN = 600  # px of the card's own height, the owner's limit

EIGHT = (
    ("Groceries", "400.00", ["groceries"]),
    ("Fuel", "200.00", ["transport gas"]),
    ("Coffee", "60.00", ["coffee"]),
    ("Dining out", "120.00", ["dining out"]),
    ("Car wash", "40.00", []),
    ("Clothing", "100.00", ["clothing"]),
    ("Entertainment", "80.00", ["entertainment events"]),
    ("Household supplies", "50.00", []),
)
BILLS = (
    ("Rent", "1900.00", "rent", 1),
    ("Home internet", "80.00", "subscriptions", 28),
)
SPENT = (
    (2, "46.30", "Groceries", "Trader Joe's"),
    (3, "9.50", "Coffee", "Blue Bottle"),
    (6, "42.00", "Fuel", "Shell"),
    (9, "58.10", "Groceries", "Safeway"),
    (10, "24.00", "Dining out", "Taqueria"),
    (15, "38.20", "Fuel", "Chevron"),
    (15, "61.40", "Groceries", "Safeway"),
    (18, "12.00", "Car wash", "Quick Wash"),
    (21, "18.75", "Household supplies", "Target"),
    (22, "4.50", "Coffee", "Blue Bottle"),
    (22, "13.70", "Groceries", "Trader Joe's"),
)


# --- the fictional household ---------------------------------------------------


def noon(year: int, month: int, day: int) -> datetime:
    return datetime(year, month, day, 18, 0, tzinfo=timezone.utc)


async def ok(m, token: str, tool: str, arguments: Optional[dict] = None) -> dict:
    result = await m.call(token, tool, arguments or {})
    assert not result.is_error, (tool, result.content[0].text)
    return structured(result)


def key() -> str:
    return str(uuid.uuid4())


async def household(mcp, seed, bills=BILLS, *, answers: bool = True, **profile):
    """California, USD, $5,200 a month, $500 of savings; joined on Nov 10."""
    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    m = mcp.at(noon(2026, 11, 10))
    token = m.token(user)
    stated = {
        "monthly_net_income": "5200.00",
        "currency": "USD",
        "timezone": "America/Los_Angeles",
        "household_size": 2,
        "monthly_savings_target": "500.00",
        "country": "US",
        "us_state": "US-CA",
    }
    await ok(m, token, "update_financial_profile", {**stated, **profile})
    for name, amount, category, day in bills:
        await ok(
            m,
            token,
            "add_recurring_expense",
            {
                "name": name,
                "amount": amount,
                "category": category,
                "recurrence": "monthly",
                "day_of_month": day,
                "idempotency_key": key(),
            },
        )
    if answers:
        topics = {
            "regular_payments": "described" if bills else "none",
            "everyday_spending": "described",
        }
        await ok(
            m,
            token,
            "update_financial_profile",
            {"setup_answers": [{"topic": t, "answer": a} for t, a in topics.items()]},
        )
    return user


async def save(m, token: str, lines: Sequence = (), **arguments) -> None:
    if lines:
        arguments["budget_lines"] = [
            {"label": name, "amount": amount, **({"replaces": r} if r else {})}
            for name, amount, r in lines
        ]
    draft = await ok(m, token, "preview_monthly_budget", arguments)
    await ok(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})


async def spend(m, token: str, day: str, amount: str, **said) -> None:
    await ok(
        m,
        token,
        "add_transaction",
        {"amount": amount, "date": day, "idempotency_key": key(), **said},
    )


async def december(
    mcp,
    seed,
    today: int,
    *,
    bills=BILLS,
    lines=EIGHT,
    more=(),
    patterns: Optional[List[dict]] = None,
    **profile,
):
    """The plan saved on Dec 1, the rent paid that day, the month recorded up
    to ``today``."""
    user = await household(mcp, seed, bills, **profile)
    m = mcp.at(noon(2026, 12, 1))
    token = m.token(user)
    await save(m, token, lines, **({"spending_patterns": patterns} if patterns else {}))
    known = await ok(m, token, "get_recurring_expenses")
    refs = {i["merchant"]: i["obligation_ref"] for i in known["scheduled_recurring"]}
    if "Rent" in refs:
        await spend(
            m,
            token,
            "2026-12-01",
            "1900.00",
            category="rent",
            obligation_ref=refs["Rent"],
            merchant="Rent",
        )
    m = mcp.at(noon(2026, 12, today))
    token = m.token(user)
    for day, amount, line, merchant in (*SPENT, *more):
        if day <= today and line in {name for name, _a, _r in lines}:
            await spend(
                m,
                token,
                f"2026-12-{day:02d}",
                amount,
                budget_line=line,
                merchant=merchant,
            )
    return user, m, token


async def shown(m, token: str, **arguments):
    """The bridge and the tool result the component is opened with."""
    bridge = InProcessBridge(asyncio.get_running_loop(), m, token)
    result = await asyncio.to_thread(
        bridge.call, "show_financial_calendar", dict(arguments)
    )
    return bridge, result


def month_of(result: dict) -> dict:
    return result["_meta"]["mita/calendar"]["month"]


def dollars(value) -> str:
    return f"${D(value):,.2f}"


# --- reading the card ------------------------------------------------------------

BLOCKS = """() => {
  const out = {};
  const find = {figure: '#money-available', short: '#short-of-money', urgent: '.reminders',
    strip: '.kpis', grid: '.mini', legend: '.keys', suggestions: '#today-suggestions',
    day: '#inline-day', actions: '.actions'};
  for (const [name, selector] of Object.entries(find)) {
    const node = document.querySelector(selector);
    if (!node) continue;
    const box = node.getBoundingClientRect();
    out[name] = [Math.round(box.top + window.scrollY), Math.round(box.bottom + window.scrollY)];
  }
  return out;
}"""
# The rows under each heading of a list; a heading that says only whose the
# rows are ("again") keeps the deadline of the one before it.
GROUPS = """(root) => {
  const out = []; let title = '';
  const box = document.querySelector(root);
  if (!box) return out;
  for (const node of box.querySelectorAll('.ghead, .srow, .prows > li')) {
    if (node.classList.contains('ghead')) {
      const h = node.querySelector('h2, h3');
      const by = node.querySelector('.by').textContent.trim();
      if (h && !h.classList.contains('by')) title = h.textContent.trim();
      out.push({title: title, by: by, rows: []});
      continue;
    }
    const amount = [...node.querySelector('.amtc').childNodes]
      .filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim();
    const sub = node.querySelector('.sub');
    if (!out.length) out.push({title: '', by: '', rows: []});
    out[out.length - 1].rows.push([node.querySelector('.nm').textContent.trim(),
      amount, sub ? sub.textContent.trim() : '']);
  }
  return out;
}"""
DASHED = """() => [...document.querySelectorAll('body *')].filter(n => {
  const s = getComputedStyle(n);
  return n.offsetParent && ['Top', 'Right', 'Bottom', 'Left'].some(k =>
    /dashed|dotted/.test(s['border' + k + 'Style']) && parseFloat(s['border' + k + 'Width']) > 0);
}).map(n => n.className || n.tagName)"""
# A small cell's look: the fill behind the number and the ring round it.
LOOK = """(iso) => {
  const s = getComputedStyle(document.getElementById('mday-' + iso), '::before');
  return {fill: s.backgroundColor, ring: s.boxShadow === 'none' ? '' : s.boxShadow};
}"""
MARKS = """(root) => [...new Set([...document.querySelectorAll(root + ' .mark')]
  .map(m => m.className.replace(/^mark /, '')))].sort()"""
# Any text that ends in "…" or is wider than its own box: names, amounts,
# headings, buttons — everything drawn but the words for screen readers.
CLIPPED = """() => [...document.querySelectorAll('body *')].filter(n => {
  if (!n.offsetParent || n.closest('.vh, svg')) return false;
  if (![...n.childNodes].some(c => c.nodeType === 3 && c.textContent.trim())) return false;
  return getComputedStyle(n).display !== 'inline' && n.scrollWidth > n.clientWidth + 1;
}).map(n => [n.className, n.textContent.trim().slice(0, 40), n.scrollWidth, n.clientWidth])"""
# A mark never lies over its date's number, nor over another mark.
OVERLAPS = """() => [...document.querySelectorAll('.cell .dn, .mini .mcell')].filter(c => {
  const r = [...c.querySelectorAll('.n, b, .mark, .sdot')].filter(n => n.offsetParent).map(n => n.getBoundingClientRect());
  return r.some((a, i) => r.slice(i + 1).some(b => a.left < b.right - 0.5 && b.left < a.right - 0.5
    && a.top < b.bottom - 0.5 && b.top < a.bottom - 0.5));
}).map(c => c.textContent.trim())"""
# Nor is a number, a mark or an icon cut by the edge of its date's square.
CUT_MARKS = """() => [...document.querySelectorAll('.cell, .mini .mcell')].flatMap(c => {
  const box = c.getBoundingClientRect();
  const left = box.left + c.clientLeft, right = left + c.clientWidth;
  const top = box.top + c.clientTop, bottom = top + c.clientHeight;
  return [...c.querySelectorAll('.n, b, .mark, .sdot, .ico')].filter(n => {
    const r = n.getBoundingClientRect();
    return r.width && (r.left < left - 0.5 || r.right > right + 0.5 || r.top < top - 0.5 || r.bottom > bottom + 0.5);
  }).map(n => [c.id, String(n.getAttribute('class')),
    Math.round(10 * (n.getBoundingClientRect().right - right)) / 10]);
})"""
DAY = """() => {
  const box = document.getElementById('inline-day');
  if (!box) return null;
  const sections = []; let name = '';
  for (const node of document.querySelectorAll('#inline-day-facts > *')) {
    if (node.tagName === 'H4') { name = node.textContent.trim(); continue; }
    const rows = [...node.querySelectorAll('.srow')].map(r => [r.querySelector('.nm').textContent.trim(),
      r.querySelector('.amtc').textContent.trim(), (r.querySelector('.sub') || {textContent: ''}).textContent.trim()]);
    if (rows.length) sections.push([name, rows]);
  }
  const text = id => { const n = document.getElementById(id); return n ? n.textContent.trim() : ''; };
  return {title: text('inline-day-title'), sections: sections, empty: text('day-empty'),
    none: text('day-no-period'), text: box.textContent,
    periods: [...box.querySelectorAll('.prows > li .nm')].map(n => n.textContent.trim()),
    stat: (box.querySelector('.stat') || {textContent: ''}).textContent.trim()};
}"""


def groups(host, root: str = "#today-suggestions") -> List[dict]:
    return host.frame.evaluate(GROUPS, root)


def open_card(
    harness, engine, bridge, result, width: int, theme="light", input=None, html=None
):
    phone = width < 560
    host = harness.HostPage(
        engine,
        bridge,
        html or calendar_html(),
        result,
        input or {},
        viewport={"width": width, "height": 844 if phone else 900},
        theme=theme,
        mobile=phone,
    )
    host.wait_for(".inline")
    host.settle(350)
    return host


def open_full(host) -> None:
    host.frame.click("#open-full")
    host.wait_for(".full")
    host.settle(400)


def fits(harness, host, where: str) -> None:
    fit = host.frame.evaluate(harness.NARROW_FIT)
    assert fit["overflow"] <= 0 and not fit["cut"], (where, fit)
    assert host.frame.evaluate(CLIPPED) == [], where
    assert host.frame.evaluate(DASHED) == [], where
    assert host.frame.evaluate(OVERLAPS) == [], where
    assert host.frame.evaluate(CUT_MARKS) == [], where


def each(
    harness, bridge, result, look, *, widths=WIDTHS, themes=("light", "dark"), html=None
):
    """``look(host, width, where)`` in both engines, at each width and theme."""
    with sync_playwright() as p:
        engines = {name: getattr(p, name).launch() for name in ENGINES}
        try:
            for name, engine in engines.items():
                for width in widths:
                    for theme in themes:
                        host = open_card(
                            harness, engine, bridge, result, width, theme, html=html
                        )
                        look(host, width, f"{name} {width} {theme}")
                        no_console_error(host)
                        host.close()
        finally:
            for engine in engines.values():
                engine.close()


# --- the first screen: eight suggestions, one deadline ------------------------------


async def test_the_month_and_two_suggestions_come_before_the_whole_list(mcp, seed):
    """Dec 22, eight budgets whose periods all last until Dec 31, no bill to
    pay now: the whole month ends within the card's first 600 px, two lines
    and "View all 8 suggestions" follow, the deadline is said once, and
    behind the button each budget is listed once. Chromium and WebKit, 320 /
    390 / 430 / 1280 px, light and dark, axe on the narrowest and widest."""
    harness = _harness()
    _user, m, token = await december(mcp, seed, 22)
    bridge, result = await shown(m, token)
    month = month_of(result)
    summary = month["summary"]
    open_today = [w for w in month["windows"]["items"] if w["active_today"]]
    assert len(open_today) == 8
    assert {w["local_end"] for w in open_today} == {"2026-12-31"}
    assert {w["status"] for w in open_today} == {"proposed"}
    limits = {w["line"]: w["planned"] for w in month["windows"]["lines"]}
    # MITA's figures; the largest budgets first, one deadline
    by_limit = sorted(open_today, key=lambda w: -D(limits[w["line"]]))
    two = [
        [
            w["line_label"],
            f"{dollars(w['remaining'])} left",
            dollars(limits[w["line"]]).removesuffix(".00") + " monthly limit",
        ]
        for w in by_limit[:2]
    ]
    assert [row[0] for row in two] == ["Groceries", "Fuel"]
    together = dollars(sum(D(w["remaining"]) for w in open_today))

    def look(host, width: int, where: str) -> None:
        at = host.frame.evaluate(BLOCKS)
        order = ["figure", "strip", "grid", "legend", "suggestions", "actions"]
        assert [n for n in sorted(at, key=lambda n: at[n][0])] == order, (where, at)
        assert at["grid"][1] <= ON_FIRST_SCREEN, (where, at)
        # one figure, one strip: MITA's own totals
        assert text_of(host, "#money-available") == dollars(summary["left_to_spend"])
        strip = host.frame.evaluate(
            "() => [...document.querySelectorAll('.kpis .kpi')].map(k => "
            "[k.querySelector('dt').textContent, k.querySelector('dd').textContent])"
        )
        assert strip == [
            ["Spent", dollars(summary["total_spent"])],
            ["Held for bills", dollars(summary["commitments_reserved"])],
            ["Savings", dollars(summary["savings_set_aside"])],
        ], where
        assert "not your bank balance" in text_of(host, ".hero"), where
        # two lines, one deadline, and how many there really are
        one = {"title": "Through Dec 31", "by": "MITA suggests"}
        assert groups(host) == [{**one, "rows": two}], where
        assert text_of(host, "#view-all").strip() == "View all 8 suggestions", where
        folded = page_text(host)
        assert folded.count("Through Dec 31") == 1, (where, folded)
        fits(harness, host, where)
        keep(host, f"v9-eight-{where.replace(' ', '-')}", full=True)
        if width in (320, 1280):
            accessible(host, where)
        # all of them: each budget once, under the one deadline, with its
        # period and its month's limit told apart
        host.frame.click("#view-all")
        host.settle(250)
        (group,) = groups(host, "#today-periods")
        assert (group["title"], group["by"]) == (one["title"], one["by"]), where
        ends = {w["line_label"]: f"{dollars(w['remaining'])} left" for w in open_today}
        assert {r[0].split(" · ")[0]: r[1] for r in group["rows"]} == ends, where
        assert len(group["rows"]) == 8, where
        for w in open_today:
            (row,) = [r for r in group["rows"] if r[0].startswith(w["line_label"])]
            assert f"{dollars(w['original_allocation'])} for the period" in row[2]
            assert f"monthly limit {dollars(limits[w['line']])}" in row[2], row
        opened = page_text(host)
        assert opened.count("Through Dec 31") == 1, (where, opened)
        assert opened.count("MITA suggests") == 1, (where, opened)
        # budgets are never added into one amount to spend today
        assert together not in folded and together not in opened, where
        assert host.frame.get_attribute("#view-all", "aria-expanded") == "true"
        fits(harness, host, where + ", all of them")
        if width in (320, 1280):
            accessible(host, where + ", all of them")
        host.frame.click("#view-all")
        host.settle(250)
        assert groups(host) == [{**one, "rows": two}], where

    await asyncio.to_thread(each, harness, bridge, result, look)


async def test_today_a_picked_date_and_the_legend_are_told_apart(mcp, seed):
    """Today is the one yellow square, a picked date has a ring, today picked
    has both; the legend names the marks on the screen and no others; a mark
    is never the only way to learn what a date holds (its label says it)."""
    harness = _harness()
    _user, m, token = await december(mcp, seed, 22)
    bridge, result = await shown(m, token)
    month = month_of(result)

    def look(host, width: int, where: str) -> None:
        cells = [d["date"] for d in month["days"]]
        looks = {iso: host.frame.evaluate(LOOK, iso) for iso in cells}
        assert [i for i in cells if looks[i]["fill"] == YELLOW] == ["2026-12-22"]
        assert [i for i in cells if looks[i]["ring"]] == [], where
        assert host.frame.evaluate(MARKS, ".mini") == [
            "mbill",
            "mbill paid",
            "mper",
            "spent",
        ], where
        assert host.frame.evaluate(MARKS, ".keys") == host.frame.evaluate(
            MARKS, ".mini"
        ), where
        words = text_of(host, ".keys").split("\n")
        assert [w.strip() for w in words if w.strip()] == [
            "Spent",
            "Period start",
            "Bill due",
            "Bill paid",
        ], where
        for iso, words in (
            ("2026-12-01", ("Rent", "$1,900.00", "paid")),
            ("2026-12-15", ("spent $99.60", "period for Groceries started")),
            ("2026-12-22", ("today", "spent $18.20")),
            ("2026-12-28", ("Home internet", "$80.00")),
        ):
            label = host.frame.get_attribute(f"#mday-{iso}", "aria-label")
            assert all(w in label for w in words), (where, label)
        host.frame.click("#mday-2026-12-15")
        host.settle(200)
        picked = {iso: host.frame.evaluate(LOOK, iso) for iso in cells}
        assert [i for i in cells if picked[i]["ring"]] == ["2026-12-15"], where
        assert [i for i in cells if picked[i]["fill"] == YELLOW] == ["2026-12-22"]
        host.frame.click("#mday-2026-12-22")
        host.settle(200)
        both = host.frame.evaluate(LOOK, "2026-12-22")
        assert both["fill"] == YELLOW and both["ring"], (where, both)
        assert (
            host.frame.evaluate(
                "() => document.querySelectorAll('.mini [aria-selected=true]').length"
            )
            == 1
        )

    await asyncio.to_thread(each, harness, bridge, result, look, widths=(320, 1280))


# --- different deadlines, and whose the periods are -------------------------------------


async def test_deadlines_and_whose_periods_are_never_mixed(mcp, seed):
    """Dec 10: groceries until Dec 14 (MITA's), coffee until Dec 14 (MITA's,
    kept by the user), fuel until Dec 20 (the user's own) and five budgets
    until Dec 31. A heading never covers two deadlines, MITA's suggestions
    are never counted together with the user's own periods."""
    harness = _harness()
    _user, m, token = await december(mcp, seed, 10)
    await ok(m, token, "set_spending_windows", {"line": "Coffee", "decision": "accept"})
    own = [("01", "09", "50.00"), ("10", "20", "80.00"), ("21", "31", "70.00")]
    await ok(
        m,
        token,
        "set_spending_windows",
        {
            "line": "Fuel",
            "decision": "change",
            "windows": [
                {"start": f"2026-12-{a}", "end": f"2026-12-{b}", "amount": c}
                for a, b, c in own
            ],
        },
    )
    bridge, result = await shown(m, token)
    month = month_of(result)
    open_today = [w for w in month["windows"]["items"] if w["active_today"]]
    whose = {}
    for w in open_today:
        by = "MITA suggests"
        if w["source"] != "mita_proposal":
            by = "Your period"
        elif w["status"] == "accepted":
            by = "Kept by you"
        whose.setdefault((w["local_end"], by), {})[w["line_label"]] = w["remaining"]
    assert set(whose) == {
        ("2026-12-14", "MITA suggests"),
        ("2026-12-14", "Kept by you"),
        ("2026-12-20", "Your period"),
        ("2026-12-31", "MITA suggests"),
    }, whose

    def look(host, width: int, where: str) -> None:
        folded = groups(host)
        assert sum(len(g["rows"]) for g in folded) == 2, (where, folded)
        assert {g["title"] for g in folded} == {"Through Dec 14"}, (where, folded)
        assert [g["by"] for g in folded] == ["MITA suggests", "Kept by you"], where
        label = text_of(host, "#view-all").strip()
        assert label == "View all 6 suggestions and 2 of yours", (where, label)
        fits(harness, host, where)
        keep(host, f"v9-deadlines-{where.replace(' ', '-')}", full=True)
        host.frame.click("#view-all")
        host.settle(250)
        listed = {}
        for group in groups(host, "#today-periods"):
            end = f"2026-12-{int(group['title'].rsplit(' ', 1)[1]):02d}"
            assert group["title"].startswith("Through Dec "), group
            rows = {r[0].split(" · ")[0]: r[1] for r in group["rows"]}
            assert all(f"Dec {int(end[-2:])}" in r[0] for r in group["rows"]), group
            assert (end, group["by"]) not in listed, group
            listed[(end, group["by"])] = rows
        assert listed == {
            head: {name: f"{dollars(v)} left" for name, v in rows.items()}
            for head, rows in whose.items()
        }, where
        fits(harness, host, where + ", all of them")
        if width == 320:
            accessible(host, where + ", all of them")

    await asyncio.to_thread(
        each, harness, bridge, result, look, widths=(320, 390, 1280), themes=("dark",)
    )


# --- every date ----------------------------------------------------------------------------


def _panel_agrees(host, month: dict, day: dict, where: str) -> None:
    """The picked date's day against MITA's payload: what was recorded and
    paid adds up to the date's spending, each bill once, and either what is
    planned or, in words, that nothing is — with the periods open that day."""
    iso = day["date"]
    found = host.frame.evaluate(DAY)
    where = f"{where}, {iso}"
    assert found is not None, where
    number = str(int(iso[-2:]))
    assert re.search(rf"December {number}\b", found["title"]), (where, found["title"])
    assert "No date yet" not in found["text"], (where, found["text"])
    sections = dict(found["sections"])
    assert len(sections) == len(found["sections"]), (where, found["sections"])
    recorded = sections.get("Recorded spending", [])
    bills = sections.get("Bills", [])
    # one budget is one row, and a bill's payment is not a second purchase
    names = [r[0] for r in recorded + bills]
    assert len(names) == len(set(names)), (where, names)
    due = [b for b in month["bills"] if b["date"] == iso]
    assert [r[0] for r in bills] == [b["name"] for b in due], (where, bills)
    assert [r[1] for r in bills] == [dollars(b["amount"]) for b in due], where
    spent = D(day["spent"] or "0") if day["day_kind"] != "future" else D(0)
    paid = sum((D(b["paid"]) for b in due if iso in b["paid_dates"]), D(0))
    assert sum((D(r[1].strip("$").replace(",", "")) for r in recorded), D(0)) == (
        spent - paid
    ), (where, recorded)
    assert found["stat"] == (f"{dollars(spent)} spent" if spent else ""), where
    # nothing on it: said, never an empty box
    if not found["sections"]:
        nothing = {
            "past": "Nothing was recorded on this date.",
            "today": "Nothing is recorded today yet, and no purchase or bill is planned.",
            "future": "No purchase or bill is planned for this date.",
        }[day["day_kind"]]
        assert found["empty"] == nothing, (where, found["empty"])
    else:
        assert found["empty"] == "", where
    open_then = [
        w
        for w in month["windows"]["items"]
        if w["status"] != "closed" and w["local_start"] <= iso <= w["local_end"]
    ]
    assert len(found["periods"]) == len(open_then), (where, found["periods"])
    assert (found["none"] != "") == (not open_then), (where, found["none"])
    if open_then:
        assert str(len(open_then)) in found["text"], where


async def test_each_date_of_the_month_shows_its_own_day(mcp, seed):
    """All 31 dates of December, picked one after another in the card and
    then in the open calendar, on a phone (WebKit) and a desktop (Chromium):
    figures from MITA's payload, nothing twice, never "No date yet" for a
    budget in a period, an empty date said to be empty."""
    harness = _harness()
    _user, m, token = await december(mcp, seed, 22)
    bridge, result = await shown(m, token)
    month = month_of(result)

    def run() -> None:
        with sync_playwright() as p:
            for name, width in (("webkit", 390), ("chromium", 1280)):
                engine = getattr(p, name).launch()
                try:
                    where = f"{name} {width}"
                    host = open_card(harness, engine, bridge, result, width)
                    for day in month["days"]:
                        host.frame.click(f"#mday-{day['date']}")
                        _panel_agrees(host, month, day, where)
                        assert host.frame.query_selector("#today-suggestions") is None
                        fits(harness, host, f"{where}, {day['date']}")
                    # one tap back to MITA's suggestions, the date still at hand
                    host.frame.click("#show-suggestions")
                    host.settle(200)
                    assert host.frame.evaluate(DAY) is None, where
                    assert groups(host)[0]["title"] == "Through Dec 31", where
                    assert (
                        host.frame.evaluate("() => document.activeElement.id")
                        == "mday-2026-12-31"
                    ), where
                    open_full(host)
                    for day in month["days"]:
                        host.frame.click(f"#day-{day['date']}")
                        host.settle(30)
                        detail = text_of(host, "#day-detail")
                        number = int(day["date"][-2:])
                        assert re.match(rf"\w+,? December {number}\b", detail), detail
                        assert "No date yet" not in detail, (where, detail)
                        if day["day_kind"] != "future" and D(day["spent"] or 0):
                            assert dollars(day["spent"]) in detail or all(
                                dollars(line[2]) in detail
                                for line in result["_meta"]["mita/calendar"][
                                    "day_lines"
                                ][day["date"]]
                                if D(line[2] or 0)
                            ), (where, detail)
                        fits(harness, host, f"{where}, open, {day['date']}")
                    no_console_error(host)
                    host.close()
                finally:
                    engine.close()

    await asyncio.to_thread(run)


async def test_a_purchase_suggested_for_today_is_one_figure(mcp, seed):
    """Dec 12: fuel every Saturday and a coffee every day, said by the user.
    Today's two suggestions lead the list as amounts for today (not as money
    "left"), and in the day each purchase is one row — never the plan's
    amount beside the suggestion's."""
    harness = _harness()
    patterns = [
        {
            "line": "Fuel",
            "kind": "planned",
            "frequency": "weekly",
            "weekdays": ["saturday"],
        },
        {"line": "Coffee", "kind": "planned", "frequency": "daily"},
    ]
    _user, m, token = await december(mcp, seed, 12, patterns=patterns)
    bridge, result = await shown(m, token)
    month = month_of(result)
    (today,) = [d for d in month["suggestions"]["days"] if d["date"] == month["today"]]
    amounts = {i["category_label"]: dollars(i["amount"]) for i in today["items"]}
    assert set(amounts) == {"Fuel", "Coffee"}

    def look(host, width: int, where: str) -> None:
        (group,) = groups(host)
        assert (group["title"], group["by"]) == ("Today", "MITA suggests"), where
        assert {r[0]: r[1] for r in group["rows"]} == amounts, (where, group)
        assert "msugg" in host.frame.evaluate(MARKS, ".mini"), where
        assert "Suggested purchase" in text_of(host, ".keys"), where
        assert "Planned purchase" not in text_of(host, ".keys"), where
        host.frame.click("#mday-2026-12-12")
        host.settle(200)
        found = host.frame.evaluate(DAY)
        sections = dict(found["sections"])
        assert set(sections) == {"MITA suggests for today"}, (where, sections)
        assert {r[0]: r[1] for r in sections["MITA suggests for today"]} == amounts
        assert all(
            "on the days you named" in r[2] for r in sections["MITA suggests for today"]
        ), (where, sections)
        fits(harness, host, where)
        keep(host, f"v9-planned-today-{where.replace(' ', '-')}", full=True)

    await asyncio.to_thread(
        each, harness, bridge, result, look, widths=(320, 1280), themes=("light",)
    )


# --- money that is short, bills to pay now --------------------------------------------------


async def test_short_money_and_urgent_bills_stay_above_the_month(mcp, seed):
    """Dec 22, $578.45 short: a car loan overdue since the 15th and the
    electricity due today are above the month, whole and unfolded, with the
    shortage in words; the two bills coming up are under it. A budget with
    nothing left is not drawn as a suggestion to spend."""
    harness = _harness()
    bills = (
        *BILLS[:1],
        ("Car loan", "410.00", "transportation", 15),
        ("Electricity", "95.00", "utilities", 22),
        ("Home internet", "80.00", "subscriptions", 24),
        ("Phone plan", "45.00", "subscriptions", 27),
    )
    more = ((19, "980.00", "Clothing", "Store"), (20, "320.00", "Entertainment", "V"))
    _user, m, token = await december(mcp, seed, 22, bills=bills, more=more)
    bridge, result = await shown(m, token)
    month = month_of(result)
    left = D(month["summary"]["left_to_spend"])
    assert left == D("-578.45")
    states = {b["name"]: b["state"] for b in month["bills"]}
    assert states["Car loan"] == "overdue" and states["Electricity"] == "due_today"
    rows = """(i) => [...document.querySelectorAll('.reminders')[i].querySelectorAll('.rem')]
      .map(r => [r.querySelector('.t').textContent.trim(), r.querySelector('.a').textContent.trim()])"""
    now = [
        ["Car loan payment overdue", "$410.00"],
        ["Electricity payment due today", "$95.00"],
    ]
    coming = [
        ["Home internet payment in 2 days", "$80.00"],
        ["Upcoming: Phone plan", "$45.00"],
    ]
    short = "$578.45 short this month. Bills not paid yet and savings need more"

    def look(host, width: int, where: str) -> None:
        at = host.frame.evaluate(BLOCKS)
        order = ["figure", "short", "urgent", "strip", "grid"]
        assert sorted(order, key=lambda n: at[n][0]) == order, (where, at)
        assert short in text_of(host, "#short-of-money"), where
        assert re.fullmatch(r"[-−]\$578\.45", text_of(host, "#money-available")), where
        assert host.frame.evaluate(rows, 0) == now, where
        assert host.frame.evaluate(rows, 1) == coming, where
        assert {"mbill overdue", "mbill", "mbill paid"} <= set(
            host.frame.evaluate(MARKS, ".mini")
        ), where
        # what is overspent or used up is not "MITA suggests"
        for group in groups(host):
            for row in group["rows"]:
                if not D(re.sub(r"[^0-9.]", "", row[1]) or 0) or "over" in row[1]:
                    assert group["by"] == "Nothing left", (where, group)
        fits(harness, host, where)
        keep(host, f"v9-short-{where.replace(' ', '-')}", full=True)
        if width != 390:
            accessible(host, where)
        open_full(host)
        assert short in text_of(host, "#short-of-money"), where
        top = host.frame.evaluate(
            "() => ['#short-of-money', '.reminders', '.calendar'].map(s => "
            "document.querySelector(s).getBoundingClientRect().top)"
        )
        assert top == sorted(top), (where, top)
        assert host.frame.evaluate(rows, 0) == now, where
        fits(harness, host, where + ", open")
        if width != 390:
            accessible(host, where + ", open")

    await asyncio.to_thread(
        each, harness, bridge, result, look, widths=(320, 390, 1280), themes=("light",)
    )


# --- a budget the income does not cover (2.13.2) ------------------------------------------------


async def test_a_budget_the_income_does_not_cover_is_never_drawn_as_a_right_one(
    mcp, seed
):
    """The income falls from $5,200.00 to $3,300.00 after December was saved
    with $3,710.00 of budgets, bills and savings: what is left is what the
    income leaves, $410.00 less than the limits still hold; what is missing is
    said above the month, on the picture too, with one button that asks
    ChatGPT to review the budget. No limit is drawn with more than there is."""
    harness = _harness()
    _user, m, token = await december(mcp, seed, 22)
    before = month_of((await shown(m, token))[1])
    assert before["income_shortfall"] is None
    await ok(m, token, "update_financial_profile", {"monthly_net_income": "3300.00"})
    bridge, result = await shown(m, token)
    month = month_of(result)
    summary, lacks = month["summary"], month["income_shortfall"]
    asked = D("1050.00") + D("1980.00") + D("500.00")
    assert (D(lacks["budget_asks_for"]), D(lacks["missing"])) == (asked, asked - 3300)
    uncovered = D(summary["not_covered_by_income"])
    assert uncovered > 0
    left = D(before["summary"]["left_to_spend"]) - uncovered
    assert D(summary["left_to_spend"]) == left > 0
    drawn = re.compile(r"\$([\d,]+\.\d\d) left")

    def look(host, width: int, where: str) -> None:
        at = host.frame.evaluate(BLOCKS)
        order = ["figure", "short", "strip", "grid"]
        assert sorted(order, key=lambda n: at[n][0]) == order, (where, at)
        assert text_of(host, "#money-available") == dollars(left), where
        assert "what your income leaves" in text_of(host, ".hero"), where
        assert text_of(host, "#budget-over-income") == lacks["say"], where
        assert "Bills not paid yet and savings need more" not in page_text(host)
        fits(harness, host, where)
        keep(host, f"v9-over-income-{where.replace(' ', '-')}", full=True)
        if width != 390:
            accessible(host, where)
        host.frame.click("#review-budget")
        host.settle(150)
        (asks,) = host.log()["messages"]
        assert asks["content"]["text"] == (
            "Help me review my budget for December 2026 in MITA. "
            "It asks for more than my monthly income."
        ), where
        open_full(host)
        assert text_of(host, "#budget-over-income") == lacks["say"], where
        host.frame.click("#calc-toggle")
        host.settle(200)
        rows = calc_rows(host)
        assert rows["− Not covered by your income"] == dollars(uncovered), where
        worked = [D(re.sub(r"[^0-9.]", "", value)) for value in list(rows.values())[:5]]
        assert list(rows)[5] == "= Left to spend", (where, rows)
        assert worked[0] - sum(worked[1:]) == left, (where, rows)
        # each limit's rest is its own; what they hold together is not there
        for place in ("#together", "#day-together"):
            assert host.frame.evaluate(
                "(s) => document.querySelector(s).textContent", place
            ) == (
                f"These budgets still hold {dollars(left + uncovered)} of their own "
                f"amounts together, and the month has {dollars(left)} left to spend "
                "for all of them."
            ), (
                where,
                place,
            )
        for amount in drawn.findall(page_text(host)):
            assert D(amount.replace(",", "")) <= left, (where, amount)
        assert lacks["say"] in host.log()["context"][-1]["content"][0]["text"], where
        fits(harness, host, where + ", open")
        keep(host, f"v9-over-income-open-{where.replace(' ', '-')}", full=True)
        if width != 390:
            accessible(host, where + ", open")
        if width == 390:
            texts = [f["t"] for f in export(host)]
            assert dollars(left) in texts, where
            said = f"asks for {dollars(lacks['missing'])} more than the monthly income"
            assert [t for t in texts if said in t], (where, texts)
            assert [t for t in texts if f"{dollars(uncovered)} the income" in t], where

    await asyncio.to_thread(
        each, harness, bridge, result, look, widths=(320, 390, 430, 1280)
    )


# --- spending the budget has no line for (2.13.2) ---------------------------------------------

OLD_LAYOUT = "laid out before MITA asked"
LINES = """() => [...document.querySelectorAll('.breakdown .line')].map(n => ({
  name: n.querySelector('.nm').textContent.trim(), amount: n.querySelector('.val').textContent.trim(),
  meta: n.querySelector('.meta').textContent.trim(), over: n.querySelector('.meta').classList.contains('over'),
  said: n.getAttribute('aria-label') || ''}))"""


def _drawn_line(host, name: str) -> dict:
    (line,) = [x for x in host.frame.evaluate(LINES) if x["name"] == name]
    return line


async def test_an_unplanned_expense_is_drawn_as_that(mcp, seed):
    """A flat tire, $60.00 of Transport on Dec 14 in a budget with no
    Transport line. The card says what was spent and where the money came
    from; it called the budget of December 1 an old one until 2.13.2."""
    harness = _harness()
    weekly = {"kind": "planned", "frequency": "weekly"}
    _user, m, token = await december(
        mcp,
        seed,
        14,
        lines=(("Yoga", "100.00", []),),
        patterns=[
            {
                "line": "groceries",
                "weekdays": ["saturday"],
                "typical_amount": "110.00",
                **weekly,
            },
            {
                "line": "dining out",
                "weekdays": ["friday"],
                "typical_amount": "70.00",
                **weekly,
            },
        ],
    )
    await spend(
        m,
        token,
        "2026-12-14",
        "60.00",
        category="transportation",
        merchant="Tire shop",
    )
    bridge, result = await shown(m, token)
    month = month_of(result)
    (line,) = [c for c in month["categories"] if c["category_label"] == "Transport"]
    assert (line["spending_type"], line["planned"]) == ("unplanned", "60.00")
    words = "not in the plan, $60.00 covered from other budgets"

    def look(host, width: int, where: str) -> None:
        assert OLD_LAYOUT not in page_text(host), where
        assert text_of(host, "#today-legacy") == "", where
        assert "Transport" not in unfolded(host, "#today-suggestions"), where
        host.frame.click("#mday-2026-12-14")
        host.settle(200)
        found = host.frame.evaluate(DAY)
        assert dict(found["sections"])["Recorded spending"] == [
            ["Transport", "$60.00", ""]
        ], (where, found)
        fits(harness, host, where)
        keep(host, f"v9-unplanned-{where.replace(' ', '-')}", full=True)
        accessible(host, where)
        open_full(host)
        assert OLD_LAYOUT not in page_text(host), where
        assert "dates ahead show what is scheduled" in text_of(host, "#grid-caption")
        drawn = _drawn_line(host, "Transport")
        assert (drawn["amount"], drawn["meta"], drawn["over"]) == (
            "$60.00 / $60.00",
            words,
            False,
        ), (where, drawn)
        assert drawn["said"] == (
            f"Transport: spent $60.00, {words}. Filter the calendar."
        ), where
        host.frame.click("#line-transportation")
        host.settle(250)
        banner = text_of(host, "#filter-banner")
        assert f"spent $60.00 this month · {words}" in banner, (where, banner)
        assert "left" not in banner, (where, banner)
        fits(harness, host, where + ", its line")
        keep(host, f"v9-unplanned-line-{where.replace(' ', '-')}", full=True)
        accessible(host, where + ", its line")

    await asyncio.to_thread(
        each, harness, bridge, result, look, widths=(320, 390, 1280), themes=("light",)
    )


async def test_a_month_that_really_is_old_still_says_so(mcp, seed):
    """October 2026 as the app laid it out before 2.7.0, with an expense it
    has no line for: the note names its own lines, the caption its old plan."""
    from tests_mcp import test_money_consistency as old

    harness = _harness()
    user = await old.base_month(seed)
    m = mcp.at(old.NOW)
    token = m.token(user)
    await old.spend(m, token, 19, "15.00", "transportation")
    bridge, result = await shown(m, token)

    def look(host, width: int, where: str) -> None:
        note = text_of(host, "#today-legacy")
        assert note.startswith("Groceries and Dining out: this month was laid out"), (
            where,
            note,
        )
        assert "Transport" not in note, where
        fits(harness, host, where)
        open_full(host)
        assert "dates ahead show MITA’s plan" in text_of(host, "#grid-caption"), where
        assert _drawn_line(host, "Transport")["meta"].startswith("not in the plan")
        fits(harness, host, where + ", open")
        keep(host, f"v9-old-month-{where.replace(' ', '-')}", full=True)

    await asyncio.to_thread(
        each, harness, bridge, result, look, widths=(320, 1280), themes=("light",)
    )


# --- no plan, a new account, a month that does not load ---------------------------------------


class Refusing(InProcessBridge):
    """The next month asked for by the component does not arrive: MITA
    refuses it (a real refusal), or the answer has no calendar in it."""

    answer = "refused"

    def call(self, tool: str, args: Optional[dict] = None) -> dict:
        if tool == "get_calendar_month":
            if self.answer == "empty":
                return {"content": [{"type": "text", "text": "ok"}]}
            args = {"year": 1200, "month": 1}
        return super().call(tool, args)


async def test_no_plan_and_a_month_that_does_not_load_are_said(mcp, seed):
    """Without a saved plan the card shows what was recorded and no invented
    total; an account with nothing at all says so; a month that does not
    load is an error in words, with the month on screen still there."""
    harness = _harness()
    user = await household(mcp, seed, answers=False)
    m = mcp.at(noon(2026, 12, 22))
    token = m.token(user)
    await spend(m, token, "2026-12-20", "23.40", category="groceries")
    bridge, result = await shown(m, token)
    assert month_of(result)["plan_status"] == "not_generated"
    blank = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    blank_bridge, nothing = await shown(m, m.token(blank))

    def look(spent: str):
        def check(host, width: int, where: str) -> None:
            assert text_of(host, "#money-available") == "", where
            hero = text_of(host, ".hero")
            assert "Recorded this month" in hero and spent in hero, (where, hero)
            assert "no saved plan for this month" in hero, (where, hero)
            assert host.frame.query_selector(".kpis") is None, where
            assert host.frame.query_selector("#today-suggestions") is None, where
            text = page_text(host)
            assert "No saved plan for December 2026" in text, (where, text)
            assert "MITA suggests" not in text and "Left to spend" not in text, where
            host.frame.click("#mday-2026-12-25")
            host.settle(150)
            found = host.frame.evaluate(DAY)
            assert found["empty"] == "No purchase or bill is planned for this date."
            assert "No spending period" not in found["text"], (where, found)
            fits(harness, host, where)
            keep(host, f"v9-no-plan-{spent}-{where.replace(' ', '-')}", full=True)
            if width == 320:
                accessible(host, where)

        return check

    each_ = dict(widths=(320, 1280), themes=("dark",))
    await asyncio.to_thread(each, harness, bridge, result, look("$23.40"), **each_)
    await asyncio.to_thread(
        each, harness, blank_bridge, nothing, look("$0.00"), **each_
    )

    failing = Refusing(asyncio.get_running_loop(), m, token)
    # a tool's own error text can be a validator's, with an address in it: the
    # component says it in its words
    raw = await asyncio.to_thread(failing.call, "get_calendar_month")
    assert raw["isError"] and "validation error" in raw["content"][0]["text"]
    said_when = {
        "refused": "MITA could not load that month. Try again in a moment.",
        "empty": "MITA's calendar data did not arrive for that month. "
        "Try again in a moment.",
    }

    def errors() -> None:
        with sync_playwright() as p:
            webkit = p.webkit.launch()
            try:
                host = open_card(harness, webkit, failing, result, 390)
                open_full(host)
                for answer, sentence in said_when.items():
                    failing.answer = answer
                    host.frame.click("#next-month")
                    host.wait_for("[role=alert]")
                    host.settle(200)
                    said = text_of(host, "[role=alert]").strip()
                    assert said == sentence, (answer, said)
                    assert "December 2026" in text_of(host, ".fhead .title"), answer
                    assert host.frame.query_selector("#day-2026-12-20"), answer
                    fits(harness, host, f"error, {answer}")
                accessible(host, "an error")
                keep(host, "v9-error-webkit-390")
                host.close()
            finally:
                webkit.close()

    await asyncio.to_thread(errors)

    # what MITA itself refuses with is said word for word
    await seed.bump_token_version(user)
    failing = InProcessBridge(asyncio.get_running_loop(), m, token)
    said_when = {"ended": "Your MITA session has ended. Reconnect MITA to continue."}
    await asyncio.to_thread(errors)


# --- a host with a wider font ---------------------------------------------------------------------


async def test_a_wider_host_font_cuts_nothing(mcp, seed):
    """The host's own font draws the component, and some are a fifth wider
    than Apple's: in the first CI run of v9 (Linux) a period's dates and "Ask
    ChatGPT to plan December" ran past their column at 320 px, which no run on
    a Mac had shown. A wide font asked for by name, on every machine: each
    state of the card and the open calendar, every list opened, nothing cut,
    no sideways page, and the month still within the first 600 px at 390."""
    harness = _harness()
    own = "--font-sans:ui-sans-serif,"
    assert calendar_html().count(own) == 1
    wide = calendar_html().replace(own, "--font-sans:Verdana,'DejaVu Sans',sans-serif,")
    _user, m, token = await december(mcp, seed, 22)
    bridge, result = await shown(m, token)

    def look(host, width: int, where: str) -> None:
        if width == 390:
            assert host.frame.evaluate(BLOCKS)["grid"][1] <= ON_FIRST_SCREEN, where
        fits(harness, host, where)
        host.frame.click("#view-all")
        host.settle(200)
        fits(harness, host, where + ", all of them")
        host.frame.click("#mday-2026-12-22")
        host.settle(200)
        unfolded(host, "#app")
        fits(harness, host, where + ", a day")
        open_full(host)
        unfolded(host, "#app")
        fits(harness, host, where + ", open")
        keep(host, f"v9-wide-font-{where.replace(' ', '-')}", full=True)

    some = dict(widths=(320, 390, 1280), themes=("light",), html=wide)
    await asyncio.to_thread(each, harness, bridge, result, look, **some)

    user = await household(mcp, seed, answers=False)
    bridge, result = await shown(m, m.token(user))
    assert month_of(result)["plan_status"] == "not_generated"

    def no_plan(host, width: int, where: str) -> None:
        assert "Ask ChatGPT to plan December" in page_text(host), where
        fits(harness, host, where + ", no plan")

    some["widths"] = (320,)
    await asyncio.to_thread(each, harness, bridge, result, no_plan, **some)


# --- the open calendar: a date's purchases, two calendars in one chat --------------------------------

RECORDED = """() => [...document.querySelectorAll('#recorded > .rows > li')].map(li => [
  li.querySelector('.who span span').textContent.trim(),
  li.querySelector('.amtc').textContent.trim(),
  (li.querySelector('.what') || {textContent: ''}).textContent.trim()])"""


class Listing(InProcessBridge):
    """The expenses behind the month do not arrive, or not all of them."""

    answer = "refused"

    def call(self, tool: str, args: Optional[dict] = None) -> dict:
        if tool != "list_transactions":
            return super().call(tool, args)
        if self.answer == "refused":
            return super().call(tool, {**(args or {}), "limit": 100000})
        got = super().call(tool, args)
        rows = got["structuredContent"]["transactions"]
        (one,) = [r for r in rows if r["merchant"] == "Chevron"]
        rows.remove(one)
        return got


async def test_an_open_date_lists_each_purchase_once(mcp, seed):
    """The open calendar said a date's spending twice — by category, then the
    same expenses again — and a "savings set aside on this date" that nobody
    set aside that day. Now one row per budget, with the expenses behind it by
    name; a bill's payment under Bills only. If the expenses do not arrive, or
    do not add up to MITA's figures, the amounts stand alone: no guess."""
    harness = _harness()
    more = ((15, "13.70", "Groceries", "Trader Joe's"),)
    _user, m, token = await december(mcp, seed, 22, more=more)
    known = await ok(m, token, "get_recurring_expenses")
    (internet,) = [
        i for i in known["scheduled_recurring"] if i["merchant"] == "Home internet"
    ]
    await spend(
        m,
        token,
        "2026-12-15",
        "80.00",
        category="subscriptions",
        merchant="Comcast",
        obligation_ref=internet["obligation_ref"],
    )
    bridge, result = await shown(m, token)
    month = month_of(result)
    of_day = {d["date"]: d for d in month["days"]}
    by_date: Dict[str, List[tuple]] = {}
    for day, amount, line, merchant in (*SPENT, *more):
        by_date.setdefault(f"2026-12-{day:02d}", []).append((line, amount, merchant))

    def detail(host, date: str) -> str:
        host.frame.click(f"#day-{date}")
        host.settle(150)
        return text_of(host, "#day-detail")

    def look(host, width: int, where: str) -> None:
        open_full(host)
        host.settle(300)
        for date, spent in by_date.items():
            text = detail(host, date)
            rows = host.frame.evaluate(RECORDED)
            lines = {line for line, _a, _m in spent}
            assert {r[0] for r in rows} == lines and len(rows) == len(lines), (
                where,
                rows,
            )
            for name, amount, words in rows:
                mine = [(a, who) for line, a, who in spent if line == name]
                assert amount == dollars(sum(D(a) for a, _who in mine)), (where, rows)
                said = (
                    mine[0][1]
                    if len(mine) == 1
                    else ", ".join(f"{who} {dollars(a)}" for a, who in reversed(mine))
                )
                assert sorted(words.replace(", ", " · ").split(" · ")) == sorted(
                    said.replace(", ", " · ").split(" · ") + ["from its monthly budget"]
                ), (where, words)
            for _line, _amount, merchant in spent:
                assert text.count(merchant) == 1, (where, date, text)
            # what is listed is what MITA counted on the date
            paid = {"2026-12-01": D("1900.00"), "2026-12-15": D("80.00")}.get(date, 0)
            total = sum(D(r[1].replace("$", "").replace(",", "")) for r in rows)
            assert total + paid == D(of_day[date]["spent"]), (where, date, rows)
        # a payment is the bill's, once: not a purchase of its category too
        text = detail(host, "2026-12-15")
        assert text.count("Comcast") == 1 and text.count("Home internet") == 1, text
        assert "Bills recorded on this date" in text, (where, text)
        rent = detail(host, "2026-12-01")
        assert host.frame.evaluate(RECORDED) == [], (where, rent)
        assert "Bills due on this date" in rent and "$1,900.00" in rent, (where, rent)
        # savings are the month's; no date holds a share of them
        for date in ("2026-12-15", "2026-12-20", "2026-12-24"):
            assert "avings" not in detail(host, date), (where, date)
        fits(harness, host, where)

    some = dict(widths=(390, 1280), themes=("light",))
    await asyncio.to_thread(each, harness, bridge, result, look, **some)

    partial = Listing(asyncio.get_running_loop(), m, token)

    def without(host, width: int, where: str) -> None:
        open_full(host)
        host.settle(300)
        text = detail(host, "2026-12-15")
        rows = host.frame.evaluate(RECORDED)
        assert sorted(rows) == [
            ["Fuel", "$38.20", "from its monthly budget"],
            ["Groceries", "$75.10", "from its monthly budget"],
        ], (where, rows)
        assert "Safeway" not in text and "Comcast" not in text, (where, text)
        if partial.answer == "refused":
            assert "What did I spend on Dec 15?" in text, (where, text)
            assert host.frame.query_selector("#date-expenses") is None, where
        else:
            assert "3 expenses on this date" in text, (where, text)
            listed = unfolded(host, "#recorded")
            assert "Safeway" in listed and "Comcast" in listed, (where, listed)
        fits(harness, host, where)

    some["widths"] = (390,)
    for partial.answer in ("refused", "one missing"):
        await asyncio.to_thread(each, harness, partial, result, without, **some)


async def test_two_calendars_in_one_chat_do_not_mix(mcp, seed):
    """Two calendars of the same month stay open in a chat. Each keeps its own
    date and month; an expense recorded after them is in a new calendar at
    once and in an old one as soon as it loads the month again — its amounts
    and the expenses behind them together."""
    harness = _harness()
    _user, m, token = await december(mcp, seed, 22)
    bridge, result = await shown(m, token)
    left = month_of(result)["summary"]["left_to_spend"]
    loop = asyncio.get_running_loop()

    def record() -> dict:
        said = dict(budget_line="Fuel", merchant="Arco")
        asyncio.run_coroutine_threadsafe(
            spend(m, token, "2026-12-22", "45.00", **said), loop
        ).result(60)
        return bridge.call("show_financial_calendar", {})

    def run() -> None:
        with sync_playwright() as p:
            for name in ENGINES:
                engine = getattr(p, name).launch()
                first = open_card(harness, engine, bridge, result, 390)
                second = open_card(harness, engine, bridge, result, 390)
                first.frame.click("#mday-2026-12-15")
                second.frame.click("#mday-2026-12-28")
                first.settle(200)
                assert "$38.20" in text_of(first, "#inline-day"), name
                assert "Home internet" in text_of(second, "#inline-day"), name
                open_full(first)
                first.frame.click("#day-2026-12-22")
                first.settle(300)
                assert "Arco" not in text_of(first, "#day-detail"), name
                before = text_of(first, "#money-available")
                # recorded in the chat; a calendar shown now has it
                now = record()
                fresh = month_of(now)["summary"]["left_to_spend"]
                third = open_card(harness, engine, bridge, now, 390)
                assert text_of(third, "#money-available") == dollars(fresh), name
                # the open ones are not changed behind the user's back …
                assert text_of(first, "#money-available") == before, name
                assert text_of(second, "#money-available") == before, name
                # … and are right once the month is loaded again
                first.frame.click("#next-month")
                wait_title(first, "January 2027")
                first.frame.click("#this-month")
                wait_title(first, "December 2026")
                first.frame.click("#day-2026-12-22")
                first.settle(400)
                assert text_of(first, "#money-available") == dollars(fresh), name
                (fuel,) = [r for r in first.frame.evaluate(RECORDED) if r[0] == "Fuel"]
                assert "Arco" in fuel[2], (name, fuel)
                assert first.frame.query_selector("#date-expenses") is None, name
                # the second kept its own date
                assert "Home internet" in text_of(second, "#inline-day"), name
                for host in (first, second, third):
                    fits(harness, host, name)
                    no_console_error(host)
                    host.close()
                engine.close()

    await asyncio.to_thread(run)
    after = month_of(await asyncio.to_thread(bridge.call, "show_financial_calendar"))
    spent = D(left) - D(after["summary"]["left_to_spend"])
    assert spent == D("45.00") * len(ENGINES)


# --- six weeks, large sums, long names -----------------------------------------------------------

LONG = (
    ("Kids’ after-school clubs & weekend camps", "12345.67", []),
    ("Продукты и хозяйственные товары", "18250.50", ["groceries"]),
    ("Fuel for both cars", "10480.00", ["transport gas"]),
    ("Restaurants, coffee & takeout w/ friends", "11999.99", ["dining out", "coffee"]),
    ("Home renovation: kitchen and 2 bathrooms", "24000.00", []),
    ("Clothing", "10100.10", ["clothing"]),
    ("Travel", "15750.75", []),
    ("Gifts for the whole extended family", "10999.00", []),
)


async def test_six_weeks_large_sums_and_long_names_are_whole(mcp, seed):
    """January 2027 takes six rows of weeks; a household with $185,000 a
    month and 40-character budget names, one of them in Cyrillic: every
    amount to the cent and every name whole at 320 px, in both engines."""
    harness = _harness()
    user, m, token = await december(mcp, seed, 22)
    m = mcp.at(noon(2027, 1, 12))
    token = m.token(user)
    await save(m, token, month="2027-01")
    await spend(m, token, "2027-01-08", "41.00", budget_line="Fuel")
    six, january = await shown(m, token)

    def weeks(host, width: int, where: str) -> None:
        tops = host.frame.evaluate(
            "() => [...new Set([...document.querySelectorAll('.mini .mcell[data-date]')]"
            ".map(c => Math.round(c.getBoundingClientRect().top)))].length"
        )
        assert tops == 6, (where, tops)
        assert "January 2027" in text_of(host, ".title"), where
        fits(harness, host, where)
        keep(host, f"v9-six-weeks-{where.replace(' ', '-')}", full=True)

    await asyncio.to_thread(
        each, harness, six, january, weeks, widths=(320, 390, 1280), themes=("light",)
    )

    rich = await household(
        mcp,
        seed,
        bills=(
            ("Mortgage and homeowners association dues", "14250.00", "mortgage", 28),
        ),
        monthly_net_income="185000.00",
        monthly_savings_target="25000.00",
    )
    m = mcp.at(noon(2026, 12, 1))
    await save(m, m.token(rich), LONG)
    m = mcp.at(noon(2026, 12, 22))
    token = m.token(rich)
    await spend(m, token, "2026-12-05", "10480.55", budget_line=LONG[1][0])
    await spend(m, token, "2026-12-22", "2718.28", budget_line=LONG[4][0])
    bridge, result = await shown(m, token)
    summary = month_of(result)["summary"]

    def large(host, width: int, where: str) -> None:
        text = page_text(host)
        for figure in ("left_to_spend", "total_spent", "commitments_reserved"):
            assert dollars(summary[figure]) in text, (where, figure)
        host.frame.click("#view-all")
        host.settle(200)
        rows = [r for g in groups(host, "#today-periods") for r in g["rows"]]
        listed = {r[0].rsplit(" · ", 1)[0]: r[1] for r in rows}
        assert listed == {
            w["line_label"]: f"{dollars(w['remaining'])} left"
            for w in month_of(result)["windows"]["items"]
            if w["active_today"]
        }, where
        assert set(listed) == {name for name, _amount, _r in LONG}, where
        fits(harness, host, where)
        keep(host, f"v9-large-{where.replace(' ', '-')}", full=True)
        host.frame.click("#mday-2026-12-22")
        host.settle(200)
        day = text_of(host, "#inline-day")
        assert LONG[4][0] in day and "$2,718.28" in day, (where, day)
        fits(harness, host, where + ", a day")
        open_full(host)
        fits(harness, host, where + ", open")

    await asyncio.to_thread(
        each,
        harness,
        bridge,
        result,
        large,
        widths=(320, 390, 1280),
        themes=("light",),
    )


# --- today from another month, the keyboard, the image ----------------------------------------------


async def test_today_is_one_tap_away_and_the_keyboard_reaches_every_date(mcp, seed):
    """A calendar opened on January comes back to today by "Today, Dec 22"
    and opens that day; arrows, Home, End, Enter and Escape work on the
    grid, and focus stays on the date; the open calendar's own Today does the
    same."""
    harness = _harness()
    _user, m, token = await december(mcp, seed, 22)
    bridge, january = await shown(m, token, year=2027, month=1)
    assert month_of(january)["month_position"] == "future"
    active = "() => document.activeElement.id"

    def run() -> None:
        with sync_playwright() as p:
            for name, width in (("webkit", 390), ("chromium", 1280)):
                engine = getattr(p, name).launch()
                try:
                    where = f"{name} {width}"
                    host = open_card(harness, engine, bridge, january, width)
                    assert "January 2027" in text_of(host, ".title"), where
                    pill = host.frame.get_attribute("#go-today", "aria-label")
                    assert pill == "Today, Dec 22: show it", (where, pill)
                    host.frame.click("#go-today")
                    host.wait_for("#mday-2026-12-22")
                    host.settle(300)
                    assert "December 2026" in text_of(host, ".title"), where
                    found = host.frame.evaluate(DAY)
                    assert found and "December 22" in found["title"], (where, found)
                    # the keyboard, from today
                    host.frame.click("#show-suggestions")
                    host.settle(150)
                    assert host.frame.evaluate(active) == "mday-2026-12-22", where
                    press = host.page.keyboard.press
                    for pressed, lands in (
                        ("ArrowRight", 23),
                        ("ArrowDown", 30),
                        ("ArrowUp", 23),
                        ("Home", 20),
                        ("End", 26),
                        ("ArrowLeft", 25),
                    ):
                        press(pressed)
                        assert host.frame.evaluate(active) == f"mday-2026-12-{lands}", (
                            where,
                            pressed,
                        )
                    press("Enter")
                    host.settle(200)
                    found = host.frame.evaluate(DAY)
                    assert found and "December 25" in found["title"], (where, found)
                    assert host.frame.evaluate(active) == "mday-2026-12-25", where
                    press("Escape")
                    host.settle(200)
                    assert host.frame.evaluate(DAY) is None, where
                    assert host.frame.evaluate(active) == "mday-2026-12-25", where
                    # the names a screen reader gets
                    roles = host.frame.evaluate(
                        "() => ({grid: document.querySelector('.mini').getAttribute('role'),"
                        " name: document.querySelector('.mini').getAttribute('aria-label'),"
                        " days: document.querySelectorAll('.mini [role=gridcell]').length,"
                        " stops: document.querySelectorAll('.mini [tabindex=\"0\"]').length,"
                        " heads: [...document.querySelectorAll('.mini [role=columnheader]')]"
                        ".map(h => h.getAttribute('aria-label'))})"
                    )
                    assert roles["grid"] == "grid" and roles["days"] == 31, roles
                    assert "December 2026" in roles["name"], roles
                    assert roles["stops"] == 1, roles
                    assert roles["heads"][0] == "Sunday" and len(roles["heads"]) == 7
                    # the open calendar, a month away, and back
                    open_full(host)
                    host.frame.click("#next-month")
                    wait_title(host, "January 2027")
                    host.settle(200)
                    host.frame.click("#this-month")
                    wait_title(host, "December 2026")
                    host.settle(300)
                    detail = text_of(host, "#day-detail")
                    assert re.match(r"Tuesday,? December 22", detail), (where, detail)
                    no_console_error(host)
                    host.close()
                finally:
                    engine.close()

    await asyncio.to_thread(run)


DRAWN = """() => {
  window.__dashes = []; window.__words = 0;
  const dash = CanvasRenderingContext2D.prototype.setLineDash;
  CanvasRenderingContext2D.prototype.setLineDash = function (d) {
    window.__dashes.push(d); return dash.apply(this, arguments);
  };
}"""


async def test_the_saved_image_has_mitas_logo_and_no_dashes(mcp, seed):
    """ "Save as PNG" from the card: the master logo (its mark and its word,
    as vectors), the month in dollars, no dashed box, no suggestion or period
    in it, and the two files of two calendars are the same month."""
    harness = _harness()
    _user, m, token = await december(mcp, seed, 22)
    bridge, result = await shown(m, token)
    summary = month_of(result)["summary"]

    def run() -> None:
        with sync_playwright() as p:
            for name in ENGINES:
                engine = getattr(p, name).launch()
                try:
                    host = open_card(harness, engine, bridge, result, 390)
                    host.frame.evaluate(DRAWN)
                    texts = [f["t"] for f in export(host)]
                    assert host.frame.evaluate("() => window.__dashes") == [], name
                    assert "MITA" not in texts and "Financial calendar" in texts
                    assert "December 2026" in texts, texts
                    for figure in ("total_planned", "total_spent", "left_to_spend"):
                        assert dollars(summary[figure]) in texts, (name, figure)
                    assert not [t for t in texts if "uggest" in t or "eriod" in t]
                    image = Image.open(io.BytesIO(host.downloads[-1])).convert("RGB")
                    lockup = image.crop((60, 60, 200, 116))
                    colours: Dict[tuple, int] = {}
                    for count, colour in lockup.getcolors(60_000):
                        colours[colour] = count
                    # the word in navy beside the mark's four brand colours
                    for brand in (
                        (0x19, 0x3C, 0x57),
                        (0x6B, 0x73, 0xFF),
                        (0xF4, 0x43, 0x36),
                        (0x14, 0xB8, 0xA6),
                        (0xFF, 0xD2, 0x5F),
                    ):
                        near = sum(
                            n
                            for c, n in colours.items()
                            if all(abs(a - b) <= 4 for a, b in zip(c, brand))
                        )
                        assert near > 60, (name, brand, near)
                    no_console_error(host)
                    host.close()
                finally:
                    engine.close()

    await asyncio.to_thread(run)


def test_the_browsers_are_required_in_ci() -> None:
    """This file is part of the required rendered checks: it imports the
    module that turns a missing browser into a failure in CI."""
    import os

    if os.environ.get("MITA_RENDERING_REQUIRED") != "1":
        pytest.skip("only where the rendered checks are required (MCP CI)")
    with sync_playwright() as p:
        for name in ENGINES:
            getattr(p, name).launch().close()

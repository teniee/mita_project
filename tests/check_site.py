#!/usr/bin/env python3
"""Check public/ in real browsers, without the network.

    python3 tests/check_site.py [--axe axe.min.js] [--shots DIR] [--base URL]

Every request the pages make is answered here: mitafinance.com from public/
(or from --base, a local web server), the waitlist API by a mock. Any other
address is a failure. So the real site and the real waitlist are never
touched, and the form can be tested as if it were live.
Needs Playwright with Chromium and WebKit.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

PUBLIC = Path(__file__).resolve().parents[1] / "public"
SITE = "https://mitafinance.com"
API = "https://mita-production-production.up.railway.app"
PAGES = ("/", "/privacy", "/terms", "/support")
WIDTHS = (320, 360, 390, 430, 600, 768, 1024, 1280, 1440)

failures: list[str] = []
passed = 0


def check(ok: bool, what: str) -> None:
    global passed
    if ok:
        passed += 1
    else:
        failures.append(what)


class Net:
    """Answers for the whole internet, and remembers what was asked."""

    def __init__(self, base: str | None) -> None:
        self.base = base
        self.foreign: list[str] = []
        self.posts: list[dict] = []
        self.answer: tuple[int, dict] | None = (200, {})

    def handle(self, route) -> None:
        request = route.request
        url = request.url
        if url.startswith(API):
            if request.method == "OPTIONS":
                route.fulfill(status=204, headers=CORS)
                return
            self.posts.append(json.loads(request.post_data or "{}"))
            if self.answer is None:
                route.abort()
                return
            status, body = self.answer
            route.fulfill(
                status=status,
                headers=CORS,
                content_type="application/json",
                body=json.dumps(body),
            )
        elif re.match(r"https://(www\.|preview\.)?mitafinance\.com/", url):
            path = re.sub(r"^https://[^/]+", "", url)
            route.fulfill(**(self.fetch(path) if self.base else self.file(path)))
        elif url.startswith("data:"):
            route.continue_()
        else:
            self.foreign.append(url)
            route.abort()

    def file(self, path: str) -> dict:
        name = path.split("?")[0].split("#")[0].strip("/")
        target = PUBLIC / name
        if target.is_dir():
            target = target / "index.html"
        status = 200 if target.is_file() else 404
        target = target if status == 200 else PUBLIC / "404.html"
        kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        return {"status": status, "body": target.read_bytes(), "content_type": kind}

    def fetch(self, path: str) -> dict:
        class Stay(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args):
                return None

        try:
            got = urllib.request.build_opener(Stay).open(self.base + path)
        except urllib.error.HTTPError as error:
            got = error
        headers = {
            k: v.replace(self.base, SITE)
            for k, v in got.headers.items()
            if k.lower() not in ("content-length", "transfer-encoding", "connection")
        }
        return {"status": got.status, "headers": headers, "body": got.read()}


CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-headers": "content-type",
}
JOINED = {
    "effective_position": 12,
    "total_signups": 345,
    "referral_link": f"{SITE}?ref=A1B2C3D4",
    "ref_code": "A1B2C3D4",
}

# What sticks out of the page, and what is cut inside a box that hides it.
OVERFLOW = """() => {
  const wide = document.documentElement.scrollWidth - innerWidth;
  const out = [];
  if (wide > 0) for (const e of document.querySelectorAll('body *')) {
    const r = e.getBoundingClientRect();
    if (r.right > innerWidth + 1 && !e.closest('.t-view,.orb,.orb-cta'))
      out.push(e.tagName + '.' + e.className + ' ' + Math.round(r.right));
  }
  const cut = [];
  for (const e of document.querySelectorAll('h1,h2,h3,p,a,button,td,th,li,strong,b,span,summary,label')) {
    if (e.closest('.t-view,.sr,[hidden],.confetti-wrap,.phone')) continue;
    if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== 'inline')
      cut.push(e.tagName + '.' + e.className + ' "' + e.textContent.trim().slice(0, 40) + '"');
  }
  for (const e of document.querySelectorAll('.phone button, .phone p, .phone b, .phone li, .phone h2')) {
    if (e.closest('[hidden]')) continue;
    if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== 'inline')
      cut.push('phone ' + e.className + ' "' + e.textContent.trim().slice(0, 30) + '"');
  }
  return {wide, out: out.slice(0, 5), cut: cut.slice(0, 5)};
}"""


def open_page(browser, net: Net, path: str, host: str = SITE, **options) -> Page:
    context = browser.new_context(**{"viewport": {"width": 1280, "height": 900}} | options)
    context.route("**/*", net.handle)
    page = context.new_page()
    page.problems = []
    page.on(
        "console",
        lambda m: page.problems.append(m.text) if m.type == "error" else None,
    )
    page.on("pageerror", lambda e: page.problems.append(str(e)))
    page.goto(host + path)
    page.evaluate("document.fonts.ready")
    return page


def show_all(page: Page) -> None:
    """Everything that appears on scrolling, at once."""
    page.evaluate(
        "document.querySelectorAll('.wait').forEach(e => e.classList.remove('wait'))"
    )
    page.wait_for_timeout(650)


def check_layout(browser, name, net, axe, shots, paths) -> None:
    for path in paths:
        for width in WIDTHS:
            page = open_page(
                browser, net, path, viewport={"width": width, "height": 860}
            )
            show_all(page)
            seen = page.evaluate(OVERFLOW)
            where = f"{name} {path} {width}px"
            check(seen["wide"] <= 0, f"{where}: wider than the screen {seen}")
            check(not seen["cut"], f"{where}: cut text {seen['cut']}")
            expected = path == "/404-page"
            problems = [p for p in page.problems if not (expected and "404" in p)]
            check(not problems, f"{where}: console {problems}")
            if axe and width in (320, 390, 1280):
                page.evaluate(axe)
                result = page.evaluate(
                    "axe.run(document, {resultTypes: ['violations']})"
                )
                found = [
                    (v["id"], [n["target"] for n in v["nodes"]][:3])
                    for v in result["violations"]
                ]
                check(not found, f"{where}: axe {found}")
            if shots and name == "chromium" and width in (390, 1440):
                stem = path.strip("/") or "home"
                page.screenshot(path=str(shots / f"{stem}-{width}.png"), full_page=True)
            page.context.close()


def check_links(browser, net: Net) -> None:
    ids: dict[str, set[str]] = {}
    links: dict[str, list[str]] = {}
    for path in PAGES:
        page = open_page(browser, net, path)
        ids[path] = set(page.evaluate("[...document.querySelectorAll('[id]')].map(e=>e.id)"))
        links[path] = page.evaluate(
            "[...document.querySelectorAll('a[href]')].map(e=>e.getAttribute('href'))"
        )
        check(page.locator("h1").count() == 1, f"{path}: one main heading")
        page.context.close()
    for path, hrefs in links.items():
        for href in hrefs:
            if href.startswith(("mailto:", "https://")):
                continue
            target, _, anchor = href.partition("#")
            target = target or path
            check(target in ids, f"{path}: link to {href}")
            check(not anchor or anchor in ids.get(target, set()), f"{path}: {href}")
    footer = {"/privacy", "/terms", "/support"}
    for path in PAGES:
        check(footer <= set(links[path]), f"{path}: footer links")


def join(page: Page, form: str, email: str) -> None:
    page.fill(f"#{form} input", email)
    page.click(f"#{form} button")


def check_waitlist(browser, name: str, net: Net) -> None:
    for slot, p in (("hero", "h"), ("cta", "c")):
        net.posts.clear()
        page = open_page(browser, net, "/?ref=FRIEND01")
        err = page.locator(f'[data-err="{slot}"]')
        check("invited" in page.inner_text("#badgeText"), f"{name} {slot}: invited badge")
        page.click(f"#{slot}Form button")
        check("Enter your email" in err.inner_text(), f"{name} {slot}: empty")
        join(page, f"{slot}Form", "not an address")
        check("doesn’t look like" in err.inner_text(), f"{name} {slot}: bad address")
        check(not net.posts, f"{name} {slot}: nothing sent before a good address")
        for answer, words in (
            ((409, {}), "already on the waitlist"),
            ((422, {}), "doesn’t look like"),
            ((429, {}), "Too many tries"),
            ((500, {}), "Something went wrong"),
            (None, "No connection"),
        ):
            net.answer = answer
            join(page, f"{slot}Form", "sam@example.com")
            page.wait_for_function(
                "([s, w]) => document.querySelector(`[data-err=\"${s}\"]`)"
                ".textContent.includes(w)",
                arg=[slot, words],
            )
            check(
                page.locator(f"#{slot}Form button.loading").count() == 0,
                f"{name} {slot}: button is free after {answer}",
            )
        net.posts.clear()
        net.answer = (200, JOINED)
        join(page, f"{slot}Form", "sam@example.com")
        page.wait_for_selector(f"#{slot}Success:not([hidden])")
        check(
            net.posts == [{"email": "sam@example.com", "ref_code": "FRIEND01"}],
            f"{name} {slot}: sent {net.posts}",
        )
        check(page.inner_text(f"#{p}Pos") == "#12", f"{name} {slot}: position")
        check(page.inner_text(f"#{p}Total") == "345", f"{name} {slot}: total")
        check(page.inner_text(f"#{p}Link") == JOINED["referral_link"], f"{name}: link")
        check(not page.is_visible(f"#{slot}FormWrap"), f"{name} {slot}: form is gone")
        check(page.url.endswith("/?ref=A1B2C3D4"), f"{name} {slot}: address {page.url}")
        check(page.locator(".cp").count() > 0, f"{name} {slot}: confetti")
        page.click(f'[data-copy="{p}Link"]')
        page.wait_for_function(
            "id => document.querySelector(`[data-copy=\"${id}\"]`)"
            ".textContent.startsWith('Copied')",
            arg=f"{p}Link",
        )
        page.problems = [
            x for x in page.problems if "Failed to load" not in x and "status of" not in x
        ]
        check(not page.problems, f"{name} {slot}: console {page.problems}")
        page.context.close()
    net.posts.clear()
    page = open_page(browser, net, "/", host="https://preview.mitafinance.com")
    join(page, "heroForm", "sam@example.com")
    check("Nothing was sent" in page.inner_text('[data-err="hero"]'), f"{name}: preview")
    check(not net.posts, f"{name}: a preview sends nothing")
    page.context.close()


SUMS = """() => {
  const cents = s => Math.round(parseFloat(s.replace(/[$,]/g, '')) * 100);
  let total = 0;
  document.querySelectorAll('.cal-grid .d').forEach(b => {
    const m = b.getAttribute('aria-label').match(/\\$[\\d,.]+/);
    if (m) total += cents(m[0]);
  });
  return total;
}"""


def check_phone(browser, name: str, net: Net) -> None:
    page = open_page(browser, net, "/")
    for income, bills, savings in (
        (5000, 1500, 500),
        (4200, 1400, 0),
        (3333.33, 1111.11, 222.22),
        (900, 0, 100),
        (125000, 40000, 25000),
        (1000000, 1, 1),
    ):
        page.fill("#obIncome", str(income))
        page.fill("#obFixed", str(bills))
        page.fill("#obSav", str(savings))
        page.click(".ph-go")
        page.wait_for_selector(".cal-grid .d")
        total = page.evaluate(SUMS)
        want = round((income - savings) * 100)
        check(total == want, f"{name} phone {income}: days {total} of {want}")
        seen = page.evaluate(OVERFLOW)
        check(not seen["cut"], f"{name} phone {income}: {seen['cut']}")
        page.click("text=Change numbers")
    for income, bills, savings, words in (
        (1000, 900, 200, "$100.00 more than your income"),
        (1000, 900, 100, "take all of your income"),
        (0, 0, 0, "Enter your monthly income"),
    ):
        page.fill("#obIncome", str(income))
        page.fill("#obFixed", str(bills))
        page.fill("#obSav", str(savings))
        page.click(".ph-go")
        check(words in page.inner_text("#obErr"), f"{name} phone: {words}")
    page.fill("#obIncome", "5000")
    page.fill("#obFixed", "1500")
    page.fill("#obSav", "500")
    page.press("#obSav", "Enter")
    page.wait_for_selector("#day1")
    page.focus("#day1")
    page.keyboard.press("Enter")
    check("Rent" in page.inner_text("#phPanel"), f"{name} phone: the 1st by keyboard")
    check(
        page.evaluate("document.activeElement.id") == "dayH", f"{name} phone: focus moves"
    )
    page.evaluate("mitaBack()")
    check(page.is_visible("#phCal"), f"{name} phone: mitaBack")
    check(page.evaluate("document.activeElement.id") == "day1", f"{name}: focus back")
    page.evaluate("mitaDay(5)")
    check("Other bills" in page.inner_text("#phPanel"), f"{name} phone: mitaDay")
    check(not page.problems, f"{name} phone: console {page.problems}")
    page.context.close()


def check_motion_and_no_script(browser, name: str, net: Net) -> None:
    page = open_page(browser, net, "/", reduced_motion="reduce")
    running = page.evaluate(
        "document.getAnimations().filter(a => a.playState === 'running').length"
    )
    check(running == 0, f"{name}: {running} animations with reduced motion")
    check(page.locator(".wait").count() == 0, f"{name}: nothing hidden")
    page.context.close()

    page = open_page(browser, net, "/")
    page.click("#tBtn")
    state = page.evaluate("getComputedStyle(document.querySelector('.t-track')).animationPlayState")
    check(state == "paused", f"{name}: the moving line can be stopped ({state})")
    page.context.close()

    context = browser.new_context(java_script_enabled=False)
    context.route("**/*", net.handle)
    page = context.new_page()
    page.goto(SITE + "/")
    check(page.locator("#heroForm button").is_disabled(), f"{name}: no script, no form")
    check(page.locator("#heroFormWrap noscript p").is_visible(), f"{name}: and says why")
    check(page.locator(".feat-card").first.is_visible(), f"{name}: cards without script")
    context.close()


def check_keyboard(browser, net: Net) -> None:
    page = open_page(browser, net, "/")
    page.keyboard.press("Tab")
    check(
        page.evaluate("document.activeElement.getAttribute('href')") == "#main",
        "the first Tab stop skips to the content",
    )
    seen = set()
    for _ in range(80):
        page.keyboard.press("Tab")
        ring = page.evaluate(
            """() => { const e = document.activeElement; if (!e || e === document.body) return null;
              const s = getComputedStyle(e), p = e.closest('.form-shell,.ph-iw');
              const o = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0;
              const b = p && getComputedStyle(p).boxShadow !== 'none';
              return [e.tagName + '#' + e.id + ' ' + (e.textContent || '').trim().slice(0, 24), o || !!b]; }"""
        )
        if ring:
            seen.add(ring[0])
            check(ring[1], f"focus is visible on {ring[0]}")
    check(len(seen) > 20, f"the keyboard reaches the page ({len(seen)} stops)")
    page.context.close()


def part(job: tuple) -> tuple[int, list[str], list[str]]:
    name, what, base, axe, shots = job
    net = Net(base)
    with sync_playwright() as play:
        browser = getattr(play, name).launch()
        if what == "behavior":
            check_waitlist(browser, name, net)
            check_phone(browser, name, net)
            check_motion_and_no_script(browser, name, net)
            if name == "chromium":
                check_links(browser, net)
                check_keyboard(browser, net)
        else:
            check_layout(browser, name, net, axe, shots, what)
        browser.close()
    return passed, failures, net.foreign


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--axe", type=Path)
    parser.add_argument("--shots", type=Path)
    parser.add_argument("--base", help="a local web server that serves public/")
    options = parser.parse_args()
    if options.base and not re.match(r"http://(127\.0\.0\.1|localhost)[:/]", options.base):
        parser.error("--base must be this computer")
    axe = options.axe.read_text(encoding="utf-8") if options.axe else None
    if options.shots:
        options.shots.mkdir(parents=True, exist_ok=True)
    base = options.base and options.base.rstrip("/")
    whats = ("behavior", PAGES[:2], PAGES[2:] + ("/404-page",))
    jobs = [
        (name, what, base, axe, options.shots)
        for name in ("chromium", "webkit")
        for what in whats
    ]
    good, bad, foreign = 0, [], set()
    # One process per job: check() counts in its own process.
    with ProcessPoolExecutor(3, mp_context=get_context("spawn"), max_tasks_per_child=1) as pool:
        for ok, wrong, others in pool.map(part, jobs):
            good, bad = good + ok, bad + wrong
            foreign |= set(others)
    if foreign:
        bad.append(f"requests to other addresses: {sorted(foreign)}")
    for what in bad:
        print("FAIL", what)
    print(f"{good} checks passed, {len(bad)} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

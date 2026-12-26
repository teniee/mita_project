#!/usr/bin/env python3
"""MITA 2.12 to 2.14 smoke test against a RUNNING MCP service, over real HTTP.

    python scripts/mcp/smoke_release_212.py --base-url https://<staging-host> \\
        [--expect-commit <40-hex sha>] [--database-url postgresql://...]

Owner brief 2026-12-19 (§3–§6): with TWO new fictional US accounts and real
OAuth sign-ups (no account is ever looked up or touched by another path),
through the public endpoints:

* the build: ``/health`` ok, version 2.15.0, schema revision 0050, the
  component URI v11 and its SHA-256 equal to this checkout's, the tool list's
  digest equal to this checkout's AND to the digest of the list a client
  receives, ``initialize.serverInfo`` 2.15.0, the four new tools with their
  annotations, the arguments ``only_this_month`` and ``forget_us_state`` as a
  client is offered them, the v11 component plus the earlier v10 / v9 / v8 / v7 / v5
  addresses (serving the same component), ``show_financial_calendar`` bound to
  v11 only;
* onboarding: a preliminary plan is never saved without the user's
  choice; one saved bill does not complete the setup;
* US amounts: California, one person, $78,000 before tax — groceries
  331.00, dining out 204.00, clothing 85.00 (BLS CE 2025, the middle income
  group × √(1/2.5) × California's price parity ÷ 12), the state's second
  fifth; provisional in 2027, MITA's own shares from 2028;
* periods in the current month from the day the plan was first saved,
  adding up to the line, an earlier-spending question (none on the 1st);
  no average by default; an expense of 42.00 (158.00 left), changed to
  45.00 (155.00), deleted (200.00), the same on status, forecast, summary,
  calendar and spending-now after each change;
* next month: four weekly periods of 50.00; the user's own 40 / 65 / 45 / 50
  kept exactly; 199.99 refused; reset, reject, limit only, accept;
* the review of a saved payment: not_mine keeps the saved reserve until a
  corrected plan is saved, a retry replays, a stale review is refused, a
  linked payment is never orphaned by stop_from, correct, undo, never shown
  as paid; another user can neither find the payment nor use the review;
* no plan and 360.00 spent: 360.00 spent, nothing "left", no false deficit;
* 2.13: Fuel four times a month instead of no dates is named as that, with its
  amount unchanged and no bill blamed; the next month names the line it
  continues, and asks what the amount was for only when the plan began after
  the month's first week; 5,200.00 a month, a 5,000.00 payment and a goal of
  500.00 are refused, 300.00 over, with the goal unchanged;
* a one-time cost (Winter tires, 120.00, this month only) is in this month's
  saved plan and in neither next month's preview nor its saved plan;
* a new connection (reconnect) sees the same answer;
* 2.13.1: the US state is forgotten alone, on request, and stays forgotten:
  the rest of the profile and the saved month are the same, a second request
  changes nothing, a state and its deletion together are refused, the next
  preview names no state and rests on MITA's own shares;
* 2.13.2: a $5 coffee on every working day is in the budget with its days, a
  coffee without a price is asked about, one is recorded on the Coffee line;
  60.00 of Transport in a budget without such a line is spending with no
  budget line, never "laid out before MITA asked", and deleting both brings
  the month back to the last field;
* 2.13.2: next month's budget counts its own working days for that coffee and
  for a line of the user's own that counts its purchases, while a limit stays;
  "Fuel" is one line, never MITA's beside it; a line called like a saved
  payment is refused;
* 2.13.2: an income that falls below the saved budget is answered with what is
  missing, to the cent, by the write itself and by every answer that says what
  is left; all of them leave exactly what the income leaves after the payment
  and the savings, the saved budget keeps every amount, and it is not called on
  track; the same with an income of 0; the old income brings the month back to
  the last field;
* 2.14: every budget has one amount, and the budgets add up to what is left in
  the month in every answer; an average counts today and is given only when
  asked for; 60.00 spent in no budget is said once, as the reason the budgets
  have less, and is gone with the expense; an expense recorded as Gas names the
  Fuel budget it came out of; a gift on one day ahead is asked for its price,
  stands on its day unspent, and is in no other month.

Valid on any run date (owner brief 2026-12-20, §6): every figure that
depends on the date — which bills fall in this month, when the rent starts,
whether the US figures are current, provisional or refused, whether the
earlier part of the month is asked about, which daily shares must never
appear — comes from ``expectations(today)``, the release's rules applied to
the user's local date, never from the date this file was written on.
``tests_mcp/test_smoke_release_212_dates.py`` runs this file's own scenario
in process at fixed clocks (the 1st, mid-month, after the 28th, the last
day of a month, January 1, a 28-day February, a later year).

Prints PASS/FAIL names only (no token, code, password or e-mail). Refuses
production hosts (scripts/_target_guard.py). With --database-url both
accounts are deleted with ``e2e_v2.cleanup``; without it they stay (name
them in the staging record).
"""

from __future__ import annotations

import argparse
import asyncio
import calendar
import hashlib
import json
import re
import secrets
import sys
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import httpx2

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from _target_guard import ProductionTargetError, assert_writable_target  # noqa: E402
from build_fingerprint import local_build  # noqa: E402
from e2e_v2 import PASSED, Session, check, cleanup, connect  # noqa: E402

from app.mcp.build_info import tools_digest  # noqa: E402

VERSION = "2.15.0"
SCHEMA = "0050"
COMPONENT = "ui://mita/financial-calendar-v11.html"
LEGACY = (
    "ui://mita/financial-calendar-v10.html",
    "ui://mita/financial-calendar-v9.html",
    "ui://mita/financial-calendar-v8.html",
    "ui://mita/financial-calendar-v7.html",
    "ui://mita/financial-calendar-v5.html",
)
# tool -> (readOnlyHint, destructiveHint) as tests_mcp/test_tool_contract.py
NEW_TOOLS = {
    "review_recurring_expense": (True, False),
    "apply_recurring_expense_review": (False, True),
    "get_spending_now": (True, False),
    "set_spending_windows": (False, True),
}
D = Decimal
FUEL = {"label": "Fuel", "amount": "200.00", "replaces": ["transport gas"]}
FUEL_LINE = "my:Fuel"
TIRES = {"label": "Winter tires", "amount": "120.00", "only_this_month": True}
TIRES_LINE = "my:Winter tires"
GIFT = "Gift for a colleague"


class PacedSession(Session):
    """A conversation that keeps under the service's per-user limit of tool
    calls (``MCP_TOOL_CALLS_PER_MINUTE``, 60 by default): at most
    ``PACE_CALLS`` calls in any rolling minute — the limit is never raised
    for a check."""

    async def call(self, tool: str, args: Optional[dict] = None, *, ok: bool = True):
        stamps = self.__dict__.setdefault("_stamps", [])
        loop = asyncio.get_running_loop()
        while True:
            now = loop.time()
            stamps[:] = [t for t in stamps if now - t < 60.0]
            if len(stamps) < PACE_CALLS:
                break
            await asyncio.sleep(60.0 - (now - stamps[0]) + 0.5)
        stamps.append(loop.time())
        return await super().call(tool, args, ok=ok)


PACE_CALLS = 50


def key() -> str:
    return uuid.uuid4().hex


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def month_end(day: date) -> date:
    return day.replace(day=calendar.monthrange(day.year, day.month)[1])


def next_month(day: date) -> date:
    return (month_end(day) + timedelta(days=1)).replace(day=1)


# --- what a run date implies --------------------------------------------------

SURVEY_YEAR = 2025  # BLS CE 2025 and Census ACS 2025: the US figures held
CURRENT, PROVISIONAL, REFUSED = "current", "provisional", "refused"
PROVISIONAL_FLAG = "provisional_survey_year_dollars"
US_LINES = ("groceries", "dining out", "clothing")
US_AMOUNTS = ("331.00", "204.00", "85.00")


def working_days(day: date) -> int:
    """Mondays to Fridays in the month of ``day``."""
    first = day.replace(day=1)
    return sum(
        (first + timedelta(days=n)).weekday() < 5 for n in range(month_end(day).day)
    )


def price_use(day: date) -> str:
    """How the survey's dollars may be used for a plan of ``day``'s month
    (``us_spending.price_status``): current through the year after the
    survey, provisional the year after that, refused later."""
    gap = day.year - SURVEY_YEAR
    return CURRENT if gap <= 1 else PROVISIONAL if gap == 2 else REFUSED


def cents(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class Expect:
    """What the smoke expects on a run date (the user's local date)."""

    today: date
    car_day: int  # the Car loan (270.00) and the Gym (40.00) fall due on or
    gym_day: int  # after today, so this month holds both
    rent_this_month: bool  # Rent (1,400.00) on the 1st: today only on the 1st
    next_month: date
    us_amounts: str  # this month's plan
    us_amounts_next: str  # next month's plan, judged as of its own 1st
    position: str  # the state income fifth: classified or provisional
    earlier_question: bool  # a plan begun after the 1st asks about the rest
    daily_traps: Tuple[str, ...]  # Fuel's 200.00 divided by days: never shown

    @property
    def rent_due(self) -> date:
        return self.today if self.rent_this_month else self.next_month

    def rent(self, amount: str) -> Decimal:
        return D(amount) if self.rent_this_month else D("0.00")

    def held(self, *, car: bool = True, rent: str = "1400.00") -> str:
        """Bills held this month: Gym, the Car loan unless paid, the Rent at
        ``rent`` when it falls in this month."""
        return cents(D("40.00") + (D("270.00") if car else D(0)) + self.rent(rent))


def expectations(today: date) -> Expect:
    last = month_end(today).day
    left = last - today.day + 1  # days left with today
    divisors = {last, left, left - 1}  # the month, from today, after today
    return Expect(
        today=today,
        car_day=min(today.day + 1, last),
        gym_day=min(today.day + 3, last),
        rent_this_month=today.day == 1,
        next_month=next_month(today),
        us_amounts=price_use(today),
        us_amounts_next=price_use(next_month(today)),
        position="classified" if today.year - SURVEY_YEAR < 2 else "provisional",
        earlier_question=today.day > 1,
        daily_traps=tuple(sorted(cents(D("200.00") / n) for n in divisors if n > 1)),
    )


MONEY = re.compile(r"(?<![0-9.])-?[0-9]+\.[0-9]{2}(?![0-9])")


def amounts_in(value) -> set:
    """Every money string in a payload, as whole tokens ("16.45" is not
    "6.45")."""
    return set(MONEY.findall(str(value)))


async def refused(
    s: PacedSession, tool: str, args: dict, words: str, name: str
) -> None:
    result = await s.call(tool, args, ok=False)
    text = result.content[0].text if result.content else ""
    check(name, result.is_error and words in text, text[:200])


def periods(windows: dict, line: str) -> List[dict]:
    return [w for w in windows["items"] if w["line"] == line]


def line_of(windows: dict, line: str) -> dict:
    return next(x for x in windows["lines"] if x["line"] == line)


def shape(items: List[dict]) -> list:
    return [(w["local_start"], w["local_end"], w["original_allocation"]) for w in items]


# --- the build ----------------------------------------------------------------


async def build(base: str, expect_commit: Optional[str]) -> dict:
    async with httpx2.AsyncClient(base_url=base, timeout=30) as http:
        response = await http.get("/health")
    body = response.json()
    remote = body.get("build") or {}
    local = await local_build()
    check("/health ok", response.status_code == 200 and body.get("status") == "ok")
    check(f"/health reports {VERSION}", body.get("version") == VERSION, str(body)[:200])
    for field in (
        "schema_revision",
        "component_uri",
        "component_sha256",
        "payload_version",
        "tools_count",
        "tools_sha256",
        "instructions_sha256",
    ):
        check(
            f"build {field} is this checkout's",
            remote.get(field) == local.get(field),
            f"{remote.get(field)} != {local.get(field)}",
        )
    check(f"build schema revision {SCHEMA}", remote.get("schema_revision") == SCHEMA)
    if expect_commit:
        check(
            "build commit is the deployed commit",
            remote.get("commit") == expect_commit.lower(),
            str(remote.get("commit")),
        )
    return remote


async def contract(s: Session, remote: dict) -> None:
    info = s._client.server_info
    check(f"initialize serverInfo {VERSION}", info.version == VERSION, str(info))
    tools = (await s._client.list_tools()).tools
    by_name = {t.name: t for t in tools}
    check(
        "tools/list digest = /health tools_sha256",
        tools_digest(tools) == remote.get("tools_sha256"),
    )
    check(
        "tools/list count = /health tools_count",
        len(tools) == remote.get("tools_count"),
    )
    for name, (read_only, destructive) in NEW_TOOLS.items():
        tool = by_name.get(name)
        hints = tool.annotations if tool else None
        check(
            f"tool {name} published with its annotations",
            tool is not None
            and hints.read_only_hint is read_only
            and hints.destructive_hint is destructive,
            str(hints),
        )
    line = by_name["preview_monthly_budget"].input_schema
    offered = json.dumps(line.get("$defs") or line)
    check(
        "a client is offered only_this_month on a budget line, and forget_us_state",
        '"only_this_month"' in offered
        and "forget_us_state"
        in by_name["update_financial_profile"].input_schema["properties"],
        offered[:200],
    )
    bound = {
        t.name: ((t.meta or {}).get("ui") or {}).get("resourceUri")
        for t in tools
        if ((t.meta or {}).get("ui") or {}).get("resourceUri")
    }
    check(
        "only show_financial_calendar is bound to a component, the v11 one",
        bound == {"show_financial_calendar": COMPONENT},
        str(bound),
    )
    listed = {str(r.uri) for r in (await s._client.list_resources()).resources}
    check(
        "resources/list: v11 and the earlier v10 / v9 / v8 / v7 / v5 addresses",
        {COMPONENT, *LEGACY} <= listed,
        str(sorted(listed)),
    )
    current = (await s._client.read_resource(COMPONENT)).contents[0].text
    check(
        "the v11 component served = /health component_sha256",
        sha(current) == remote.get("component_sha256"),
    )
    for uri in LEGACY:
        old = (await s._client.read_resource(uri)).contents[0].text
        check(f"{uri.rsplit('/', 1)[1]} serves the current component", old == current)


# --- one fictional US household ----------------------------------------------


async def onboarding(s: Session) -> None:
    status = await s.call("get_setup_status")
    check(
        "a new account starts with its profile",
        status["suggested_next_step"] == "complete_profile",
        str(status.get("suggested_next_step")),
    )
    saved = await s.call(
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
    check(
        "US state and gross household income stated",
        {"us_state", "household_gross_annual_income"} <= set(saved["updated_fields"]),
    )


async def a_preliminary_plan_needs_a_choice(s: Session) -> None:
    """§2: with regular payments and everyday spending unknown, a plan is
    preliminary; saving it needs the user's conscious choice."""
    draft = await s.call("preview_monthly_budget", {"budget_lines": [FUEL]})
    found = draft["personalization"]
    check(
        "a plan with regular payments and everyday spending unknown needs a choice",
        found["save_needs_choice"] is True
        and set(found["open_topics"]) == {"regular_payments", "everyday_spending"},
        str((found.get("save_needs_choice"), found.get("open_topics"))),
    )
    result = await s.call(
        "save_monthly_budget", {"draft_token": draft["draft_token"]}, ok=False
    )
    details = ((result.structured_content or {}).get("error") or {}).get("details")
    check(
        "saving it without the user's choice is refused",
        result.is_error and (details or {}).get("reason") == "preliminary_not_chosen",
        str(details)[:200],
    )
    now = await s.call("get_spending_now")
    check("nothing was saved", now["plan_status"] == "not_generated")


async def bills(s: Session, x: Expect) -> Dict[str, str]:
    """Gym 40.00 and Car loan 270.00 due on or after today; Rent 1,400.00 on
    the 1st — next month's first, or today on the 1st."""
    for name, amount, category, day in (
        ("Gym", "40.00", "subscriptions", x.gym_day),
        ("Car loan", "270.00", "other", x.car_day),
        ("Rent", "1400.00", "rent", 1),
    ):
        await s.call(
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
        if name == "Gym":
            st = (await s.call("get_setup_status"))["state"]
            asked = {q["topic"]: q["question"] for q in st["questions"]}
            check(
                "one saved bill does not complete the setup",
                st["stop_reason"] == "needs_answers"
                and asked.get("regular_payments", "").startswith(
                    "Besides the regular payments"
                ),
                str((st["stop_reason"], list(asked))),
            )
    await s.call(
        "update_financial_profile",
        {
            "setup_answers": [
                {"topic": "regular_payments", "answer": "described"},
                {"topic": "everyday_spending", "answer": "skipped"},
            ]
        },
    )
    st = (await s.call("get_setup_status"))["state"]
    check(
        "after the answers the next step is the budget",
        st["stop_reason"] is None and st["next_action"] == "build_budget",
        str((st["stop_reason"], st["next_action"])),
    )
    found = await s.call("get_recurring_expenses")
    refs = {i["merchant"]: i["obligation_ref"] for i in found["scheduled_recurring"]}
    due = {i["merchant"]: i["due_date"] for i in found["scheduled_recurring"]}
    check(
        (
            "a bill saved on its day is due today"
            if x.rent_this_month
            else "a bill saved after its day starts next month"
        ),
        due.get("Rent") == x.rent_due.isoformat(),
        str(due.get("Rent")),
    )
    check(
        "Car loan and Gym fall due on their days this month",
        (due.get("Car loan"), due.get("Gym"))
        == (
            x.today.replace(day=x.car_day).isoformat(),
            x.today.replace(day=x.gym_day).isoformat(),
        ),
        str(due),
    )
    return refs


def us_figures(draft: dict, use: str, when: str) -> None:
    """MITA's own groceries / dining out / clothing lines in a draft: BLS's
    2025 estimates (current), the same labelled provisional, or MITA's own
    shares saying why (refused) — as ``use`` says for that plan's month."""
    lines = {a["category"]: a for a in draft["category_allocations"]}
    basis = {c: lines[c]["amount_basis"] for c in US_LINES}
    noted = any(a.startswith("Provisional:") for a in draft["assumptions"])
    if use == REFUSED:
        check(
            f"{when}: MITA's own shares, the 2025 dollars not carried forward",
            all(
                b["basis"] == "mita_default"
                and b["reference"]["reason"] == "prices_not_carried_forward"
                for b in basis.values()
            )
            and not noted,
            str(
                {
                    c: (b["basis"], (b.get("reference") or {}).get("reason"))
                    for c, b in basis.items()
                }
            ),
        )
        return
    flags = {
        c: set(b["reference"].get("quality_flags") or ()) for c, b in basis.items()
    }
    check(
        f"{when}: US estimates groceries 331.00, dining out 204.00, clothing "
        f"85.00 ({use})",
        tuple(lines[c]["amount"] for c in US_LINES) == US_AMOUNTS
        and all(b["basis"] == "regional_statistics" for b in basis.values())
        and all((PROVISIONAL_FLAG in f) == (use == PROVISIONAL) for f in flags.values())
        and noted == (use == PROVISIONAL),
        str({c: (lines[c]["amount"], sorted(flags[c])) for c in US_LINES}),
    )


async def us_amounts_and_save(s: Session, x: Expect) -> dict:
    draft = await s.call("preview_monthly_budget", {"budget_lines": [FUEL]})
    lines = {a["category"]: a for a in draft["category_allocations"]}
    position = draft["income_position"]
    reasons = [r["code"] for r in position.get("reasons") or ()]
    check(
        f"California, $78,000 before tax: the state's second income fifth "
        f"({x.position})",
        (position["status"], position["income_fifth"]) == (x.position, 2)
        and ("income_year_differs" in reasons) == (x.position == "provisional"),
        str(position)[:200],
    )
    us_figures(draft, x.us_amounts, "this month")
    if x.us_amounts != REFUSED:
        inputs = lines["groceries"]["amount_basis"]["reference"]["inputs"]
        check(
            "groceries worked from BLS CE 2025 × √(1/2.5) × California goods 104.619",
            (
                inputs["annual_mean_per_consumer_unit"],
                inputs["persons_per_consumer_unit"],
                inputs["regional_price_parity"],
                inputs["monthly_exact"],
            )
            == ("6002", "2.5", "104.619", "330.94"),
            str(inputs),
        )
    check("the user's Fuel line stays 200.00", lines[FUEL_LINE]["amount"] == "200.00")
    check(
        f"this month holds the bills due from today ({x.held()})",
        draft["fixed_obligations_total"] == x.held(),
        str(draft["fixed_obligations_total"]),
    )
    saved = await s.call(
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    check("the month is saved", saved["status"] in ("saved", "replaced"))
    return draft


async def a_schedule_alone_is_named(s: Session) -> None:
    """2.13: when only WHEN money is spent changes, the preview names the line
    and what differs; it never puts it down to a bill whose dates are the
    same. Nothing is saved."""
    pattern = {
        "line": "Fuel",
        "kind": "planned",
        "frequency": "times_per_month",
        "times_per_month": 4,
    }
    draft = await s.call("preview_monthly_budget", {"spending_patterns": [pattern]})
    changes = draft["schedule_changes"]
    said = " ".join(c["summary"] for c in changes)
    check(
        "a new schedule is named: Fuel, four times a month, still 200.00",
        [(c["category"], c["amount"], c["amount_unchanged"]) for c in changes]
        == [(FUEL_LINE, "200.00", True)]
        and draft["changes"] == []
        and "4 times a month" in said,
        str((changes, draft["changes"]))[:300],
    )
    told = [w for w in draft["warnings"] if "Fuel" in w]
    check(
        "no bill is blamed for it",
        not re.search(r"\bbills?\b|due date", " ".join([said, *told]).lower()),
        str(told)[:300],
    )


async def current_periods(s: Session, x: Expect) -> None:
    today = x.today
    month = await s.call("get_calendar_month")
    windows = month["windows"]
    fuel = periods(windows, FUEL_LINE)
    # a plan first saved after the 1st begins that day; one saved on the
    # 1st covers the whole month and names no start (``plan_start``)
    check(
        (
            "periods start the day the plan was first saved"
            if x.earlier_question
            else "a plan saved on the 1st covers the whole month"
        ),
        windows["plan_started_on"]
        == (today.isoformat() if x.earlier_question else None)
        and fuel
        and fuel[0]["local_start"] == today.isoformat(),
        str((windows.get("plan_started_on"), shape(fuel))),
    )
    adjacent = all(
        date.fromisoformat(b["local_start"])
        == date.fromisoformat(a["local_end"]) + timedelta(days=1)
        for a, b in zip(fuel, fuel[1:])
    )
    check(
        "Fuel's periods are adjacent, to the month's end, adding up to 200.00",
        adjacent
        and fuel[-1]["local_end"] == month_end(today).isoformat()
        and sum(D(w["original_allocation"]) for w in fuel) == D("200.00"),
        str(shape(fuel)),
    )
    check(
        "weekly periods proposed by MITA, labelled",
        {(w["rationale_code"], w["status"], w["source"]) for w in fuel}
        == {("weekly_staple", "proposed", "mita_proposal")},
        str({(w["rationale_code"], w["status"], w["source"]) for w in fuel}),
    )
    asked = windows.get("earlier_spending_question") or ""
    if x.earlier_question:
        check(
            "the earlier part of the month is asked about, never assumed unspent",
            asked.startswith("This month's plan began on ") and "Fuel" in asked,
            asked[:120],
        )
    else:
        check("a plan begun on the 1st has no earlier part to ask about", not asked)
    now = await s.call("get_spending_now")
    found = {i["line"]: (i["amount"], i["until"]) for i in now["items"]}
    check(
        "spending now: Fuel's open period with its 'until' date",
        found.get(FUEL_LINE) == (fuel[0]["remaining"], fuel[0]["local_end"]),
        str(found.get(FUEL_LINE)),
    )
    check(
        f"spending now holds the unpaid bills ({x.held()}) and the savings (500.00)",
        (now["bills_held"], now["savings_held"]) == (x.held(), "500.00"),
        str((now["bills_held"], now["savings_held"])),
    )
    # §1: no average unless the user asks — the month's figures carry none,
    # and Fuel's 200.00 divided by the month's days, the days from today or
    # the days after today appears nowhere in Fuel's periods, its line or
    # today's answer about it (whole money tokens: "16.45" is not "6.45";
    # Fuel's own figures only, so another line's amount cannot collide)
    line = next(c for c in month["categories"] if c["category"] == FUEL_LINE)
    check(
        "no average by default (asked for, it is included)",
        month["averages"] == "omitted"
        and month["summary"]["average_per_day"] is None
        and month["summary"]["flexible_per_day"] is None
        and line["planned_per_day"] is None
        and line["left_per_day"] is None,
        str((month.get("averages"), line.get("planned_per_day"))),
    )
    shown_amounts = amounts_in(
        (
            fuel,
            line_of(windows, FUEL_LINE),
            [i for i in now["items"] if i["line"] == FUEL_LINE],
            [w for w in now["say"] if "Fuel" in w],
        )
    )
    check(
        f"no daily share of Fuel ({', '.join(x.daily_traps)}) in the periods or "
        "today's answer",
        not shown_amounts & set(x.daily_traps),
        str(sorted(shown_amounts & set(x.daily_traps))),
    )
    shown = await s.call(
        "show_financial_calendar", {"focus_date": today.isoformat()}, ok=False
    )
    payload = (shown.meta or {}).get("mita/calendar") or {}
    view = shown.structured_content or {}
    check(
        "show_financial_calendar: payload version 3 with the periods, the focus date",
        not shown.is_error
        and payload.get("version") == 3
        and bool((payload.get("month") or {}).get("windows"))
        and view.get("focus_date") == today.isoformat(),
        str((payload.get("version"), view.get("focus_date"))),
    )


async def surfaces(s: Session):
    status = await s.call("get_budget_status")
    forecast = await s.call("get_budget_forecast")
    summary = await s.call("get_financial_summary")
    month = await s.call("get_calendar_month")
    now = await s.call("get_spending_now")
    fuel = next(c for c in status["categories"] if c["category"] == FUEL_LINE)
    return status, forecast, summary, month, now, fuel


async def expense_lifecycle(s: Session, x: Expect) -> None:
    today = x.today
    first = periods((await s.call("get_calendar_month"))["windows"], FUEL_LINE)[0]
    start = D(first["original_allocation"])
    added = await s.call(
        "add_transaction",
        {
            "amount": "42.00",
            "budget_line": "Fuel",
            "date": today.isoformat(),
            "idempotency_key": key(),
        },
    )
    ref = added["transactions"][0]["ref"]
    for change, spent, left in (
        (None, "42.00", "158.00"),
        ({"amount": "45.00"}, "45.00", "155.00"),
        ("delete", "0.00", "200.00"),
    ):
        if change == "delete":
            await s.call("delete_transaction", {"ref": ref})
        elif change:
            await s.call("update_transaction", {"ref": ref, **change})
        status, forecast, summary, month, now, fuel = await surfaces(s)
        line = line_of(month["windows"], FUEL_LINE)
        # the first period holds at least 50.00 (at most four a month), so a
        # 45.00 expense stays inside it; never below zero
        open_left = cents(max(start - D(spent), D(0)))
        today_fuel = [i["amount"] for i in now["items"] if i["line"] == FUEL_LINE]
        check(
            f"Fuel {spent} spent → {left} left on status, calendar and periods",
            (fuel["spent"], fuel["remaining"]) == (spent, left)
            and (line["spent"], line["remaining"]) == (spent, left)
            and periods(month["windows"], FUEL_LINE)[0]["remaining"] == open_left
            and today_fuel == [open_left],
            str((fuel["remaining"], line["remaining"], today_fuel)),
        )
        check(
            f"after {spent}: summary, status, forecast, calendar and spending-now agree",
            summary["spent_total"] == status["total_spent"] == spent
            and now["spent_this_month"] == spent
            and forecast["left_to_spend"]
            == month["summary"]["left_to_spend"]
            == now["left_to_spend_this_month"],
            str((summary["spent_total"], forecast["left_to_spend"])),
        )


def adds_up(categories: List[dict], left: str) -> bool:
    """Each budget's own sum holds, and all of them make up what is left."""
    budgets = [c for c in categories if c["available"] is not None]
    return sum((D(c["available"]) for c in budgets), D(0)) == max(
        D(left), D(0)
    ) and all(
        D(c["available"])
        == max(D(c["limit"] or 0) - D(c["spent"]), D(0)) + D(c["adjustment"])
        for c in budgets
        if D(c["limit"] or 0) >= D(c["spent"])
    )


async def one_amount_per_budget(s: Session, x: Expect) -> None:
    """2.14: one amount for each budget, the same everywhere and adding up to
    what is left; the reason they have less said once; an average with today in
    it; the budget an expense came out of, by its name."""
    asked = {"include_averages": True}
    before = await s.call("get_calendar_month", asked)
    status, forecast, _summary, _month, now, _fuel = await surfaces(s)
    left = before["summary"]["left_to_spend"]
    amounts = {
        c["category"]: c["available"]
        for c in before["categories"]
        if c["available"] is not None
    }
    check(
        f"the budgets add up to the {left} left in the month",
        adds_up(before["categories"], left) and amounts.get(FUEL_LINE) == "200.00",
        str(amounts)[:300],
    )
    check(
        "the status answers the same amounts",
        {
            c["category"]: c["available"]
            for c in status["categories"]
            if c["available"] is not None
        }
        == amounts,
        str([(c["category"], c["available"]) for c in status["categories"]])[:300],
    )
    days = month_end(x.today).day - x.today.day + 1
    even = cents(D(left) / days) if days > 1 else None  # no average for one day
    check(
        f"an average asked for counts today: {left} over {days} days",
        before["summary"]["days_left"] == forecast["days_left"] == days
        and before["summary"]["average_from_today"]
        == forecast["average_from_today"]
        == even
        and now["average_from_today"] is None,
        str((before["summary"]["average_from_today"], even)),
    )

    async def add(**expense) -> dict:
        out = await s.call(
            "add_transaction",
            {**expense, "date": x.today.isoformat(), "idempotency_key": key()},
        )
        return out["transactions"][0]

    tire = await add(amount="60.00", category="transportation", merchant="Tire shop")
    after = await s.call("get_calendar_month", asked)
    now = await s.call("get_spending_now")
    said = after["summary"]["used_elsewhere_say"] or ""
    check(
        "60.00 in no budget: the budgets have 60.00 less, said once",
        D(left) - D(after["summary"]["left_to_spend"]) == D("60.00")
        and adds_up(after["categories"], after["summary"]["left_to_spend"])
        and after["summary"]["used_elsewhere"] == "60.00"
        and [
            (b["code"], b["amount"]) for b in after["summary"]["used_elsewhere_because"]
        ]
        == [("no_budget", "60.00")]
        and "was in no budget" in said
        and "$60.00" in said
        and str(now["say"]).count(said) == 1,
        said,
    )
    await s.call("delete_transaction", {"ref": tire["ref"]})
    check(
        "deleting it gives every budget its amount back",
        await s.call("get_calendar_month", asked) == before,
    )
    gas = await add(amount="12.00", category="gas")
    line = next(
        c
        for c in (await s.call("get_calendar_month"))["categories"]
        if c["category"] == FUEL_LINE
    )
    check(
        "an expense recorded as Gas says it came out of Fuel",
        (gas["category"], gas["counts_on"], gas["counts_on_label"])
        == ("gas", FUEL_LINE, "Fuel")
        and (line["spent"], line["available"]) == ("12.00", "188.00")
        and line["also_counts"] == [],  # the name "Fuel" says it itself
        str((gas["counts_on_label"], line["spent"], line["also_counts"])),
    )
    await s.call("delete_transaction", {"ref": gas["ref"]})


async def a_gift_on_one_day(s: Session, x: Expect) -> None:
    """2.14: money for one day ahead, once. Its price is asked for, it stands on
    its day and is not spent, and no other month has it. It is taken out again
    before the next part."""
    day = min(x.today + timedelta(days=3), month_end(x.today))
    when = {
        "line": GIFT,
        "kind": "planned",
        "frequency": "dates",
        "days_of_month": [day.day],
    }
    once = {"label": GIFT, "only_this_month": True}
    await refused(
        s,
        "preview_monthly_budget",
        {"budget_lines": [once], "spending_patterns": [when]},
        "Ask the user how much it is",
        "a gift without a price is asked about, never made up",
    )
    before = await s.call("get_calendar_month")
    draft = await s.call(
        "preview_monthly_budget",
        {"budget_lines": [dict(once, amount="50.00")], "spending_patterns": [when]},
    )
    await s.call(
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    month = await s.call("get_calendar_month")
    line = next(c for c in month["categories"] if c["category"] == f"my:{GIFT}")
    check(
        f"the gift stands on {day.isoformat()}, 50.00 and not spent",
        [(p["date"], p["planned"], p["paid"]) for p in line["purchases"]]
        == [(day.isoformat(), "50.00", "0.00")]
        and (line["spent"], line["available"]) == ("0.00", "50.00")
        and month["summary"]["total_spent"] == before["summary"]["total_spent"]
        and D(month["summary"]["left_to_spend"]) - D(before["summary"]["left_to_spend"])
        == D("50.00"),
        str(line["purchases"])[:300],
    )
    ahead = x.next_month
    draft = await s.call(
        "preview_monthly_budget", {"month": f"{ahead.year}-{ahead.month:02d}"}
    )
    check(
        "next month's preview leaves the gift out, and says so",
        f"my:{GIFT}" in {c["category"] for c in draft["carried_over"]["left_out"]}
        and f"my:{GIFT}" not in {a["category"] for a in draft["category_allocations"]},
        str(draft["carried_over"])[:300],
    )
    draft = await s.call("preview_monthly_budget", {"remove_lines": [GIFT]})
    await s.call(
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    back = await s.call("get_calendar_month")
    check(
        "taken out again, the month has the amounts of before",
        {c["category"]: (c["planned"], c["available"]) for c in back["categories"]}
        == {c["category"]: (c["planned"], c["available"]) for c in before["categories"]}
        and back["summary"]["left_to_spend"] == before["summary"]["left_to_spend"],
        str(back["summary"]["left_to_spend"]),
    )


async def a_one_time_cost(s: Session, x: Expect) -> None:
    """2.13: a cost the user says is for this month alone is planned in this
    month and carried into no other (``next_month_periods`` then saves the
    next month and looks for it there too)."""
    draft = await s.call("preview_monthly_budget", {"budget_lines": [FUEL, TIRES]})
    line = next(a for a in draft["category_allocations"] if a["category"] == TIRES_LINE)
    check(
        "Winter tires 120.00 is planned for this month only",
        (line["amount"], line["only_this_month"]) == ("120.00", True),
        str((line["amount"], line["only_this_month"])),
    )
    await s.call(
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    month = await s.call("get_calendar_month")
    saved = [c["planned"] for c in month["categories"] if c["category"] == TIRES_LINE]
    check("it is in this month's saved plan", saved == ["120.00"], str(saved))
    jan = x.next_month
    ahead = await s.call(
        "preview_monthly_budget", {"month": f"{jan.year}-{jan.month:02d}"}
    )
    over = ahead["carried_over"]
    check(
        "next month's preview leaves the Winter tires out, and says so",
        TIRES_LINE not in {c["category"] for c in over["lines"]}
        and [(c["category"], c["amount"]) for c in over["left_out"]]
        == [(TIRES_LINE, "120.00")]
        and TIRES_LINE not in {a["category"] for a in ahead["category_allocations"]},
        str(over)[:300],
    )


async def next_month_periods(s: Session, x: Expect) -> None:
    jan = x.next_month
    weeks = [
        (jan.replace(day=a).isoformat(), jan.replace(day=b).isoformat())
        for a, b in (
            (1, 7),
            (8, 14),
            (15, 21),
            (22, calendar.monthrange(jan.year, jan.month)[1]),
        )
    ]
    target = {"year": jan.year, "month": jan.month}
    carried = (
        await s.call("preview_monthly_budget", {"month": f"{jan.year}-{jan.month:02d}"})
    )["carried_over"]
    late = x.today.day > 7  # the plan began after its month's first week
    check(
        "next month names the line it continues, asked about only when unclear",
        [(c["category"], c["amount"], c["reading"]) for c in carried["lines"]]
        == [(FUEL_LINE, "200.00", "unclear" if late else "monthly_limit")]
        and carried["plan_began"] == (x.today.isoformat() if late else None)
        and bool(carried["question"]) == late,
        str(carried)[:300],
    )
    draft = await s.call(
        "preview_monthly_budget",
        {"month": f"{jan.year}-{jan.month:02d}", "budget_lines": [FUEL]},
    )
    # a plan for next month is judged as of its own 1st (January previewed
    # in December: 2027's rule)
    us_figures(draft, x.us_amounts_next, "next month")
    await s.call(
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    ahead = await s.call("get_calendar_month", target)
    windows = ahead["windows"]
    names = {c["category"] for c in ahead["categories"]}
    check(
        "next month's saved plan has Fuel and no one-time cost",
        FUEL_LINE in names and TIRES_LINE not in names,
        str(sorted(names)),
    )
    check(
        "next month: four weekly Fuel periods of 50.00",
        shape(periods(windows, FUEL_LINE)) == [(a, b, "50.00") for a, b in weeks],
        str(shape(periods(windows, FUEL_LINE))),
    )
    own = [
        {"start": a, "end": b, "amount": amount}
        for (a, b), amount in zip(weeks, ("40.00", "65.00", "45.00", "50.00"))
    ]
    args = {**target, "line": "Fuel", "decision": "change", "windows": own}
    saved = await s.call("set_spending_windows", args)
    check(
        "the user's own periods 40 / 65 / 45 / 50 are kept exactly",
        saved["status"] == "saved"
        and [w["original_allocation"] for w in saved["windows"]]
        == ["40.00", "65.00", "45.00", "50.00"],
        str(saved.get("status")),
    )
    again = await s.call("set_spending_windows", args)
    check("the same periods again change nothing", again["status"] == "unchanged")
    wrong = [dict(w) for w in own]
    wrong[3]["amount"] = "49.99"
    await refused(
        s,
        "set_spending_windows",
        {**args, "windows": wrong},
        "add up to 199.99",
        "periods adding up to 199.99 are refused (to the cent)",
    )
    for decision, expected in (
        ("reset", [(a, b, "50.00") for a, b in weeks]),
        ("reject", []),
    ):
        await s.call(
            "set_spending_windows", {**target, "line": "Fuel", "decision": decision}
        )
        windows = (await s.call("get_calendar_month", target))["windows"]
        check(
            f"'{decision}' is respected",
            shape(periods(windows, FUEL_LINE)) == expected
            and (FUEL_LINE in windows["rejected"]) == (decision == "reject"),
            str((shape(periods(windows, FUEL_LINE)), windows.get("rejected"))),
        )
    await s.call(
        "set_spending_windows", {**target, "line": "Fuel", "decision": "reset"}
    )
    accepted = await s.call(
        "set_spending_windows", {**target, "line": "Fuel", "decision": "accept"}
    )
    check("accepting MITA's periods is recorded", accepted["status"] == "saved")
    await s.call(
        "set_spending_windows",
        {**target, "line": "groceries", "decision": "limit_only"},
    )
    windows = (await s.call("get_calendar_month", target))["windows"]
    check(
        "'limit only' leaves groceries a monthly limit with no periods",
        periods(windows, "groceries") == [] and "groceries" in windows["limit_only"],
        str(windows.get("limit_only")),
    )


async def held(s: Session) -> str:
    return (await s.call("get_budget_forecast"))["commitments_reserved"]


async def review(s: Session, ref: str, action: str, **extra) -> dict:
    return await s.call(
        "review_recurring_expense", {"obligation_ref": ref, "action": action, **extra}
    )


async def apply(s: Session, token: str, idem: Optional[str] = None) -> dict:
    return await s.call(
        "apply_recurring_expense_review",
        {"review_token": token, "idempotency_key": idem or key()},
    )


async def reviews(s: Session, refs: Dict[str, str], x: Expect) -> Dict[str, str]:
    today, jan = x.today, x.next_month
    check(f"this month's unpaid bills held ({x.held()})", await held(s) == x.held())
    # a linked payment: the car loan paid early this month
    await s.call(
        "add_transaction",
        {
            "amount": "270.00",
            "category": "other",
            "obligation_ref": refs["Car loan"],
            "date": today.isoformat(),
            "idempotency_key": key(),
        },
    )
    check(
        f"the linked payment pays the car loan ({x.held(car=False)} held)",
        await held(s) == x.held(car=False),
    )
    await refused(
        s,
        "review_recurring_expense",
        {
            "obligation_ref": refs["Car loan"],
            "action": "stop_from",
            "effective_from": today.replace(day=1).isoformat(),
        },
        "Expenses are linked to due date(s)",
        "stopping a payment would never orphan its linked payment",
    )
    stop = await review(
        s, refs["Car loan"], "stop_from", effective_from=jan.isoformat()
    )
    await apply(s, stop["review_token"])
    january = await s.call(
        "preview_monthly_budget", {"month": f"{jan.year}-{jan.month:02d}"}
    )
    check(
        "stopped from next month: next month holds Rent and Gym only (1,440.00)",
        january["fixed_obligations_total"] == "1440.00",
        str(january["fixed_obligations_total"]),
    )
    # correct (wrong from the start); a review shown before it is stale
    confirm = await review(s, refs["Rent"], "confirm")
    correct = await review(s, refs["Rent"], "correct", amount="1450.00")
    same = key()
    first = await apply(s, correct["review_token"], same)
    again = await apply(s, correct["review_token"], same)
    check(
        "a retry with the same key replays, never applies twice",
        (first["status"], again["status"]) == ("applied", "already_applied"),
    )
    await refused(
        s,
        "apply_recurring_expense_review",
        {"review_token": confirm["review_token"], "idempotency_key": key()},
        "changed after the review",
        "a review shown before a change is refused as stale",
    )
    # not mine: out of new budgets, the saved reserve kept until re-saved
    shown = await review(s, refs["Gym"], "not_mine")
    effect = shown["this_month"]
    # from here the Rent, when it falls in this month, is held at 1,450.00
    corrected_held = x.held(car=False, rent="1450.00")
    check(
        "the not_mine review shows the effect and changes nothing",
        (effect["amount_before"], effect["amount_after"], effect["saved_plan_holds"])
        == ("40.00", "0.00", "40.00")
        and effect["kept_until_corrected_plan"] is True
        and await held(s) == corrected_held,
        str(effect),
    )
    applied = await apply(s, shown["review_token"])
    check(
        "not_mine applied: undoable, the reserve kept until a corrected plan",
        applied["can_undo"] is True and await held(s) == corrected_held,
    )
    month = await s.call("get_calendar_month")
    gym = [b for b in month["bills"] if b.get("name") == "Gym"]
    check(
        "a denied payment is never shown as paid",
        all(b["state"] != "paid" for b in gym),
        str([b["state"] for b in gym]),
    )
    corrected = await s.call("preview_monthly_budget", {"budget_lines": [FUEL]})
    without_gym = cents(D("270.00") + x.rent("1450.00"))
    check(
        f"the corrected plan leaves Gym out ({without_gym})",
        corrected["fixed_obligations_total"] == without_gym,
        str(corrected["fixed_obligations_total"]),
    )
    await s.call(
        "save_monthly_budget",
        {"draft_token": corrected["draft_token"], "preliminary_confirmed": True},
    )
    rest = cents(x.rent("1450.00"))
    check(
        f"saving the corrected plan frees Gym's reserve ({rest} held)",
        await held(s) == rest,
    )
    back = await review(s, refs["Gym"], "undo")
    await apply(s, back["review_token"])
    found = await s.call("get_recurring_expenses")
    names = sorted(i["merchant"] for i in found["scheduled_recurring"])
    check(
        f"undo brings Gym back, held again ({corrected_held})",
        "Gym" in names and await held(s) == corrected_held,
        str(names),
    )
    return {"review_token": (await review(s, refs["Gym"], "confirm"))["review_token"]}


async def the_state_is_forgotten(s: Session) -> None:
    """2.13.1: only the state goes, once, and nothing brings it back."""
    known = (await s.call("get_setup_status"))["known"]
    status = await s.call("get_budget_status")
    await refused(
        s,
        "update_financial_profile",
        {"forget_us_state": True, "us_state": "US-NY"},
        "either us_state or forget_us_state",
        "a state and its deletion in one call are refused",
    )
    out = await s.call("update_financial_profile", {"forget_us_state": True})
    check(
        "the US state is forgotten and the rest of the profile is the same",
        known["us_state"] == "US-CA"
        and (out["status"], out["updated_fields"]) == ("updated", ["us_state"])
        and out["profile"] == {**known, "us_state": None},
        str((out["status"], out["updated_fields"])),
    )
    again = await s.call("update_financial_profile", {"forget_us_state": True})
    check(
        "forgetting it again changes nothing",
        (again["status"], again["updated_fields"]) == ("unchanged", []),
        str((again["status"], again["updated_fields"])),
    )
    check(
        "the saved month is the same to the last field",
        await s.call("get_budget_status") == status,
    )


async def the_state_stays_forgotten(s: Session, x: Expect) -> None:
    """On a later connection: no state, no class, no estimate at its prices."""
    known = (await s.call("get_setup_status"))["known"]
    draft = await s.call("preview_monthly_budget")
    lines = {a["category"]: a for a in draft["category_allocations"]}
    basis = {c: lines[c]["amount_basis"] for c in US_LINES}
    position = draft["income_position"]
    # Prices too old to use are refused first, whatever state is known.
    why = "prices_not_carried_forward" if x.us_amounts == REFUSED else "no_us_state"
    check(
        "a new connection holds no state, and the country and incomes as said",
        (
            known["us_state"],
            known["country"],
            known["monthly_net_income"],
            known["household_gross_annual_income"],
        )
        == (None, "US", "5200.00", "78000.00"),
        str((known["us_state"], known["country"])),
    )
    check(
        "the next preview names no state, no class and rests on MITA's own shares",
        "California" not in str(draft)
        and "US-CA" not in str(draft)
        and (position["status"], position["income_fifth"]) == ("not_classified", None)
        and all(
            (b["basis"], b["reference"]["reason"]) == ("mita_default", why)
            for b in basis.values()
        ),
        str({c: (b["basis"], b["reference"]["reason"]) for c, b in basis.items()}),
    )


async def other_user(base: str, email: str, password: str, refs, review_token) -> None:
    tokens = await connect(base, email, password, register=True)
    async with PacedSession(base, tokens["access"], "smoke-212-b") as s:
        await isolation(s, refs, review_token)


async def isolation(s: Session, refs: Dict[str, str], review_token: str) -> None:
    """A second account: none of the first one's payments, reviews or
    expenses; with no plan, what it spent and nothing "left"."""
    await s.call(
        "update_financial_profile",
        {
            "monthly_net_income": "3000.00",
            "currency": "USD",
            "timezone": "America/Chicago",
            "household_size": 1,
        },
    )
    await refused(
        s,
        "review_recurring_expense",
        {"obligation_ref": refs["Gym"], "action": "not_mine"},
        "No saved payment of this user",
        "another user cannot find the payment",
    )
    await refused(
        s,
        "apply_recurring_expense_review",
        {"review_token": review_token, "idempotency_key": key()},
        "not valid for this user",
        "another user cannot use the review",
    )
    found = await s.call("get_recurring_expenses")
    check("another user sees none of the payments", found["scheduled_recurring"] == [])
    today = date.fromisoformat((await s.call("get_spending_now"))["date"])
    for amount, day in (("200.00", today), ("160.00", today)):
        await s.call(
            "add_transaction",
            {
                "amount": amount,
                "category": "groceries",
                "date": day.isoformat(),
                "idempotency_key": key(),
            },
        )
    now = await s.call("get_spending_now")
    status = await s.call("get_budget_status")
    check(
        "no plan, 360.00 spent: spent 360.00, nothing 'left', no false deficit",
        (now["plan_status"], now["spent_this_month"]) == ("not_generated", "360.00")
        and now["available_now"] is None
        and now["left_to_spend_this_month"] is None
        and status["total_spent"] == "360.00"
        and status["total_planned"] is None
        and status["total_remaining"] is None
        and "-360" not in str((now, status)),
        str((now["plan_status"], now["spent_this_month"])),
    )
    mine = await s.call("list_transactions", {"start_date": today.isoformat()})
    check(
        "another user's list holds only their own two expenses",
        sorted(t["amount"] for t in mine["transactions"]) == ["160.00", "200.00"],
    )
    await a_goal_is_never_lowered(s, today)
    await nothing_described_is_lost(s, today)
    await a_new_month_counts_its_own_days(s, today)
    await an_income_that_falls_is_never_hidden(s, today)


async def a_goal_is_never_lowered(s: Session, today: date) -> None:
    """5,200.00 a month, a 5,000.00 payment due this month, a goal of 500.00 and
    no lines of the user's own: refused, the goal as stated, nothing saved."""
    await s.call(
        "update_financial_profile",
        {"monthly_net_income": "5200.00", "monthly_savings_target": "500.00"},
    )
    await s.call(
        "add_recurring_expense",
        {
            "name": "Mortgage",
            "amount": "5000.00",
            "category": "mortgage",
            "recurrence": "monthly",
            "day_of_month": today.day,
            "idempotency_key": key(),
        },
    )
    result = await s.call("preview_monthly_budget", {}, ok=False)
    details = ((result.structured_content or {}).get("error") or {}).get("details")
    check(
        "5,200 a month, 5,000 of bills and a goal of 500 are refused, 300.00 over",
        result.is_error
        and (details or {}).get("reason") == "plan_exceeds_income"
        and "300.00" in result.content[0].text,
        str(details)[:300],
    )
    status = await s.call("get_setup_status")
    now = await s.call("get_spending_now")
    check(
        "the goal is still 500.00 and nothing was saved",
        "'monthly_savings_target': '500.00'" in str(status)
        and now["plan_status"] == "not_generated",
        str(now["plan_status"]),
    )


COFFEE = {
    "line": "coffee",
    "kind": "planned",
    "frequency": "weekdays",
    "weekdays": ["monday", "tuesday", "wednesday", "thursday", "friday"],
}


async def nothing_described_is_lost(s: Session, today: date) -> None:
    """2.13.2: what the user described is budgeted or asked about, and spending
    the budget has no line for is said to be that, not an old budget."""
    await s.call(
        "update_financial_profile",
        {
            "monthly_net_income": "9000.00",
            "setup_answers": [
                {"topic": "regular_payments", "answer": "described"},
                {"topic": "everyday_spending", "answer": "described"},
            ],
        },
    )
    draft = await s.call("preview_monthly_budget", {"spending_patterns": [COFFEE]})
    asked = {d["category"]: d["reason"] for d in draft["described_not_budgeted"]}
    check(
        "a coffee without a price is asked about, never dropped",
        asked == {"coffee": "no_amount"}
        and draft["described_not_budgeted"][0]["question"] in str(draft["warnings"]),
        str(asked),
    )
    days = working_days(today)
    draft = await s.call(
        "preview_monthly_budget",
        {"spending_patterns": [dict(COFFEE, typical_amount="5.00")]},
    )
    lines = {a["category"]: a for a in draft["category_allocations"]}
    found = lines.get("coffee", {})
    check(
        f"a $5 coffee on {days} working days is budgeted with its days",
        found.get("amount") == cents(D("5") * days)
        and len(found.get("purchases") or []) == days
        and draft["described_not_budgeted"] == [],
        str(found)[:300],
    )
    await s.call(
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    before = await s.call("get_calendar_month")
    refs = []
    for expense in (
        {"amount": "60.00", "category": "transportation", "merchant": "Tire shop"},
        {"amount": "5.00", "budget_line": "Coffee"},
    ):
        out = await s.call(
            "add_transaction",
            {**expense, "date": today.isoformat(), "idempotency_key": key()},
        )
        refs.append(out["transactions"][0]["ref"])
    after = await s.call("get_calendar_month")
    now = await s.call("get_spending_now")
    status = await s.call("get_budget_status")
    line = {c["category"]: c for c in after["categories"]}
    state = {c["category"]: c for c in status["categories"]}
    check(
        "a flat tire is spending with no budget line, never an old budget",
        (line["transportation"]["spending_type"], line["transportation"]["source"])
        == ("unplanned", None)
        and state["transportation"]["state"] == "unplanned_spending"
        and "laid out before" not in str((after, now, status)),
        str(line["transportation"])[:300],
    )
    check(
        "a coffee is recorded on the Coffee line",
        (line["coffee"]["spent"], line["coffee"]["spending_type"])
        == ("5.00", "planned"),
        str(line["coffee"])[:300],
    )
    was, now_is = before["summary"], after["summary"]
    check(
        "the plan's total is the same and 65.00 less is left, to the cent",
        now_is["total_planned"] == was["total_planned"] == status["total_planned"]
        and D(was["left_to_spend"]) - D(now_is["left_to_spend"]) == D("65.00")
        and D(now_is["total_spent"]) - D(was["total_spent"]) == D("65.00"),
        str((was["left_to_spend"], now_is["left_to_spend"])),
    )
    for ref in refs:
        await s.call("delete_transaction", {"ref": ref})
    check(
        "deleting both brings the month back to the last field",
        await s.call("get_calendar_month") == before,
    )


async def a_new_month_counts_its_own_days(s: Session, today: date) -> None:
    """2.13.2: a price and days cost what each month's own days cost, a limit
    stays, and one spending is budgeted once. This month is saved, the next
    one only shown."""
    ahead = next_month(today)
    here, there = (cents(D("5") * working_days(day)) for day in (today, ahead))
    each = dict(COFFEE, typical_amount="5.00")
    lines = [
        {"label": "Matcha", "amount_is": "purchases"},
        {"label": "Tea", "amount": here, "amount_is": "monthly_limit"},
        {"label": "Fuel", "amount": "200.00"},
    ]
    patterns = [dict(each, line="Matcha"), dict(each, line="Tea")]
    named = ("coffee", "my:Matcha", "my:Tea", "my:Fuel", "transport gas")

    def amounts(draft: dict) -> list:
        found = {a["category"]: a["amount"] for a in draft["category_allocations"]}
        return [found.get(line) for line in named]

    draft = await s.call(
        "preview_monthly_budget", {"budget_lines": lines, "spending_patterns": patterns}
    )
    check(
        "a price and days, a limit and Fuel are in this month's budget, Fuel once",
        amounts(draft) == [here, here, here, "200.00", None],
        str(amounts(draft)),
    )
    await s.call(
        "save_monthly_budget",
        {"draft_token": draft["draft_token"], "preliminary_confirmed": True},
    )
    later = await s.call("preview_monthly_budget", {"month": f"{ahead:%Y-%m}"})
    check(
        f"next month counts its own {working_days(ahead)} working days, a limit stays",
        amounts(later) == [there, there, here, "200.00", None],
        str(amounts(later)),
    )
    await refused(
        s,
        "preview_monthly_budget",
        {"budget_lines": [{"label": "Mortgage", "amount": "5000.00"}]},
        "already budgeted as a saved payment",
        "a line called like a saved payment is refused, not budgeted twice",
    )


async def an_income_that_falls_is_never_hidden(s: Session, today: date) -> None:
    """2.13.2, the owner's decision: never more to spend than the income leaves,
    no amount of the user's lowered, what is missing said to the cent. The month
    saved before holds 5,000.00 for a payment, 500.00 of savings, 200.00 for
    Fuel and three lines of $5 on every working day, one of them MITA's own."""
    each = D("5") * working_days(today)
    asks = D("5700") + 3 * each
    before = await s.call("get_calendar_month")
    spent = D(before["summary"]["total_spent"])
    for income in ("5600.00", "0"):
        left = cents(D(income) - 5500 - spent)
        said = await s.call("update_financial_profile", {"monthly_net_income": income})
        lacks = said["income_shortfall"]
        check(
            f"an income of {income} is saved, and what the budget lacks is said",
            (lacks["budget_asks_for"], lacks["missing"], lacks["mita_suggestions"])
            == (cents(asks), cents(asks - D(income)), cents(each))
            and said["suggested_next_step"] == "review_budget",
            str(lacks)[:300],
        )
        answers = {
            tool: await s.call(tool)
            for tool in (
                "get_calendar_month",
                "get_budget_forecast",
                "get_budget_status",
                "get_financial_summary",
                "get_spending_now",
            )
        }
        shown = {
            tool: a.get("left_to_spend_this_month")
            or (a.get("summary") or a)["left_to_spend"]
            for tool, a in answers.items()
        }
        check(
            f"every answer leaves {left} and names the same missing amount",
            set(shown.values()) == {left}
            and all(a["income_shortfall"] == lacks for a in answers.values()),
            str(shown),
        )
        month = answers["get_calendar_month"]
        check(
            "the saved budget keeps every amount and is not called on track",
            [(c["category"], c["planned"]) for c in month["categories"]]
            == [(c["category"], c["planned"]) for c in before["categories"]]
            and answers["get_budget_forecast"]["status"] in ("warning", "danger"),
            answers["get_budget_forecast"]["status"],
        )
    await s.call("update_financial_profile", {"monthly_net_income": "9000.00"})
    check(
        "the income of before brings the month back to the last field",
        await s.call("get_calendar_month") == before,
    )


async def run(base: str, expect_commit: Optional[str], database_url: Optional[str]):
    email_a = f"s212a-{uuid.uuid4().hex[:10]}@example.test"
    email_b = f"s212b-{uuid.uuid4().hex[:10]}@example.test"
    password_a = "S212-" + secrets.token_urlsafe(14) + "!"
    password_b = "S212-" + secrets.token_urlsafe(14) + "!"
    try:
        remote = await build(base, expect_commit)
        tokens = await connect(base, email_a, password_a, register=True)
        async with PacedSession(base, tokens["access"], "smoke-212-a") as s:
            await contract(s, remote)
            await onboarding(s)
            await a_preliminary_plan_needs_a_choice(s)
            today = date.fromisoformat((await s.call("get_spending_now"))["date"])
            x = expectations(today)
            print(
                f"run date {today}: bills held this month {x.held()}, rent due "
                f"{x.rent_due}, US figures {x.us_amounts} (next month "
                f"{x.us_amounts_next}), position {x.position}"
            )
            refs = await bills(s, x)
            await us_amounts_and_save(s, x)
            await a_schedule_alone_is_named(s)
            await current_periods(s, x)
            await expense_lifecycle(s, x)
            await one_amount_per_budget(s, x)
            await a_gift_on_one_day(s, x)
            await a_one_time_cost(s, x)
            await next_month_periods(s, x)
            token_info = await reviews(s, refs, x)
            await the_state_is_forgotten(s)
            after_reviews = await s.call("get_spending_now")
        await other_user(base, email_b, password_b, refs, token_info["review_token"])
        again = await connect(base, email_a, password_a, register=False)
        async with PacedSession(base, again["access"], "smoke-212-a2") as s:
            now = await s.call("get_spending_now")
            check(
                "a new connection (reconnect) sees the same answer",
                now == after_reviews,
            )
            await the_state_stays_forgotten(s, x)
        print(f"smoke {VERSION} complete: {len(PASSED)} checks passed")
    finally:
        if database_url:
            for email in (email_a, email_b):
                try:
                    cleanup(database_url, email)
                except Exception as exc:  # report, never hide
                    print(f"cleanup failed: {type(exc).__name__}")
        else:
            print("accounts left (no --database-url): two s212 test accounts")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--expect-commit")
    parser.add_argument("--database-url")
    args = parser.parse_args()
    try:
        base = assert_writable_target(args.base_url, purpose="mcp smoke 2.12")
    except ProductionTargetError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    asyncio.run(run(base, args.expect_commit, args.database_url))
    return 0


if __name__ == "__main__":
    sys.exit(main())

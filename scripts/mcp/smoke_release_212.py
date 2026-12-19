#!/usr/bin/env python3
"""MITA 2.12.0 smoke test against a RUNNING MCP service, over real HTTP.

    python scripts/mcp/smoke_release_212.py --base-url https://<staging-host> \\
        [--expect-commit <40-hex sha>] [--database-url postgresql://...]

Owner brief 2026-12-19 (§3–§6): with TWO new fictional US accounts and real
OAuth sign-ups (no account is ever looked up or touched by another path),
through the public endpoints:

* the build: ``/health`` ok, version 2.12.0, schema revision 0047, the
  component URI v8 and its SHA-256 equal to this checkout's, the tool list's
  digest equal to this checkout's AND to the digest of the list a client
  receives, ``initialize.serverInfo`` 2.12.0, the four new tools with their
  annotations, the v8 component plus the earlier v7 / v5 addresses (serving
  the same component), ``show_financial_calendar`` bound to v8 only;
* onboarding: one saved bill does not complete the setup;
* US amounts: California, one person, $78,000 before tax — groceries
  331.00, dining out 204.00, clothing 85.00 (BLS CE 2025 national third
  fifth × √(1/2.5) × California's price parity ÷ 12), the state's second
  fifth;
* periods in the current month from the day the plan was first saved,
  adding up to the line, an earlier-spending question; an expense of 42.00
  (158.00 left), changed to 45.00 (155.00), deleted (200.00), the same on
  status, forecast, summary, calendar and spending-now after each change;
* January: four weekly periods of 50.00; the user's own 40 / 65 / 45 / 50
  kept exactly; 199.99 refused; reset, reject, limit only, accept;
* the review of a saved payment: not_mine keeps the saved reserve until a
  corrected plan is saved, a retry replays, a stale review is refused, a
  linked payment is never orphaned by stop_from, correct, undo, never shown
  as paid; another user can neither find the payment nor use the review;
* no plan and 360.00 spent: 360.00 spent, nothing "left", no false deficit;
* a new connection (reconnect) sees the same answer.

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
import secrets
import sys
import uuid
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional

import httpx2

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from _target_guard import ProductionTargetError, assert_writable_target  # noqa: E402
from build_fingerprint import local_build  # noqa: E402
from e2e_v2 import PASSED, Session, check, cleanup, connect  # noqa: E402

from app.mcp.build_info import tools_digest  # noqa: E402

VERSION = "2.12.0"
SCHEMA = "0047"
COMPONENT = "ui://mita/financial-calendar-v8.html"
LEGACY = (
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
    bound = {
        t.name: ((t.meta or {}).get("ui") or {}).get("resourceUri")
        for t in tools
        if ((t.meta or {}).get("ui") or {}).get("resourceUri")
    }
    check(
        "only show_financial_calendar is bound to a component, the v8 one",
        bound == {"show_financial_calendar": COMPONENT},
        str(bound),
    )
    listed = {str(r.uri) for r in (await s._client.list_resources()).resources}
    check(
        "resources/list: v8 and the earlier v7 / v5 addresses",
        {COMPONENT, *LEGACY} <= listed,
        str(sorted(listed)),
    )
    current = (await s._client.read_resource(COMPONENT)).contents[0].text
    check(
        "the v8 component served = /health component_sha256",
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


async def bills(s: Session, today: date) -> Dict[str, str]:
    """Gym 40.00 and Car loan 270.00 due later this month; Rent 1,400.00 on
    the 1st (first due next month)."""
    for name, amount, category, day in (
        ("Gym", "40.00", "subscriptions", 28),
        ("Car loan", "270.00", "other", 26),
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
    rent = next(i for i in found["scheduled_recurring"] if i["merchant"] == "Rent")
    check(
        "a bill saved after its day starts next month",
        rent["due_date"] == next_month(today).isoformat(),
        str(rent["due_date"]),
    )
    return refs


async def us_amounts_and_save(s: Session, today: date) -> dict:
    draft = await s.call("preview_monthly_budget", {"budget_lines": [FUEL]})
    lines = {a["category"]: a for a in draft["category_allocations"]}
    position = draft["income_position"]
    check(
        "California, $78,000 before tax: the state's second income fifth",
        (position["status"], position["income_fifth"]) == ("classified", 2),
        str(position)[:200],
    )
    check(
        "US amounts: groceries 331.00, dining out 204.00, clothing 85.00",
        (
            lines["groceries"]["amount"],
            lines["dining out"]["amount"],
            lines["clothing"]["amount"],
        )
        == ("331.00", "204.00", "85.00"),
        str({c: lines[c]["amount"] for c in ("groceries", "dining out", "clothing")}),
    )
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
        "this month holds Gym and Car loan (310.00), Rent starts next month",
        draft["fixed_obligations_total"] == "310.00",
        str(draft["fixed_obligations_total"]),
    )
    saved = await s.call("save_monthly_budget", {"draft_token": draft["draft_token"]})
    check("the month is saved", saved["status"] in ("saved", "replaced"))
    return draft


async def current_periods(s: Session, today: date) -> None:
    month = await s.call("get_calendar_month")
    windows = month["windows"]
    fuel = periods(windows, FUEL_LINE)
    check(
        "periods start the day the plan was first saved",
        windows["plan_started_on"] == today.isoformat()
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
    )
    asked = windows.get("earlier_spending_question") or ""
    check(
        "the earlier part of the month is asked about, never assumed unspent",
        asked.startswith("This month's plan began on ") and "Fuel" in asked,
        asked[:120],
    )
    now = await s.call("get_spending_now")
    found = {i["line"]: (i["amount"], i["until"]) for i in now["items"]}
    check(
        "spending now: Fuel's open period with its 'until' date",
        found.get(FUEL_LINE) == (fuel[0]["remaining"], fuel[0]["local_end"]),
        str(found.get(FUEL_LINE)),
    )
    check(
        "spending now holds the unpaid bills (310.00) and the savings (500.00)",
        (now["bills_held"], now["savings_held"]) == ("310.00", "500.00"),
        str((now["bills_held"], now["savings_held"])),
    )
    # the scope of tests_mcp/test_spending_windows_tools.py: no 200 ÷ 31 in a
    # period or in today's answer (``planned_per_day``, the even pace a
    # flexible line's pace is compared with, is analysis only — its schema
    # says so — and is never drawn)
    check(
        "no daily share in the periods or today's answer (200 ÷ 31)",
        "6.45" not in str((windows, now)),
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


async def expense_lifecycle(s: Session, today: date) -> None:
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
        open_left = f"{start - D(spent):.2f}"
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


async def january_periods(s: Session, today: date) -> None:
    jan = next_month(today)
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
    draft = await s.call(
        "preview_monthly_budget",
        {"month": f"{jan.year}-{jan.month:02d}", "budget_lines": [FUEL]},
    )
    await s.call("save_monthly_budget", {"draft_token": draft["draft_token"]})
    windows = (await s.call("get_calendar_month", target))["windows"]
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


async def reviews(s: Session, refs: Dict[str, str], today: date) -> Dict[str, str]:
    jan = next_month(today)
    check("Gym and Car loan held (310.00)", await held(s) == "310.00")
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
    check("the linked payment pays the car loan (40.00 held)", await held(s) == "40.00")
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
    check(
        "the not_mine review shows the effect and changes nothing",
        (effect["amount_before"], effect["amount_after"], effect["saved_plan_holds"])
        == ("40.00", "0.00", "40.00")
        and effect["kept_until_corrected_plan"] is True
        and await held(s) == "40.00",
        str(effect),
    )
    applied = await apply(s, shown["review_token"])
    check(
        "not_mine applied: undoable, the reserve kept until a corrected plan",
        applied["can_undo"] is True and await held(s) == "40.00",
    )
    month = await s.call("get_calendar_month")
    gym = [b for b in month["bills"] if b.get("name") == "Gym"]
    check(
        "a denied payment is never shown as paid",
        all(b["state"] != "paid" for b in gym),
        str([b["state"] for b in gym]),
    )
    corrected = await s.call("preview_monthly_budget", {"budget_lines": [FUEL]})
    check(
        "the corrected plan leaves Gym out (Car loan 270.00 only)",
        corrected["fixed_obligations_total"] == "270.00",
        str(corrected["fixed_obligations_total"]),
    )
    await s.call("save_monthly_budget", {"draft_token": corrected["draft_token"]})
    check("saving the corrected plan frees the reserve (0.00)", await held(s) == "0.00")
    back = await review(s, refs["Gym"], "undo")
    await apply(s, back["review_token"])
    found = await s.call("get_recurring_expenses")
    names = sorted(i["merchant"] for i in found["scheduled_recurring"])
    check(
        "undo brings Gym back, held again (40.00)",
        "Gym" in names and await held(s) == "40.00",
        str(names),
    )
    return {"review_token": (await review(s, refs["Gym"], "confirm"))["review_token"]}


async def other_user(base: str, email: str, password: str, refs, review_token) -> None:
    tokens = await connect(base, email, password, register=True)
    async with PacedSession(base, tokens["access"], "smoke-212-b") as s:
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
        check(
            "another user sees none of the payments", found["scheduled_recurring"] == []
        )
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
            today = date.fromisoformat((await s.call("get_spending_now"))["date"])
            refs = await bills(s, today)
            await us_amounts_and_save(s, today)
            await current_periods(s, today)
            await expense_lifecycle(s, today)
            await january_periods(s, today)
            token_info = await reviews(s, refs, today)
            after_reviews = await s.call("get_spending_now")
        await other_user(base, email_b, password_b, refs, token_info["review_token"])
        again = await connect(base, email_a, password_a, register=False)
        async with PacedSession(base, again["access"], "smoke-212-a2") as s:
            now = await s.call("get_spending_now")
            check(
                "a new connection (reconnect) sees the same answer",
                now == after_reviews,
            )
        print(f"smoke 2.12.0 complete: {len(PASSED)} checks passed")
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

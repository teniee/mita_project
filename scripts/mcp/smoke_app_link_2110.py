#!/usr/bin/env python3
"""An expense recorded in the mobile app, linked to its saved bill in ChatGPT.

MITA 2.11.0, Gate 2 (owner decision 2026-11-21 on review G0-01, option 1):
the mobile app never infers that a saved bill was paid, so a bill paid in the
app without a link stays held on the app's forecast. The remedy is ChatGPT's
``update_transaction(obligation_ref=…)`` on the expense the app recorded. This
check drives that flow and fails on any duplicate expense, any reserve that
does not move by exactly the linked amount, or any disagreement between
ChatGPT and the mobile forecast after the link.

    # local full stack: the mobile API and the MCP server on one database
    .venv-mcp/bin/python scripts/mcp/smoke_app_link_2110.py \\
        --mcp-base http://127.0.0.1:18080 --mobile-base http://127.0.0.1:18000 \\
        --database-url postgresql://…@127.0.0.1:5432/<db>?sslmode=disable --state-dir <0700 dir>

    # staging: no mobile API is deployed; the app side runs the mobile routes'
    # own functions in process (scripts/mcp/_app_side_2110.py) through a tunnel
    .venv-mcp/bin/python scripts/mcp/smoke_app_link_2110.py \\
        --mcp-base https://<staging> --app-in-process \\
        --database-url postgresql://…@127.0.0.1:15432/railway --state-dir <0700 dir>

Steps, on a new fictional account (``g211-…@example.test``):

1. The app lays out the month (onboarding: income 2,500, rent 800, savings
   500), saves rent 800 as a monthly bill due today (``origin = 'app'``) and
   records the 800 rent payment. The app's forecast holds the bill.
2. ChatGPT signs in to the same account (over the HTTP mode, the account was
   registered in the app), finds the expense (``list_transactions``) and the
   bill (``get_recurring_expenses``), and links them (``update_transaction``).
3. After the link: still exactly one expense (ChatGPT, the app and the
   database), the same reference; ChatGPT's and the app's reserves both drop
   by 800; the calendar (``get_calendar_month``, ``show_financial_calendar``)
   shows the bill paid once. A retried call is ``unchanged``; unlinking puts
   the hold back in both; relinking releases it again.
4. A bill saved in ChatGPT (car loan 270, ``origin = 'chatgpt'``) and paid in
   the app is linked the same way.
5. A second account can use neither reference and sees nothing of the first.

Never prints a password, token or e-mail. Refuses production hosts
(``scripts/_target_guard.py``). With ``--cleanup`` (needs ``--database-url``)
both accounts are deleted at the end with ``e2e_v2.cleanup``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import secrets
import subprocess
import sys
import uuid
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

import httpx2

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import e2e_v2  # noqa: E402
from _target_guard import ProductionTargetError, assert_writable_target  # noqa: E402

check = e2e_v2.check
D = Decimal
ZONE = ZoneInfo("Europe/Sofia")
REPORT: dict = {"steps": []}


class AppHttp:
    """The mobile app over its real HTTP routes."""

    def __init__(self, base: str):
        self.base, self.token = base, None

    async def _call(self, method: str, path: str, body=None) -> dict:
        async with httpx2.AsyncClient(base_url=self.base, timeout=60) as http:
            headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
            response = await http.request(method, path, json=body, headers=headers)
        check(f"app {method} {path}", response.status_code < 300, response.text[:300])
        return response.json()

    async def register(self, email: str, password: str) -> None:
        body = await self._call(
            "POST",
            "/api/auth/register",
            {"email": email, "password": password, "country": "US"},
        )
        data = body.get("data", body)
        self.token = data["access_token"]

    async def onboard(self, payload: dict) -> None:
        await self._call("POST", "/api/onboarding/submit", payload)

    async def schedule(self, payload: dict) -> None:
        await self._call("POST", "/api/scheduled-expenses/", payload)

    async def spend(self, payload: dict) -> None:
        await self._call("POST", "/api/transactions/", payload)

    async def forecast(self) -> dict:
        return (await self._call("GET", "/api/budget/forecast"))["data"]

    async def listed(self) -> int:
        body = await self._call("GET", "/api/transactions/?limit=100")
        rows = body if isinstance(body, list) else body.get("data", body)
        return len(rows if isinstance(rows, list) else rows.get("transactions", []))


class AppInProcess:
    """The mobile routes' own functions, in process (scripts/mcp/_app_side_2110.py)."""

    def __init__(self, database_url: str, email_file: Path, python: str):
        self.url, self.email_file, self.python = database_url, email_file, python

    def _run(self, op: str, args: Optional[dict] = None) -> dict:
        done = subprocess.run(
            [
                self.python,
                str(HERE / "_app_side_2110.py"),
                "--database-url",
                self.url,
                "--email-file",
                str(self.email_file),
                op,
                "--args",
                json.dumps(args or {}),
            ],
            capture_output=True,
            text=True,
            cwd=ROOT,
            timeout=300,
        )
        last = (done.stdout.strip().splitlines() or ["{}"])[-1]
        check(f"app (in process) {op}", done.returncode == 0, done.stderr[-600:])
        return json.loads(last)

    async def onboard(self, payload: dict) -> None:
        self._run("onboard", payload)

    async def schedule(self, payload: dict) -> None:
        self._run("schedule", payload)

    async def spend(self, payload: dict) -> None:
        self._run(
            "spend",
            {k: payload[k] for k in ("amount", "category", "merchant") if k in payload},
        )

    async def forecast(self) -> dict:
        return self._run("forecast")

    async def listed(self) -> int:
        return self._run("count")["transactions_live"]


def counts(ns, email_file: Path) -> Optional[dict]:
    if not ns.database_url:
        return None
    return AppInProcess(ns.database_url, email_file, ns.api_python)._run("count")


def bill_of(cal: dict, name: str) -> dict:
    found = [b for b in cal["bills"] if b.get("name") == name]
    check(
        f"calendar lists {name}",
        len(found) == 1,
        str([b.get("name") for b in cal["bills"]]),
    )
    return found[0]


def recurring_of(rec: dict, merchant: str) -> dict:
    found = [r for r in rec["scheduled_recurring"] if r.get("merchant") == merchant]
    check(f"get_recurring_expenses lists {merchant}", len(found) == 1, str(rec)[:300])
    return found[0]


async def look(s, app, ns, email_file: Path, label: str, name: str, merchant: str):
    """Every surface at one moment."""
    listed = await s.call("list_transactions", {"limit": 100})
    rec = await s.call("get_recurring_expenses")
    fc = await s.call("get_budget_forecast")
    cal = await s.call("get_calendar_month")
    # The render tool gives the model a short view; the month it draws goes to
    # the component in _meta["mita/calendar"] (the same month as the data tool).
    shown = await s.call("show_financial_calendar", ok=False)
    check(
        "show_financial_calendar succeeds", not shown.is_error, str(shown.content)[:300]
    )
    shown_cal = ((getattr(shown, "meta", None) or {}).get("mita/calendar") or {}).get(
        "month"
    )
    mobile = await app.forecast()
    db = counts(ns, email_file)
    bill = bill_of(cal, name)
    item = recurring_of(rec, merchant)
    view = {
        "label": label,
        "expenses_in_chatgpt": len(listed["transactions"]),
        "expenses_in_app": await app.listed(),
        "db": db,
        "chatgpt": {
            k: fc.get(k)
            for k in ("total_spent", "commitments_reserved", "safe_daily_limit")
        },
        "mobile": {
            k: mobile.get(k)
            for k in ("total_spent", "commitments_reserved", "safe_daily_limit")
        },
        "calendar_bill": {
            k: bill.get(k) for k in ("state", "paid", "outstanding", "paid_dates")
        },
        "show_calendar_bill": (
            {
                k: bill_of(shown_cal, name).get(k)
                for k in ("state", "paid", "outstanding")
            }
            if isinstance(shown_cal, dict) and "bills" in shown_cal
            else "not in structured content"
        ),
        "recurring_due": [
            {k: d.get(k) for k in ("due_date", "amount", "paid", "outstanding")}
            for d in item.get("due_this_month", [])
        ],
    }
    REPORT["steps"].append(view)
    print(
        f"      {label}: "
        + json.dumps({k: view[k] for k in ("chatgpt", "mobile", "calendar_bill")})
    )
    return view, listed, item


def held(view: dict, side: str) -> Decimal:
    return D(str(view[side]["commitments_reserved"]))


async def link_flow(s, app, ns, email_file, *, name, merchant, amount, category, today):
    """The app's expense for this bill, linked in ChatGPT, then retried, unlinked, relinked."""
    before, listed, item = await look(
        s, app, ns, email_file, f"{name}: before link", name, merchant
    )
    ours = [
        t
        for t in listed["transactions"]
        if D(t["amount"]) == D(amount) and t["category"] == category
    ]
    check(
        f"{name}: the app's expense is in ChatGPT, once",
        len(ours) == 1,
        str(ours)[:300],
    )
    expense = ours[0]
    check(f"{name}: not linked yet", expense.get("paid_obligation") is None)
    check(f"{name}: the bill is held (ChatGPT)", held(before, "chatgpt") >= D(amount))
    check(f"{name}: the bill is held (app)", held(before, "mobile") >= D(amount))
    count_before = before["expenses_in_chatgpt"]

    changed = await s.call(
        "update_transaction",
        {"ref": expense["ref"], "obligation_ref": item["obligation_ref"]},
    )
    check(
        f"{name}: update_transaction updated",
        changed["status"] == "updated",
        str(changed)[:300],
    )
    check(
        f"{name}: only the link changed",
        changed["changed_fields"] == ["paid_obligation"],
        str(changed["changed_fields"]),
    )
    check(f"{name}: the same expense", changed["transaction"]["ref"] == expense["ref"])
    paid = changed["transaction"]["paid_obligation"]
    check(
        f"{name}: paid this month's due date",
        paid and paid["due_date"][:7] == today.isoformat()[:7],
        str(paid),
    )

    after, listed, _ = await look(
        s, app, ns, email_file, f"{name}: after link", name, merchant
    )
    check(
        f"{name}: no new expense in ChatGPT",
        after["expenses_in_chatgpt"] == count_before,
    )
    check(
        f"{name}: no new expense in the app",
        after["expenses_in_app"] == before["expenses_in_app"],
    )
    if after["db"]:
        check(
            f"{name}: no new expense in the database",
            after["db"]["transactions_live"] == before["db"]["transactions_live"],
        )
        check(
            f"{name}: one link more",
            after["db"]["obligation_payments"]
            == before["db"]["obligation_payments"] + 1,
        )
    for side in ("chatgpt", "mobile"):
        check(
            f"{name}: {side} reserve drops by exactly {amount}",
            held(before, side) - held(after, side) == D(amount),
            f"{before[side]} -> {after[side]}",
        )
        check(
            f"{name}: {side} spending unchanged",
            D(str(before[side]["total_spent"])) == D(str(after[side]["total_spent"])),
        )
    check(
        f"{name}: ChatGPT and the app hold the same after the link",
        held(after, "chatgpt") == held(after, "mobile"),
        f"{after['chatgpt']} vs {after['mobile']}",
    )
    bill = after["calendar_bill"]
    check(
        f"{name}: the calendar shows it paid once",
        bill["state"] == "paid"
        and D(bill["paid"]) == D(amount)
        and D(bill["outstanding"]) == 0,
        str(bill),
    )
    drawn = after["show_calendar_bill"]
    check(
        f"{name}: the drawn calendar (show_financial_calendar) shows it paid too",
        isinstance(drawn, dict)
        and drawn["state"] == "paid"
        and D(drawn["paid"]) == D(amount),
        str(drawn),
    )

    again = await s.call(
        "update_transaction",
        {"ref": expense["ref"], "obligation_ref": item["obligation_ref"]},
    )
    check(
        f"{name}: a retried link changes nothing",
        again["status"] == "unchanged",
        str(again)[:200],
    )
    retried, _, _ = await look(
        s, app, ns, email_file, f"{name}: after retry", name, merchant
    )
    check(
        f"{name}: still one expense after the retry",
        retried["expenses_in_chatgpt"] == count_before,
    )

    await s.call("update_transaction", {"ref": expense["ref"], "obligation_ref": ""})
    unlinked, _, _ = await look(
        s, app, ns, email_file, f"{name}: after unlink", name, merchant
    )
    for side in ("chatgpt", "mobile"):
        check(
            f"{name}: unlinking holds it again ({side})",
            held(unlinked, side) == held(before, side),
        )
    await s.call(
        "update_transaction",
        {"ref": expense["ref"], "obligation_ref": item["obligation_ref"]},
    )
    relinked, _, _ = await look(
        s, app, ns, email_file, f"{name}: after relink", name, merchant
    )
    for side in ("chatgpt", "mobile"):
        check(
            f"{name}: relinking releases it again ({side})",
            held(relinked, side) == held(after, side),
        )
    return expense["ref"], item["obligation_ref"]


async def run(ns) -> None:
    state = Path(ns.state_dir)
    state.mkdir(mode=0o700, exist_ok=True)
    today = datetime.now(ZONE).date()
    # The app's register route refuses reserved domains such as .test, so an
    # account registered in the app (local runs only) uses the domain of the
    # backend's own tests; ChatGPT-made check accounts use @example.test.
    domain = "example.test" if ns.app_in_process else "mita.app"
    email = f"g211-{uuid.uuid4().hex[:10]}@{domain}"
    email_b = f"g211-{uuid.uuid4().hex[:10]}@example.test"
    password = "G211-" + secrets.token_urlsafe(14) + "!"
    email_file = state / "account_a"
    for path, value in ((email_file, email), (state / "account_b", email_b)):
        path.write_text(value)
        os.chmod(path, 0o600)

    if ns.app_in_process:
        app = AppInProcess(ns.database_url, email_file, ns.api_python)
        conn = await e2e_v2.connect(ns.mcp_base, email, password, register=True)
    else:
        app = AppHttp(ns.mobile_base)
        await app.register(email, password)
        check("an account registered in the app", app.token is not None)
    await app.onboard(
        {
            "income": {"monthly_income": 2500, "additional_income": 0},
            "fixed_expenses": {"rent": 800},
            "goals": {"savings_goal_amount_per_month": 500},
            "timezone": "Europe/Sofia",
        }
    )
    await app.schedule(
        {
            "category": "rent",
            "amount": "800.00",
            "scheduled_date": today.isoformat(),
            "merchant": "Landlord",
            "recurrence": "monthly",
        }
    )
    await app.spend({"amount": "800.00", "category": "rent", "merchant": "Landlord"})
    if not ns.app_in_process:
        # the same account, connected in ChatGPT afterwards: a sign-in
        conn = await e2e_v2.connect(ns.mcp_base, email, password, register=False)

    async with e2e_v2.Session(ns.mcp_base, conn["access"], "g211-conversation") as s:
        db = counts(ns, email_file)
        if db:
            check(
                "the app's bill is stored as made in the app",
                [r["origin"] for r in db["saved"]] == ["app"],
                str(db["saved"]),
            )
        ref1, ob1 = await link_flow(
            s,
            app,
            ns,
            email_file,
            name="Landlord",
            merchant="Landlord",
            amount="800.00",
            category="rent",
            today=today,
        )
        saved = await s.call(
            "add_recurring_expense",
            {
                "name": "Car loan",
                "amount": "270.00",
                "category": "transportation",
                "recurrence": "monthly",
                "day_of_month": today.day,
                "idempotency_key": uuid.uuid4().hex,
            },
        )
        check("a bill saved in ChatGPT", saved is not None)
        await app.spend(
            {"amount": "270.00", "category": "transportation", "merchant": "Bank"}
        )
        db = counts(ns, email_file)
        if db:
            check(
                "origins: the app's bill 'app', ChatGPT's 'chatgpt' with its day",
                [(r["origin"], r["day_of_month"]) for r in db["saved"]]
                == [("app", None), ("chatgpt", today.day)],
                str(db["saved"]),
            )
        ref2, ob2 = await link_flow(
            s,
            app,
            ns,
            email_file,
            name="Car loan",
            merchant="Car loan",
            amount="270.00",
            category="transportation",
            today=today,
        )

    other = await e2e_v2.connect(ns.mcp_base, email_b, password, register=True)
    async with e2e_v2.Session(ns.mcp_base, other["access"], "g211-other") as b:
        refused = await b.call(
            "update_transaction", {"ref": ref1, "obligation_ref": ob1}, ok=False
        )
        check(
            "another account cannot touch the expense",
            refused.is_error,
            str(refused.content)[:200],
        )
        refused = await b.call(
            "add_transaction",
            {
                "amount": "1.00",
                "obligation_ref": ob2,
                "idempotency_key": uuid.uuid4().hex,
            },
            ok=False,
        )
        check(
            "another account cannot pay the bill",
            refused.is_error,
            str(refused.content)[:200],
        )
        mine = await b.call("list_transactions", {"limit": 100})
        check(
            "another account sees no expense of the first", mine["transactions"] == []
        )
        theirs = await b.call("get_recurring_expenses")
        check(
            "another account sees no bill of the first",
            theirs["scheduled_recurring"] == [],
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--mcp-base", required=True)
    parser.add_argument("--mobile-base")
    parser.add_argument("--app-in-process", action="store_true")
    parser.add_argument("--database-url")
    parser.add_argument("--api-python", default=str(ROOT / ".venv-api/bin/python"))
    parser.add_argument("--state-dir", required=True)
    parser.add_argument("--report")
    parser.add_argument("--cleanup", action="store_true")
    ns = parser.parse_args()
    if ns.app_in_process == bool(ns.mobile_base):
        parser.error("give exactly one of --mobile-base or --app-in-process")
    if ns.app_in_process and not ns.database_url:
        parser.error("--app-in-process needs --database-url")
    try:
        assert_writable_target(ns.mcp_base, purpose="the app-expense link check")
    except ProductionTargetError as exc:
        print(f"refused: {exc}")
        return 2
    try:
        asyncio.run(run(ns))
    finally:
        if ns.report:
            Path(ns.report).write_text(json.dumps(REPORT, indent=1, default=str))
        if ns.cleanup and ns.database_url:
            for name in ("account_a", "account_b"):
                path = Path(ns.state_dir) / name
                if path.exists():
                    e2e_v2.cleanup(ns.database_url, path.read_text().strip())
    print(f"ALL {len(e2e_v2.PASSED)} CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())

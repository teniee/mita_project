#!/usr/bin/env python3
"""The mobile app's own paths for one account, called in process (no HTTP).

Used by ``smoke_app_link_2110.py`` where no mobile API is deployed (staging).
Each operation calls exactly what the mobile route calls:

* ``onboard``  — the ``POST /api/onboarding/submit`` route function (the
  app lays out the month);
* ``schedule`` — ``create_scheduled_expense(..., origin=APP_ORIGIN)``, as
  ``POST /api/scheduled-expenses`` does, then its commit;
* ``spend``    — ``add_transaction(user, TxnIn, session)``, as
  ``POST /api/transactions`` does (it commits its own unit of work);
* ``forecast`` — the ``GET /api/budget/forecast`` route function;
* ``count``    — read only: the account's live expenses, links and saved
  payments (origin, kept day), for the duplicate checks.

    .venv-api/bin/python scripts/mcp/_app_side_2110.py \\
        --database-url URL --email-file F <op> [--args '{"amount": "800.00"}']

Prints one JSON object. Never prints the e-mail. Refuses production
(``scripts/_target_guard.py``) and any account outside ``@example.test``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def _urls(url: str):
    """(sync psycopg2 URL, async asyncpg URL, asyncpg connect_args)."""
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))
    sslmode = query.pop("sslmode", None)
    base = parts._replace(query=urlencode(query))
    sync = urlunsplit(base._replace(scheme="postgresql+psycopg2"))
    if sslmode:
        sync += ("&" if "?" in sync else "?") + f"sslmode={sslmode}"
    # The app's own sessions pin the session time zone to UTC
    # (app/core/session.py, app/core/async_session.py); a server whose
    # default zone is another (a laptop's Europe/Sofia) would shift every
    # naive midnight the routes write. Do the same here.
    connect_args = {"server_settings": {"timezone": "UTC"}}
    if sslmode == "disable":
        connect_args["ssl"] = False
    return sync, urlunsplit(base._replace(scheme="postgresql+asyncpg")), connect_args


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--database-url", required=True)
    parser.add_argument("--email-file", required=True, type=Path)
    parser.add_argument(
        "op", choices=["onboard", "schedule", "spend", "forecast", "count"]
    )
    parser.add_argument("--args", default="{}")
    ns = parser.parse_args()
    email = ns.email_file.read_text().strip().lower()
    target = urlsplit(ns.database_url)
    scratch = target.path.lstrip("/").startswith("g211_")
    if not (email.endswith("@example.test") or scratch):
        print(json.dumps({"error": "refused: only @example.test check accounts"}))
        return 2
    host = target.hostname or ""
    if host not in ("127.0.0.1", "localhost"):
        print(json.dumps({"error": "refused: local or tunnelled database only"}))
        return 2
    # The backend's settings are read at import: give it a non-production
    # configuration; the database is the URL above, never another one.
    os.environ["DATABASE_URL"] = ns.database_url
    os.environ.setdefault("ENVIRONMENT", "development")
    os.environ.setdefault("SECRET_KEY", "app-side-2110-not-a-secret-but-long-enough")
    os.environ.setdefault("JWT_SECRET", "app-side-2110-jwt-not-a-secret-long-enough")
    args = json.loads(ns.args)
    sync_url, async_url, connect_args = _urls(ns.database_url)

    from sqlalchemy import create_engine, func, select
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
    from sqlalchemy.orm import Session

    from app.db.models import ObligationPayment, ScheduledExpense, Transaction, User

    engine = create_engine(sync_url, connect_args={"options": "-c timezone=UTC"})
    out: dict = {}
    with Session(engine) as db:
        user = db.query(User).filter(User.email == email).one()
        if ns.op == "onboard":
            from app.api.onboarding.routes import submit_onboarding
            from app.api.onboarding.schemas import OnboardingSubmitRequest

            response = submit_onboarding(
                request=OnboardingSubmitRequest(**args), db=db, current_user=user
            )
            body = json.loads(response.body) if hasattr(response, "body") else response
            out = {"status": (body.get("data") or body).get("status", "ok")}
        elif ns.op == "spend":
            from app.api.transactions.schemas import TxnIn
            from app.api.transactions.services import add_transaction

            txn = TxnIn(
                amount=Decimal(args["amount"]),
                category=args["category"],
                merchant=args.get("merchant"),
                spent_at=datetime.now(timezone.utc),
            )
            created = add_transaction(user, txn, db).transaction
            out = {"created": str(created.id)[:8], "amount": str(created.amount)}
        elif ns.op == "count":
            live = db.scalar(
                select(func.count())
                .select_from(Transaction)
                .where(Transaction.user_id == user.id, Transaction.deleted_at.is_(None))
            )
            links = db.scalar(
                select(func.count())
                .select_from(ObligationPayment)
                .where(ObligationPayment.user_id == user.id)
            )
            saved = db.execute(
                select(
                    ScheduledExpense.category,
                    ScheduledExpense.amount,
                    ScheduledExpense.origin,
                    ScheduledExpense.day_of_month,
                    ScheduledExpense.status,
                    ScheduledExpense.scheduled_date,
                )
                .where(ScheduledExpense.user_id == user.id)
                .order_by(ScheduledExpense.created_at)
            ).all()
            out = {
                "transactions_live": live,
                "obligation_payments": links,
                "saved": [
                    {
                        "category": c,
                        "amount": str(a),
                        "origin": o,
                        "day_of_month": d,
                        "status": s,
                        "scheduled_date": str(sd),
                    }
                    for c, a, o, d, s, sd in saved
                ],
            }
        user_id = user.id
    engine.dispose()

    if ns.op in ("schedule", "forecast"):

        async def run_async() -> dict:
            aengine = create_async_engine(async_url, connect_args=connect_args)
            try:
                async with AsyncSession(aengine, expire_on_commit=False) as adb:
                    auser = await adb.get(User, user_id)
                    if ns.op == "schedule":
                        from app.services.monthly_obligations import APP_ORIGIN
                        from app.services.scheduled_expense_service import (
                            create_scheduled_expense,
                        )

                        row = await create_scheduled_expense(
                            db=adb,
                            user_id=auser.id,
                            category=args["category"],
                            amount=Decimal(args["amount"]).quantize(Decimal("0.01")),
                            scheduled_date=datetime.strptime(
                                args["scheduled_date"], "%Y-%m-%d"
                            ).date(),
                            merchant=args.get("merchant"),
                            recurrence=args.get("recurrence"),
                            origin=APP_ORIGIN,
                        )
                        await adb.commit()
                        return {"scheduled": str(row.id)[:8], "origin": row.origin}
                    from app.api.budget.routes import get_budget_forecast

                    response = await get_budget_forecast(
                        year=None, month=None, user=auser, db=adb
                    )
                    data = json.loads(response.body)["data"]
                    return {
                        k: data.get(k)
                        for k in (
                            "year",
                            "month",
                            "days_remaining",
                            "total_spent",
                            "commitments_reserved",
                            "safe_daily_limit",
                        )
                    }
            finally:
                await aengine.dispose()

        out = asyncio.run(run_async())
    print(json.dumps(out, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())

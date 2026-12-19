"""Read-only provenance of the disputed saved payment "Rent 700" on staging.

Owner brief 2026-12-19, §5: a narrowly scoped, READ-ONLY investigation of the
disputed record in the verified isolated staging database. For every saved
payment of 700.00 that reads like rent, this prints what wrote it and when,
and the account it belongs to — as a label (A, B, …) and facts that identify
no one: whether it is the owner's account (compared with an address kept in a
0600 file, never printed), what kind of address it has (a documented test
pattern or "not a test address"), when it was created, which ChatGPT
connections signed in to it, which MITA operations and tool calls wrote to it
and when, and whether its records match the owner's real-ChatGPT acceptance
script of October 2026 (`docs/chatgpt-app/staging-acceptance-v2.md` §6.1).

Never printed: an e-mail address, a user or row id, a token, a password hash,
a merchant or note the user typed (only whether the payment reads "Rent"), or
an amount other than the disputed 700.00 and the acceptance script's own
figures as yes/no markers.

    railway run --project <staging project id> --environment staging \\
        --service Postgres -- \\
        python scripts/mcp/staging_rent_provenance.py \\
        [--owner-email-file <0600 file>] [--host-port 127.0.0.1:15432]

* The database URL comes from ``DATABASE_URL`` (``railway run``); never an
  argument, never printed. ``--host-port`` swaps only the host and port.
* Refuses unless ``RAILWAY_PROJECT_ID`` is the staging project (production's
  id is refused by name), or ``--local`` against a ``test_*`` database.
* One ``READ ONLY`` transaction with a statement timeout: nothing is written.
* ``--find-owner-by-facts PATH`` writes, with mode 0600, the address of the
  ONE account whose stated facts are the owner's (monthly income 2,000; live
  saved payments 30, 70 and 270 — how the 2.11.0 releases found it) and
  prints only how many accounts matched.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import create_engine, text

STAGING_PROJECT_ID = "497476f2-de93-44b7-b170-2b175c8d5621"
PRODUCTION_PROJECT_ID = "d44d0580-3476-4e46-bc4c-b2d95dac64cd"

CANDIDATES = """
SELECT se.*
FROM scheduled_expenses se
WHERE se.amount = 700
  AND (se.category = 'rent' OR se.merchant ILIKE '%rent%'
       OR se.description ILIKE '%rent%')
ORDER BY se.created_at
"""

OWNER_FACTS = """
SELECT u.id, lower(u.email) AS email
FROM users u
WHERE u.monthly_income = 2000
  AND (SELECT array_agg(se.amount ORDER BY se.amount)
       FROM scheduled_expenses se
       WHERE se.user_id = u.id AND se.deleted_at IS NULL) = ARRAY[30, 70, 270]::numeric[]
"""


class Refused(RuntimeError):
    pass


def database_url(host_port: str | None) -> str:
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise Refused("DATABASE_URL is not set (run it through `railway run`).")
    parts = urlsplit(url)
    if host_port:
        credentials = parts.netloc.rsplit("@", 1)[0] if "@" in parts.netloc else ""
        netloc = f"{credentials}@{host_port}" if credentials else host_port
        parts = parts._replace(netloc=netloc)
    if parts.scheme in ("postgres", "postgresql"):
        parts = parts._replace(scheme="postgresql+psycopg2")
    return urlunsplit(parts)


def check_target(url: str, local: bool) -> str:
    project = os.environ.get("RAILWAY_PROJECT_ID", "").strip()
    if project == PRODUCTION_PROJECT_ID:
        raise Refused("this is the production project: refused.")
    if project == STAGING_PROJECT_ID:
        return "staging"
    if local:
        parts = urlsplit(url)
        if parts.hostname in ("localhost", "127.0.0.1") and parts.path.lstrip(
            "/"
        ).startswith("test"):
            return "local test database"
        raise Refused("--local needs a test_* database on localhost.")
    raise Refused(
        "not inside the staging project's Railway context "
        "(RAILWAY_PROJECT_ID is missing or another project)."
    )


def address_kind(email: str) -> str:
    """What kind of address, never the address."""
    email = (email or "").lower()
    if re.fullmatch(r"v2e2e_[0-9a-f]+@example\.test", email):
        return "e2e_v2 script account (v2e2e_*@example.test)"
    if email.startswith("chatgpt-v2-") and email.endswith("@example.test"):
        return "acceptance v2 test address (chatgpt-v2-*@example.test)"
    if email == "staging-review@example.test":
        return "seeded review account"
    if re.search(r"@example\.(test|com|org)$", email):
        return "other documented test address (@example.*)"
    return "not a test address (not printed)"


def day(value) -> str | None:
    return None if value is None else str(value)[:19]


def columns(conn, table: str) -> set:
    return {
        name
        for (name,) in conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = :t"
            ),
            {"t": table},
        )
    }


def account_facts(conn, uid, label: str, owner_email: str | None) -> dict:
    user = (
        conn.execute(
            text(
                "SELECT lower(email) AS email, created_at, currency, timezone,"
                " monthly_income, savings_goal, country, last_login, token_version"
                " FROM users WHERE id = :u"
            ),
            {"u": uid},
        )
        .mappings()
        .one()
    )
    profile = (
        conn.execute(
            text(
                "SELECT household_size, usage_analytics_enabled, created_at,"
                " income_confirmed_at, country_source"
                " FROM mcp_user_profiles WHERE user_id = :u"
            ),
            {"u": uid},
        )
        .mappings()
        .first()
    )
    out = {
        "label": label,
        "is_owner_account": (
            None if owner_email is None else user["email"] == owner_email
        ),
        "address_kind": address_kind(user["email"]),
        "account_created_at": day(user["created_at"]),
        "last_login": day(user["last_login"]),
        "token_version": user["token_version"],
        "currency": user["currency"],
        "timezone": user["timezone"],
        "matches_acceptance_v2_profile": {
            "monthly_income_2500": user["monthly_income"] == Decimal("2500"),
            "savings_goal_400": user["savings_goal"] == Decimal("400"),
            "household_of_2": bool(profile and profile["household_size"] == 2),
        },
        "mcp_profile_created_at": day(profile and profile["created_at"]),
        "usage_statistics_on": bool(profile and profile["usage_analytics_enabled"]),
    }
    # the account's records, as counts and the acceptance script's markers
    txn = conn.execute(
        text(
            "SELECT to_char(spent_at, 'YYYY-MM') AS month,"
            " count(*) FILTER (WHERE deleted_at IS NULL) AS live,"
            " count(*) FILTER (WHERE deleted_at IS NOT NULL) AS deleted"
            " FROM transactions WHERE user_id = :u GROUP BY 1 ORDER BY 1"
        ),
        {"u": uid},
    ).fetchall()
    out["transactions_by_month"] = {m: {"live": lv, "deleted": d} for m, lv, d in txn}

    def exists(sql: str) -> bool:
        return bool(
            conn.execute(
                text(
                    f"SELECT EXISTS (SELECT 1 FROM transactions WHERE user_id = :u AND {sql})"
                ),
                {"u": uid},
            ).scalar()
        )

    out["acceptance_v2_markers"] = {
        "groceries_30_00_at_lidl": exists(
            "amount = 30.00 AND merchant ILIKE '%lidl%' AND deleted_at IS NULL"
        ),
        "fuel_55": exists("amount = 55 AND deleted_at IS NULL"),
        "coffee_8_deleted": exists("amount = 8 AND deleted_at IS NOT NULL"),
        "groceries_300_320_360_on_the_10th_jul_aug_sep": all(
            exists(
                f"amount = {a} AND spent_at::date = date '2026-{m:02d}-10'"
                " AND deleted_at IS NULL"
            )
            for a, m in ((300, 7), (320, 8), (360, 9))
        ),
        "receipt_lines_on_13_oct": conn.execute(
            text(
                "SELECT count(*) FROM transactions WHERE user_id = :u"
                " AND spent_at::date = date '2026-10-13' AND deleted_at IS NULL"
            ),
            {"u": uid},
        ).scalar(),
        "feedback_categorization_confusing": bool(
            conn.execute(
                text(
                    "SELECT EXISTS (SELECT 1 FROM product_feedback WHERE user_id = :u"
                    " AND message ILIKE '%categorization%')"
                ),
                {"u": uid},
            ).scalar()
        ),
    }
    plans = conn.execute(
        text(
            "SELECT to_char(date, 'YYYY-MM') AS month, count(*),"
            " min(created_at), max(created_at),"
            " count(*) FILTER (WHERE category = 'rent' OR plan_json ? 'rent')"
            " FROM daily_plan WHERE user_id = :u GROUP BY 1 ORDER BY 1"
        ),
        {"u": uid},
    ).fetchall()
    out["plan_months"] = {
        m: {
            "rows": n,
            "first_written": day(a),
            "last_written": day(b),
            "rows_with_a_rent_line": r,
        }
        for m, n, a, b, r in plans
    }
    out["setup_answers"] = [
        {"topic": t, "answer": a, "answered_at": day(w)}
        for t, a, w in conn.execute(
            text(
                "SELECT topic, answer, answered_at FROM mcp_setup_answers"
                " WHERE user_id = :u ORDER BY answered_at"
            ),
            {"u": uid},
        )
    ]
    ops = conn.execute(
        text(
            "SELECT operation, count(*), min(created_at), max(created_at)"
            " FROM mcp_idempotency_keys WHERE user_id = :u GROUP BY 1 ORDER BY 3"
        ),
        {"u": uid},
    ).fetchall()
    out["mitas_writes_by_operation"] = {
        op: {"count": n, "first": day(a), "last": day(b)} for op, n, a, b in ops
    }
    out["oauth"] = oauth_facts(conn, uid)
    out["tool_calls"] = tool_call_facts(conn, uid)
    return out


def oauth_facts(conn, uid) -> dict:
    families = conn.execute(
        text(
            "SELECT family_id, client_id, min(created_at), max(created_at),"
            " bool_or(revoked_at IS NULL AND rotated_at IS NULL AND expires_at > now())"
            " FROM mcp_oauth_refresh_tokens WHERE user_id = :u"
            " GROUP BY 1, 2 ORDER BY 3"
        ),
        {"u": uid},
    ).fetchall()
    codes = conn.execute(
        text(
            "SELECT created_at FROM mcp_oauth_authorization_codes"
            " WHERE user_id = :u ORDER BY 1"
        ),
        {"u": uid},
    ).fetchall()
    clients = {}
    for _family, client_id, first, last, live in families:
        info = (
            conn.execute(
                text(
                    "SELECT client_info->>'client_name' AS name, created_at"
                    " FROM mcp_oauth_clients WHERE client_id = :c"
                ),
                {"c": client_id},
            )
            .mappings()
            .first()
        )
        other_users = conn.execute(
            text(
                "SELECT count(DISTINCT user_id) FROM mcp_oauth_refresh_tokens"
                " WHERE client_id = :c AND user_id <> :u"
            ),
            {"c": client_id, "u": uid},
        ).scalar()
        key = hashlib.sha256(client_id.encode()).hexdigest()[:8]
        entry = clients.setdefault(
            key,
            {
                "client_name": info and info["name"],
                "client_registered_at": day(info and info["created_at"]),
                "connections": 0,
                "first_sign_in": day(first),
                "last_token": day(last),
                "connection_live_now": False,
                "other_accounts_signed_in_with_this_client": other_users,
            },
        )
        entry["connections"] += 1
        entry["last_token"] = max(entry["last_token"] or "", day(last) or "")
        entry["connection_live_now"] = entry["connection_live_now"] or bool(live)
    return {
        "authorization_codes": [day(c) for (c,) in codes],
        "clients": clients,
    }


def tool_call_facts(conn, uid) -> dict:
    present = {
        name
        for (name,) in conn.execute(
            text(
                "SELECT table_schema || '.' || table_name"
                " FROM information_schema.tables"
            )
        )
    }
    if not {"analytics.events", "public.analytics_identities"} <= present:
        return {"available": False}
    key = conn.execute(
        text("SELECT user_key FROM analytics_identities WHERE user_id = :u"),
        {"u": uid},
    ).scalar()
    if key is None:
        return {"available": True, "recorded": "no usage statistics for this account"}
    rows = conn.execute(
        text(
            "SELECT occurred_at, tool_name, status, locale, server_version,"
            " surface, session_key FROM analytics.events WHERE user_key = :k"
            " AND tool_name IN ('add_recurring_expense', 'save_monthly_budget',"
            " 'update_financial_profile', 'get_recurring_expenses')"
            " ORDER BY occurred_at"
        ),
        {"k": key},
    ).fetchall()
    by_version = Counter(
        {
            version or "unknown": n
            for version, n in conn.execute(
                text(
                    "SELECT server_version, count(*) FROM analytics.events"
                    " WHERE user_key = :k GROUP BY 1"
                ),
                {"k": key},
            )
        }
    )
    return {
        "available": True,
        "calls": [
            {
                "at": day(at),
                "tool": tool,
                "status": status,
                # ChatGPT sends openai/locale; MITA's scripts do not
                "locale": locale,
                "server_version": version,
                "surface": surface,
                "conversation": (session or "")[:8] or None,
            }
            for at, tool, status, locale, version, surface, session in rows
        ],
        "events_by_server_version": dict(by_version),
    }


def investigate(conn, owner_email: str | None) -> dict:
    conn.execute(text("SET TRANSACTION READ ONLY"))
    conn.execute(text("SET LOCAL statement_timeout = '30s'"))
    conn.execute(text("SET LOCAL TIME ZONE 'UTC'"))
    out = {
        "alembic": conn.execute(text("SELECT version_num FROM alembic_version"))
        .scalars()
        .all(),
        "system_identifier": str(
            conn.execute(
                text("SELECT system_identifier FROM pg_control_system()")
            ).scalar()
        ),
        "accounts": conn.execute(text("SELECT count(*) FROM users")).scalar(),
    }
    sched_cols = columns(conn, "scheduled_expenses")
    rows = conn.execute(text(CANDIDATES)).mappings().fetchall()
    labels: dict = {}
    out["rows"] = []
    for row in rows:
        uid = row["user_id"]
        if uid not in labels:
            labels[uid] = chr(ord("A") + len(labels))
        linked = conn.execute(
            text(
                "SELECT count(*) FROM obligation_payments WHERE scheduled_expense_id = :s"
            ),
            {"s": row["id"]},
        ).scalar()
        written_by = conn.execute(
            text(
                "SELECT operation, created_at, user_id = :u AS same_account"
                " FROM mcp_idempotency_keys"
                " WHERE resource_ids::text LIKE '%' || :s || '%' ORDER BY created_at"
            ),
            {"s": str(row["id"]), "u": uid},
        ).fetchall()
        out["rows"].append(
            {
                "account": labels[uid],
                "reads_rent": (row["merchant"] or row["description"] or "")
                .strip()
                .lower()
                == "rent",
                "category": row["category"],
                "amount": str(row["amount"]),
                "recurrence": row["recurrence"],
                "first_date": str(row["scheduled_date"])[:10],
                "day_of_month": row.get("day_of_month"),
                "status": row["status"],
                "origin": (
                    row.get("origin") if "origin" in sched_cols else "column absent"
                ),
                "ends_on": (
                    (str(row["ends_on"]) if row.get("ends_on") else None)
                    if "ends_on" in sched_cols
                    else "column absent"
                ),
                "created_at": day(row["created_at"]),
                "updated_at": day(row["updated_at"]),
                "deleted_at": day(row["deleted_at"]),
                "processed_at": day(row["processed_at"]),
                "linked_payments": linked,
                "written_by_mita_operation": [
                    {"operation": op, "at": day(at), "same_account": same}
                    for op, at, same in written_by
                ],
            }
        )
    out["account_facts"] = [
        account_facts(conn, uid, label, owner_email) for uid, label in labels.items()
    ]
    # the other paths that write a rent of 700: e2e_v2 leaves its account
    # only when run without --database-url; benchmark_capacity refuses any
    # database but a local *capacity* one
    left = conn.execute(
        text(
            "SELECT created_at FROM users WHERE email ~ '^v2e2e_[0-9a-f]+@example\\.test$'"
            " ORDER BY 1"
        )
    ).fetchall()
    out["e2e_v2_accounts_left"] = [day(c) for (c,) in left]
    out["benchmark_rows"] = conn.execute(
        text(
            "SELECT count(*) FROM scheduled_expenses"
            " WHERE merchant IN ('Payee 1', 'Payee 2', 'Payee 3')"
        )
    ).scalar()
    out["accounts_with_the_acceptance_v2_profile"] = conn.execute(
        text(
            "SELECT count(*) FROM users u JOIN mcp_user_profiles p ON p.user_id = u.id"
            " WHERE u.monthly_income = 2500 AND p.household_size = 2"
        )
    ).scalar()
    return out


def find_owner(conn, path: Path) -> dict:
    conn.execute(text("SET TRANSACTION READ ONLY"))
    found = conn.execute(text(OWNER_FACTS)).fetchall()
    if len(found) == 1:
        path.touch(mode=0o600, exist_ok=True)
        os.chmod(path, 0o600)
        path.write_text(found[0][1] + "\n")
    return {"accounts_matching_the_owners_stated_facts": len(found)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--owner-email-file", type=Path)
    parser.add_argument("--find-owner-by-facts", type=Path)
    parser.add_argument("--host-port", help="host:port of a tunnel's local end")
    parser.add_argument("--local", action="store_true")
    args = parser.parse_args(argv)
    try:
        owner = None
        if args.owner_email_file:
            owner = args.owner_email_file.read_text().strip().lower()
            if "@" not in owner:
                raise Refused("the e-mail file does not hold an e-mail address.")
        url = database_url(args.host_port)
        target = check_target(url, args.local)
    except (Refused, OSError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    engine = create_engine(url, pool_pre_ping=False)
    with engine.connect() as conn:
        with conn.begin():
            if args.find_owner_by_facts:
                result = find_owner(conn, args.find_owner_by_facts)
            else:
                result = investigate(conn, owner)
    engine.dispose()
    print(
        json.dumps({"target": target, **result}, indent=1, sort_keys=True, default=str)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

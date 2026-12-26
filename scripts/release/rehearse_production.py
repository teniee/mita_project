#!/usr/bin/env python3
"""Rehearse the production release, and every way back from it.

Fictional people, a local PostgreSQL, the three real builds started with
``bash start.sh`` as Railway starts them:

* LIVE      what production runs today; its schema is 0036
* RECOVERY  the pinned 0047 recovery code with 0048 through 0050 overlaid
            in a private rehearsal copy. The pinned checkout is unchanged.
* RELEASE   this checkout

    PGHOST=localhost PGUSER=... REDIS_URL=redis://localhost:6379/9 \\
        python scripts/release/rehearse_production.py \\
        --live DIR --recovery DIR --live-bin VENV/bin --recovery-bin VENV/bin \\
        --release-bin VENV/bin [--pg "docker exec -i NAME"] [--report FILE]

Run it with the ChatGPT service's Python (requirements-mcp.lock): it signs up
and records through that service too. It works only on this computer's server,
in databases whose names begin with ``mita_rehearsal_``, and drops them at the
end. What each part proves is in docs/release/recovery.md.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import psycopg2

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "mcp"), str(ROOT / "scripts")]
from e2e_v2 import Session, connect  # noqa: E402

PREFIX = "mita_rehearsal_"
PASSWORD = "Fictional!Person#2026"
OLD, NEW = "0036", "0050"
TODAY = date.today()
MONTH = f"{TODAY.year}/{TODAY.month}"
RESULTS: list = []
FACTS: list = []


def check(name: str, ok: bool, detail: object = "") -> None:
    RESULTS.append((name, bool(ok)))
    print(
        f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  [{detail}]"),
        flush=True,
    )


def fact(text: str) -> None:
    FACTS.append(text)
    print(f"      {text}", flush=True)


def part(title: str) -> None:
    RESULTS.append((title, None))
    print(f"\n== {title}", flush=True)


# --- the server ---------------------------------------------------------------


class Server:
    def __init__(self, tools: str):
        self.host = os.environ.get("PGHOST", "localhost")
        if self.host not in ("localhost", "127.0.0.1", "::1"):
            raise SystemExit("This rehearsal only ever runs on this computer's server.")
        self.port = os.environ.get("PGPORT", "5432")
        self.user = os.environ["PGUSER"]
        self.password = os.environ.get("PGPASSWORD", "")
        self.tools = tools.split()

    def url(
        self, name: str, user: str = "", password: str = "", extra: str = ""
    ) -> str:
        login = user or self.user
        secret = password or ("" if user else self.password)
        login += f":{secret}" if secret else ""
        return f"postgresql://{login}@{self.host}:{self.port}/{name}?sslmode=disable{extra}"

    def sql(self, name: str, *statements: str):
        """Run them one by one outside a transaction; the last one's rows."""
        conn = psycopg2.connect(self.url(name))
        conn.autocommit = True
        try:
            with conn.cursor() as cur:
                for statement in statements:
                    cur.execute(statement)
                return cur.fetchall() if cur.description else None
        finally:
            conn.close()

    def one(self, name: str, query: str):
        return self.sql(name, query)[0][0]

    @contextmanager
    def transaction(self, name: str, *statements: str):
        """Something another program is in the middle of."""
        conn = psycopg2.connect(self.url(name))
        with conn.cursor() as cur:
            for statement in statements:
                cur.execute(statement)
            try:
                yield
            finally:
                conn.rollback()
                conn.close()

    def tool(self, program: str, *arguments: str, stdin=None, stdout=None):
        """pg_dump, pg_restore or psql, over standard input and output."""
        command = [*self.tools, program, "-U", self.user]
        if not self.tools:
            command += ["-h", self.host, "-p", self.port]
        return subprocess.run(
            [*command, *arguments],
            stdin=stdin,
            stdout=stdout or subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

    def create(self, name: str, *more: str) -> str:
        self.sql("postgres", f"DROP DATABASE IF EXISTS {PREFIX}{name}")
        self.sql("postgres", f"CREATE DATABASE {PREFIX}{name} {' '.join(more)}")
        return PREFIX + name

    def drop_all(self) -> None:
        query = f"SELECT datname FROM pg_database WHERE datname LIKE '{PREFIX}%'"
        for (name,) in self.sql("postgres", query):
            self.sql("postgres", f"DROP DATABASE {name} WITH (FORCE)")

    def dump(self, name: str, path: Path, *more: str) -> str:
        with path.open("wb") as out:
            done = self.tool("pg_dump", "-Fc", *more, "-d", name, stdout=out)
        if done.returncode:
            raise SystemExit(done.stderr.decode())
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def restore(self, path: Path, name: str) -> int:
        with path.open("rb") as dump:
            return self.tool(
                "pg_restore", "--exit-on-error", "--no-owner", "--no-acl", "-d", name,
                stdin=dump,
            ).returncode  # fmt: skip


def comparison(server: Server, first: str, second: str, *options: str):
    """The operator's own tool, started."""
    return subprocess.Popen(
        [sys.executable, str(HERE.with_name("compare_databases.py")), *options],
        env={
            **os.environ,
            "FIRST_URL": server.url(first),
            "SECOND_URL": server.url(second),
        },
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def compare(server: Server, first: str, second: str, *options: str):
    """(exit status, what it printed)"""
    program = comparison(server, first, second, *options)
    said, _ = program.communicate()
    return program.returncode, said


def preflight(server: Server, name: str, *options: str):
    """(exit status, what it printed) of the check before a migration"""
    with HERE.with_name("preflight.sql").open("rb") as script:
        done = server.tool("psql", "-d", name, *options, "-f", "-", stdin=script)
    return done.returncode, (done.stdout + done.stderr).decode()


def changed_tables(server: Server, first: str, second: str, folder: Path) -> dict:
    """{table: {"-": n, "+": n, "~": n}} of the rows that differ."""
    rows = folder / f"rows-{uuid.uuid4().hex}.txt"
    compare(server, first, second, "--rows", str(rows))
    found: dict = {}
    for line in rows.read_text().splitlines():
        table, kind, _ = line.split("\t", 2)
        kinds = found.setdefault(table, {"-": 0, "+": 0, "~": 0})
        kinds[kind] += 1
    return found


# --- the builds ---------------------------------------------------------------


class Build:
    """One checkout and its packages, started as Railway starts it."""

    def __init__(self, name: str, folder: Path, bin_: Path, port: int, logs: Path):
        self.name, self.folder, self.port, self.logs = name, folder, port, logs
        self.base = f"http://127.0.0.1:{port}"
        self.environment = {
            "PATH": f"{bin_}:{os.environ['PATH']}",
            "HOME": os.environ["HOME"],
            "LANG": "C.UTF-8",
            "ENVIRONMENT": "production",
            "PORT": str(port),
            "REDIS_URL": os.environ["REDIS_URL"],
            "SECRET_KEY": KEYS["SECRET_KEY"],
            "JWT_SECRET": KEYS["JWT_SECRET"],
            "OPENAI_API_KEY": "sk-rehearsal-not-a-key",
            "FIREBASE_JSON": "{}",
        }
        self.process = None

    def start(self, url: str, seconds: int = 90, **more: str):
        """Wait until it is healthy (True) or gives up (False)."""
        self.log = self.logs / f"{self.name}-{uuid.uuid4().hex[:6]}.log"
        with self.log.open("wb") as out:
            self.process = subprocess.Popen(
                ["bash", "start.sh"],
                cwd=self.folder,
                env={**self.environment, "DATABASE_URL": url, **more},
                stdout=out,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        return self.healthy(seconds)

    def healthy(self, seconds: int) -> bool:
        end = time.time() + seconds
        while time.time() < end:
            if self.process.poll() is not None:
                return False
            if self.call("GET", "/health")[0] == 200:
                return True
            time.sleep(0.25)
        self.stop()
        return False

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait()

    def said(self, text: str) -> bool:
        return text in self.log.read_text(errors="replace")

    def call(self, method: str, path: str, body=None, token: str = ""):
        request = urllib.request.Request(self.base + path, method=method)
        request.add_header("Content-Type", "application/json")
        if token:
            request.add_header("Authorization", f"Bearer {token}")
        data = json.dumps(body).encode() if body is not None else None
        try:
            with urllib.request.urlopen(request, data, timeout=40) as answer:
                return answer.status, json.loads(answer.read() or b"null")
        except urllib.error.HTTPError as error:
            return error.code, None
        except (OSError, ValueError):
            return 0, None

    # A person using the app

    def sign_up(self, who: str) -> str:
        said = {"email": address(who), "password": PASSWORD, "country": "US"}
        status, body = self.call("POST", "/api/auth/register", said)
        check(f"{self.name}: {who} signs up", status == 201, status)
        token = body["data"]["access_token"]
        answers = {
            "income": {"monthly_income": 6000, "additional_income": 0},
            "fixed_expenses": {"rent": 1500, "utilities": 200},
            "spending_habits": {"dining_out_per_month": 4},
            "goals": {"savings_goal_amount_per_month": 400},
            "region": "US",
        }
        status, _ = self.call("POST", "/api/onboarding/submit", answers, token)
        check(f"{self.name}: {who} gets a budget", status == 200, status)
        later = (TODAY + timedelta(days=10)).isoformat()
        for path, body in (
            ("/api/habits/", {"title": "Write it down"}),
            (
                "/api/scheduled-expenses/",
                {"category": "utilities", "amount": "60.00", "scheduled_date": later},
            ),
        ):
            status, _ = self.call("POST", path, body, token)
            check(
                f"{self.name}: {who} saves {path[5:-1]}", status in (200, 201), status
            )
        return token

    def spend(self, token: str, amount: str) -> int:
        now = datetime.now(timezone.utc).isoformat()
        body = {"amount": amount, "category": "groceries", "spent_at": now}
        return self.call("POST", "/api/transactions/", body, token)[0]

    def expenses(self, token: str) -> list:
        status, body = self.call("GET", "/api/transactions/", token=token)
        rows = body.get("data", body) if isinstance(body, dict) else body
        return rows if status == 200 else [status]

    def waitlist_works(self) -> None:
        """The form on mitafinance.com posts to this API."""
        said = {"email": f"visitor-{uuid.uuid4().hex[:8]}@example.com"}
        status, body = self.call("POST", "/api/waitlist/join", said)
        ok = status == 201 and body["ref_code"]
        check(f"{self.name}: the website's waitlist form works", ok, status)

    def works_for(self, who: str, token: str) -> None:
        """Every screen a person opens, and one expense."""
        said = {"email": address(who), "password": PASSWORD}
        answers = {"sign-in": self.call("POST", "/api/auth/login", said)[0]}
        for path in (
            "/api/users/me",
            "/api/dashboard",
            f"/api/calendar/saved/{MONTH}",
            "/api/budget/forecast",
            "/api/goals/",
            "/api/scheduled-expenses/",
        ):
            answers[path] = self.call("GET", path, token=token)[0]
        before = len(self.expenses(token))
        answers["new expense"] = self.spend(token, "12.34")
        wrong = {k: v for k, v in answers.items() if v not in (200, 201)}
        check(f"{self.name}: every screen works for {who}", not wrong, wrong)
        check(
            f"{self.name}: {who}'s new expense is in the list",
            len(self.expenses(token)) == before + 1,
        )


class ChatGPT(Build):
    """The ChatGPT service of the release, as its own database role."""

    def start(self, url: str, seconds: int = 60, **more: str):
        self.base = f"http://localhost:{self.port}"
        self.log = self.logs / f"chatgpt-{uuid.uuid4().hex[:6]}.log"
        with self.log.open("wb") as out:
            self.process = subprocess.Popen(
                [sys.executable, "-m", "app.mcp"],
                cwd=self.folder,
                env={
                    **self.environment,
                    **KEYS,
                    "ENVIRONMENT": "test",
                    "DATABASE_URL": url,
                    "MCP_PUBLIC_URL": self.base,
                    "OPENAI_APPS_CHALLENGE_TOKEN": "rehearsal",
                },
                stdout=out,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        return self.healthy(seconds)

    def tools(self, token: str, *calls) -> list:
        """What each tool answered, or None where it reported an error."""

        async def run():
            async with Session(self.base, token, "rehearsal") as s:
                answers = [await s.call(name, args, ok=False) for name, args in calls]
            self.errors = [str(a.content)[:300] for a in answers if a.is_error]
            return [None if a.is_error else a.structured_content for a in answers]

        return asyncio.run(run())

    def sign_up(self, who: str) -> str:
        granted = asyncio.run(connect(self.base, address(who), PASSWORD, register=True))
        return granted["access"]


def address(who: str) -> str:
    return f"{who.lower()}@example.com"


def once() -> dict:
    return {"idempotency_key": uuid.uuid4().hex}


# --- fictional data -----------------------------------------------------------

BULK = """
INSERT INTO users (id, email, password_hash, country, created_at, currency, monthly_income,
    timezone, savings_goal, budget_method, notifications_enabled, dark_mode_enabled,
    has_onboarded, failed_login_attempts, updated_at, token_version,
    password_reset_attempts, email_verified)
  SELECT gen_random_uuid(), 'fictional' || g || '@example.com', 'x', 'US', now(), 'USD',
    2000 + g, 'UTC', 100, '50/30/20 Rule', true, false, true, 0, now(), 0, 0, false
    FROM generate_series(1, 1000) g;
INSERT INTO transactions (id, user_id, category, amount, currency, spent_at, created_at,
    is_recurring, updated_at)
  SELECT gen_random_uuid(), u.id, (array['groceries', 'dining', 'gas'])[1 + g % 3],
    round((random() * 90 + 1)::numeric, 2), 'USD', now() - random() * 200 * interval '1 day',
    now(), false, now() FROM users u, generate_series(1, 100) g WHERE u.password_hash = 'x';
INSERT INTO scheduled_expenses (user_id, category, amount, scheduled_date, recurrence, status)
  SELECT u.id, 'rent', round((random() * 900 + 5)::numeric, 2), current_date + g,
    'monthly', 'pending' FROM users u, generate_series(1, 5) g WHERE u.password_hash = 'x';
INSERT INTO daily_plan (user_id, date, category, planned_amount, spent_amount, status)
  SELECT u.id, date_trunc('month', now()) + d * interval '1 day', c,
    round((random() * 20)::numeric, 2), 0, 'green'
    FROM users u, generate_series(0, 27) d, unnest(array['dining', 'clothing']) c
   WHERE u.password_hash = 'x'
"""
BY_TYPE = {
    "uuid": "gen_random_uuid()",
    "boolean": "false",
    "date": "current_date",
    "timestamp with time zone": "now()",
    "timestamp without time zone": "now()",
    "jsonb": "'{}'",
    "json": "'{}'",
    "ARRAY": "'{}'",
}


def fill_empty_tables(server: Server, name: str) -> list:
    """One row in every table that has none, so that a backup, a migration or a
    way back that loses any table is seen. Returns the tables it could not fill."""
    left, before = None, []
    while left is None or left != before:
        before, left = left, []
        tables = """
            SELECT table_schema || '.' || table_name FROM information_schema.tables
             WHERE table_type = 'BASE TABLE' AND table_schema IN ('public', 'analytics')
             ORDER BY 1"""
        for (table,) in server.sql(name, tables):
            if server.one(name, f"SELECT count(*) FROM {table}"):
                continue
            columns = server.sql(
                name,
                f"""SELECT a.attname, format_type(a.atttypid, NULL), a.atttypmod - 4,
                       (SELECT confrelid::regclass || '|' || f.attname FROM pg_constraint k
                          JOIN pg_attribute f ON f.attrelid = k.confrelid
                           AND f.attnum = k.confkey[1]
                         WHERE k.conrelid = a.attrelid AND k.contype = 'f'
                           AND k.conkey = ARRAY[a.attnum] LIMIT 1)
                      FROM pg_attribute a WHERE a.attrelid = '{table}'::regclass
                       AND a.attnum > 0 AND NOT a.attisdropped
                       AND (a.attnotnull OR a.attname = 'user_id') AND NOT a.atthasdef""",
            )
            values = {}
            for column, kind, longest, link in columns:
                if link or column == "user_id":
                    target, key = (link or "users|id").split("|")
                    cast = f"::text::{kind}"
                    values[column] = f"(SELECT {key}{cast} FROM {target} LIMIT 1)"
                elif kind in BY_TYPE:
                    values[column] = BY_TYPE[kind]
                elif "char" in kind or kind == "text":
                    text = secrets.token_hex(4)
                    values[column] = f"'{text[:longest] if longest > 0 else text}'"
                else:
                    values[column] = "1"
            into = f"({', '.join(values)}) VALUES ({', '.join(values.values())})"
            try:
                server.sql(
                    name,
                    f"INSERT INTO {table} " + (into if values else "DEFAULT VALUES"),
                )
            except psycopg2.Error:
                left.append(table)
    return left


# --- the rehearsal ------------------------------------------------------------


def backup_is_checked(server, live, old, token, folder) -> str:
    part("A backup is trusted only after it was restored and compared")
    check("LIVE is up on 0036", old.start(server.url(live)), old.log)
    dump = folder / "backup.dump"
    started = time.time()
    restored = server.create("restored")
    tool = comparison(server, live, restored, "--hold")
    moment = tool.stdout.readline().split("=")[-1].strip()
    spent = [old.spend(token, "5.00")]
    digest = server.dump(live, dump, f"--snapshot={moment}")
    spent.append(old.spend(token, "5.00"))
    check(
        "the dump restores into an empty database", server.restore(dump, restored) == 0
    )
    said, _ = tool.communicate("\n")
    check(
        "it is identical to the moment it was taken of, while expenses are recorded",
        tool.returncode == 0 and "IDENTICAL" in said and spent == [201, 201],
        said[-400:],
    )
    fact(f"{dump.stat().st_size / 1e6:.1f} MB, sha256 {digest[:16]}…, dump, restore and"
         f" comparison {time.time() - started:.1f} s")  # fmt: skip
    for line in said.splitlines():
        if re.match(
            r"public\.(users|transactions|daily_plan|scheduled_expenses):", line
        ):
            fact(line.removeprefix("public."))

    # A check that cannot fail proves nothing
    cut = folder / "cut.dump"
    cut.write_bytes(dump.read_bytes()[: dump.stat().st_size * 6 // 10])
    broken = server.create("broken")
    refused = server.restore(cut, broken) != 0 or compare(server, live, broken)[0] != 0
    check("a dump cut short is noticed", refused)
    server.sql(broken, "DROP SCHEMA public CASCADE", "CREATE SCHEMA public")
    server.create("broken")
    server.restore(dump, broken)
    server.sql(
        broken,
        "UPDATE transactions SET amount = amount + 0.01 WHERE id ="
        " (SELECT id FROM transactions ORDER BY id LIMIT 1)",
        "DELETE FROM goals WHERE id = (SELECT id FROM goals ORDER BY id LIMIT 1)",
        "ALTER TABLE daily_plan DROP CONSTRAINT uq_daily_plan_user_date_category",
    )
    status, said = compare(server, live, broken)
    check(
        "one cent, one lost row and one lost index are each noticed",
        status == 1
        and "0 only in SECOND, 1 changed (in amount" in said
        and re.search(r"public\.goals: .* 1 only in FIRST", said)
        and "indexes: 1 only in FIRST" in said,
        said,
    )
    return restored


def migration_fails(server, live, restored, old, recovery, release, token, folder):
    part("The migration fails: nothing is written and the old build goes on")
    status, said = preflight(server, live)
    check("the check before the migration says GO", status == 0 and "GO" in said, said)
    revision = "SELECT version_num FROM alembic_version"
    shape = "SELECT count(*) FROM pg_class WHERE relkind IN ('r', 'i', 'v', 'S')"
    objects = server.one(live, shape)

    def nothing_happened(what: str) -> None:
        check(
            f"{what}: the database is still at 0036", server.one(live, revision) == OLD
        )
        check(
            f"{what}: no table, index or view is left behind",
            server.one(live, shape) == objects,
        )
        check(
            f"{what}: the old build still records an expense",
            old.spend(token, "5.00") == 201,
        )

    reading = "LOCK TABLE scheduled_expenses IN ACCESS SHARE MODE"
    with server.transaction(live, reading):
        status, said = preflight(server, live, "-v", "seconds=0")
        check("… and STOP while a transaction is open", status == 3, said)
        started = time.time()
        limited = server.url(live, extra="&options=-c%20lock_timeout%3D5000")
        up = recovery.start(server.url(live), MIGRATION_DATABASE_URL=limited)
        seconds = time.time() - started
    check(
        "a table somebody is reading: the new build gives up", not up and seconds < 40
    )
    check("… and says why", recovery.said("lock timeout"), recovery.log)
    fact(f"it gave up {seconds:.0f} s after its start, with lock_timeout = 5 s")
    nothing_happened("blocked")

    server.sql(live, "CREATE TABLE mcp_money_requests (note text)")
    up = release.start(server.url(live))
    server.sql(live, "DROP TABLE mcp_money_requests")
    check("an error in the last migration: the new build gives up", not up)
    check("… and says why", release.said("already exists"), release.log)
    nothing_happened("error in 0050")

    waiting = f"""SELECT count(pg_terminate_backend(pid)) FROM pg_stat_activity
        WHERE datname = '{live}' AND wait_event_type = 'Lock'"""
    with server.transaction(live, reading):
        killer = asyncio.new_event_loop()
        started = killer.run_in_executor(None, recovery.start, server.url(live))
        killed, end = 0, time.time() + 60
        while not killed and time.time() < end:
            time.sleep(0.2)
            killed = server.one(live, waiting)
        up = killer.run_until_complete(started)
        killer.close()
    check(
        "the connection dies half-way: the new build gives up", killed == 1 and not up
    )
    nothing_happened("connection lost")

    lost = changed_tables(server, restored, live, folder)
    check(
        "after three failures no row is missing and the five expenses since are there",
        not sum(kinds["-"] for kinds in lost.values())
        and lost["public.transactions"]["+"] == 5,
        lost,
    )
    old.stop()


def schema_first(server, live, old, recovery, tokens, folder) -> None:
    part("Step 1 of the release: the new schema under the code that runs today")
    before = server.create("before", f"TEMPLATE {live}")
    started = time.time()
    up = recovery.start(server.url(live))
    seconds = time.time() - started
    check("RECOVERY migrates 0036 to 0050 and is healthy", up, recovery.log)
    check(
        "… at 0050", server.one(live, "SELECT version_num FROM alembic_version") == NEW
    )
    fact(f"start, migration and first healthy answer: {seconds:.1f} s")
    changed = changed_tables(server, before, live, folder)
    check(
        "the migration changed no row that was there",
        set(changed) == {"public.alembic_version", "analytics.segment_thresholds"},
        changed,
    )
    origins = server.sql(live, "SELECT DISTINCT origin FROM scheduled_expenses")
    check(
        "no saved payment is given an origin nobody knows",
        origins == [("unknown",)],
        origins,
    )
    for who, token in tokens.items():
        recovery.works_for(who, token)
    recovery.waitlist_works()
    recovery.stop()

    status, said = preflight(server, live)
    check("the check before the migration now says STOP", status == 3, said)
    check("LIVE cannot start on 0050", not old.start(server.url(live)))
    reason = "Can't locate revision identified by '0050'"
    check(f"… because: {reason}", old.said(reason), old.log)


def release_and_back(
    server, live, restored, recovery, release, chatgpt, tokens, folder
):
    part("Step 2: the release starts without migrating anything")
    revision = server.one(live, "SELECT xmin::text FROM alembic_version")
    check("RELEASE is healthy on 0050", release.start(server.url(live)), release.log)
    check(
        "… and did not migrate",
        server.one(live, "SELECT xmin::text FROM alembic_version") == revision,
    )
    for who, token in tokens.items():
        release.works_for(who, token)
    release.waitlist_works()
    tokens["Cleo"] = release.sign_up("Cleo")

    password = secrets.token_hex(24)
    server.sql(
        "postgres",
        "DROP ROLE IF EXISTS mita_rehearsal_mcp",
        f"CREATE ROLE mita_rehearsal_mcp LOGIN PASSWORD '{password}'",
    )
    grants = (ROOT / "scripts/mcp/mcp_service_role.sql").read_text()
    grants = grants.replace("mita_mcp", "mita_rehearsal_mcp")
    with tempfile.TemporaryFile() as script:
        script.write(grants.encode())
        script.seek(0)
        done = server.tool(
            "psql", "-d", live, "-v", f"mcp_password={password}", stdin=script
        )
    check(
        "the ChatGPT role gets exactly its grants",
        done.returncode == 0,
        done.stderr[-300:],
    )
    role = server.url(live, "mita_rehearsal_mcp", password)
    check("the ChatGPT service is ready as that role", chatgpt.start(role), chatgpt.log)
    eve = chatgpt.sign_up("Eve")
    zone = {"timezone": "UTC", "currency": "USD", "monthly_net_income": "5200.00"}
    _, _, _, draft = chatgpt.tools(
        eve,
        ("update_financial_profile", {**zone, "country": "US", "us_state": "US-CA", "household_size": 1, "monthly_savings_target": "500.00"}),
        ("add_recurring_expense", {"name": "Rent", "amount": "1400.00", "category": "rent", "recurrence": "monthly", "day_of_month": TODAY.day, **once()}),
        ("save_spending_patterns", {"patterns": [{"line": "groceries", "kind": "planned", "frequency": "weekly", "weekdays": ["saturday"]}]}),
        ("preview_monthly_budget", {"budget_lines": [{"label": "Fuel", "amount": "200.00", "replaces": ["transport gas"]}]}),
    )  # fmt: skip
    check("ChatGPT previews a budget", draft, chatgpt.errors)
    *_, plan = chatgpt.tools(
        eve,
        ("save_monthly_budget", {"draft_token": draft["draft_token"], "preliminary_confirmed": True}),
        ("add_transaction", {"amount": "42.00", "budget_line": "Fuel", **once()}),
        ("submit_feedback", {"type": "praise", "feature_area": "budget", "message": "A fictional note", **once()}),
        ("get_budget_status", {}),
    )  # fmt: skip
    check(
        "a budget is saved and used in ChatGPT",
        plan and plan["total_spent"] == "42.00",
        chatgpt.errors,
    )
    # Exercise the original rollback-loss scenario on a copy from before
    # any pilot records. With pilot data present downgrade must fail closed.
    release.stop()
    chatgpt.stop()
    baseline = server.create("without_pilot", f"TEMPLATE {live}")
    copy = server.create("downgraded", f"TEMPLATE {baseline}")
    server.sql(
        live,
        """INSERT INTO mcp_balance_checkpoints
        (id,user_id,amount,currency,zone,checked_at,day,complete,included_savings)
        SELECT gen_random_uuid(),id,80,'USD','UTC',now(),CURRENT_DATE,true,5 FROM users LIMIT 1""",
        """INSERT INTO mcp_income_receipts(id,user_id,amount,currency,day,kind)
        SELECT gen_random_uuid(),user_id,20,'USD',CURRENT_DATE,'pay' FROM mcp_balance_checkpoints LIMIT 1""",
        """INSERT INTO mcp_month_rules(user_id,month,line_key,replaces,counts)
        SELECT user_id,date_trunc('month', CURRENT_DATE)::date,'my:Tickets','[]','[]'
        FROM mcp_balance_checkpoints LIMIT 1""",
    )
    left = fill_empty_tables(server, live)
    fact(
        f"tables of 0050 without a row: {len(left)}"
        + (f" ({', '.join(left)})" if left else "")
    )

    part("What restoring the backup over the live database would cost")
    status, said = compare(server, restored, live)
    lost = changed_tables(server, restored, live, folder)
    newer = sum(kinds["+"] + kinds["~"] for kinds in lost.values())
    check(
        "the tool says the live database is not the backup", status == 1 and newer > 0
    )
    fact(f"{newer} rows in {len(lost)} tables would be lost or set back: STOP")
    protected = server.create("protected", f"TEMPLATE {live}")
    refusal = subprocess.run(
        ["python", "-m", "alembic", "downgrade", "0049"],
        cwd=ROOT,
        env={**release.environment, "DATABASE_URL": server.url(protected)},
        capture_output=True,
        text=True,
    )
    check(
        "0050 refuses to erase recorded money",
        refusal.returncode != 0
        and "Keep real-money data" in refusal.stderr + refusal.stdout
        and not changed_tables(server, live, protected, folder),
        refusal.stderr[-300:],
    )
    env = {**release.environment, "DATABASE_URL": server.url(copy)}
    done = subprocess.run(["python", "-m", "alembic", "downgrade", OLD], cwd=ROOT, env=env, capture_output=True, text=True)  # fmt: skip
    gone = changed_tables(server, baseline, copy, folder)
    rows = sum(kinds["-"] for kinds in gone.values())
    check(
        "`alembic downgrade` deletes what people did since",
        done.returncode == 0 and rows > 0,
        done.stderr[-300:],
    )
    tables = sum(1 for kinds in gone.values() if kinds["-"])
    fact(f"it deleted {rows} rows in {tables} tables: never a way back")

    part("The release fails after the migration: back to RECOVERY in one step")
    base = f"""SELECT coalesce(sum(planned_amount), 0) FROM daily_plan
        WHERE user_id = (SELECT id FROM users WHERE email = '{address('Eve')}')"""
    planned = server.one(live, base)
    before = server.create("before", f"TEMPLATE {live}")
    started = time.time()
    check(
        "RECOVERY is healthy on the release's data",
        recovery.start(server.url(live)),
        recovery.log,
    )
    fact(f"healthy after {time.time() - started:.1f} s, nothing to migrate")
    status, body = recovery.call(
        "POST", "/api/auth/login", {"email": address("Eve"), "password": PASSWORD}
    )
    check("the account made in ChatGPT can sign in", status == 200, status)
    tokens["Eve"] = body["data"]["access_token"]
    for who, token in tokens.items():
        recovery.works_for(who, token)
    recovery.waitlist_works()
    recovery.stop()
    kept = changed_tables(server, before, live, folder)
    check(
        "no row of the release is lost under RECOVERY",
        not sum(k["-"] for k in kept.values()),
        kept,
    )
    check(
        "Eve's plan holds the same money to the cent", server.one(live, base) == planned
    )
    fact(
        "rows that changed meanwhile: "
        + ", ".join(f"{t.split('.')[1]} +{k['+']} ~{k['~']}" for t, k in kept.items())
    )

    part("Forward again")
    check("RELEASE is healthy again", release.start(server.url(live)), release.log)
    check("the ChatGPT service is ready again", chatgpt.start(role), chatgpt.log)
    (now,) = chatgpt.tools(eve, ("get_budget_status", {}))
    check(
        "ChatGPT stays connected and counts what the app recorded",
        now["total_spent"] == "54.34",
        now["total_spent"],
    )
    figures = {
        k: Decimal(now[k]) for k in ("total_planned", "total_spent", "total_remaining")
    }
    check(
        "planned − spent = left, to the cent",
        figures["total_planned"] - figures["total_spent"] == figures["total_remaining"],
        figures,
    )
    for who, token in tokens.items():
        release.works_for(who, token)
    return eve


def pause_writing(server: Server, name: str, on: bool) -> None:
    if on:
        change = f"ALTER DATABASE {name} SET default_transaction_read_only = on"
    else:
        # Without READ WRITE a pause cannot be ended: this session is paused too
        change = f"""BEGIN READ WRITE;
            ALTER DATABASE {name} RESET default_transaction_read_only; COMMIT"""
    others = f"""SELECT count(pg_terminate_backend(pid)) FROM pg_stat_activity
        WHERE datname = '{name}' AND pid <> pg_backend_pid()"""
    server.sql(name, change, others)
    time.sleep(1)


def writes_are_paused(server, live, release, chatgpt, tokens, eve, folder) -> str:
    part("Writes are paused while a problem is looked at")
    count = "SELECT count(*) FROM transactions"
    pause_writing(server, live, True)
    before = server.one(live, count)
    token = tokens["Ann"]
    reads = [
        release.call("GET", p, token=token)[0]
        for p in ("/api/transactions/", "/api/goals/")
        for _ in (1, 2)
    ]
    check(
        "people can still read in the app", reads[-1] == 200 and 200 in reads[:2], reads
    )
    status = release.spend(token, "9.99")
    check("an expense is refused, not swallowed", status >= 400 or status == 0, status)
    seen, written = chatgpt.tools(
        eve,
        ("get_budget_status", {}),
        ("add_transaction", {"amount": "9.99", "category": "groceries", **once()}),
    )
    check("ChatGPT can still read", seen, chatgpt.errors)
    check("ChatGPT is told that nothing was recorded", not written, written)
    fact(f"ChatGPT hears: {chatgpt.errors[-1] if chatgpt.errors else 'no error'}")
    check("nothing was written", server.one(live, count) == before)
    second = folder / "second.dump"
    server.dump(live, second)
    aside = server.create("second")
    check(
        "a second backup is taken during the pause", server.restore(second, aside) == 0
    )
    status, said = compare(server, live, aside)
    check("… and is identical", status == 0, said[-300:])
    pause_writing(server, live, False)
    ok = [release.spend(token, "1.00") for _ in (1, 2)]
    check("writes go on after the pause", ok[-1] == 201, ok)
    return aside


def damage_is_repaired(server, live, good, release, tokens, folder) -> None:
    part("Rows are damaged: only they are brought back")
    some = """(SELECT id FROM transactions WHERE user_id IN
        (SELECT id FROM users WHERE email LIKE '{}') ORDER BY id LIMIT {})"""
    damaged, lost = some.format("fictional1_@%", 40), some.format("fictional2_@%", 7)
    server.sql(
        live,
        f"UPDATE transactions SET amount = amount * 100 WHERE id IN {damaged}",
        f"DELETE FROM transactions WHERE id IN {lost}",
    )
    # Meanwhile a person changes an older expense and records a new one
    token = tokens["Ben"]
    mine = release.expenses(token)[-1]["id"]
    status = release.call(
        "PUT", f"/api/transactions/{mine}", {"amount": "77.77"}, token
    )[0]
    check(
        "meanwhile Ben corrects an expense and records another",
        status == 200 and release.spend(token, "8.88") == 201,
        status,
    )
    pause_writing(server, live, True)
    rows, chosen, script = (
        folder / n for n in ("rows.txt", "chosen.txt", "repair.sql")
    )
    compare(server, good, live, "--rows", str(rows))
    listed = [line.split("\t") for line in rows.read_text().splitlines()]
    expenses = [row for row in listed if row[0] == "public.transactions"]
    check("the tool lists the 40 changed, the 7 deleted and Ben's own", (
        sum(r[1] == "~" for r in expenses), sum(r[1] == "-" for r in expenses)) == (41, 7), len(expenses))  # fmt: skip
    wanted = [r for r in expenses if r[1] in "-~" and mine not in r[2]]
    chosen.write_text("".join("\t".join(r) + "\n" for r in wanted))
    compare(server, good, live, "--take", str(chosen), "--sql", str(script))
    with script.open("rb") as statements:
        done = server.tool(
            "psql", "-v", "ON_ERROR_STOP=1", "-d", live, stdin=statements
        )
    check(
        "the statements run in one transaction, while everybody else is paused",
        done.returncode == 0 and release.spend(token, "9.99") >= 400,
        done.stderr[-300:],
    )
    pause_writing(server, live, False)
    after = changed_tables(server, good, live, folder)["public.transactions"]
    money = """SELECT count(*), sum(amount) FROM transactions
        WHERE user_id IN (SELECT id FROM users WHERE password_hash = 'x')"""
    check(
        "the 47 rows are back, to the cent",
        server.sql(live, money) == server.sql(good, money),
    )
    check(
        "everything newer than the backup stays",
        after["-"] == 0 and after["+"] == 3,
        after,
    )
    amount = server.one(live, f"SELECT amount FROM transactions WHERE id = '{mine}'")
    check("Ben's correction still says 77.77", amount == Decimal("77.77"), amount)
    spent = [release.spend(token, "1.00") for _ in (1, 2)]
    check("and expenses are recorded again", spent[-1] == 201, spent)
    release.stop()


def recovery_candidate(source: Path, folder: Path) -> Path:
    """Rehearse the old application with just the three additive revisions."""
    target = folder / "recovery-0050"
    target.mkdir()
    subprocess.run(
        ["git", "checkout-index", "--all", "--prefix=" + str(target) + os.sep],
        cwd=source,
        check=True,
    )
    for revision in ("0048", "0049", "0050"):
        (migration,) = (ROOT / "alembic/versions").glob(revision + "_*.py")
        shutil.copyfile(migration, target / "alembic/versions" / migration.name)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for name in ("live", "recovery", "live-bin", "recovery-bin", "release-bin"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--pg", default="", help="what to put before pg_dump and psql")
    parser.add_argument("--report", type=Path)
    options = parser.parse_args()
    server = Server(options.pg)
    folder = Path(tempfile.mkdtemp(prefix="mita-rehearsal-"))
    old = Build("LIVE", options.live, options.live_bin, 8801, folder)
    recovery = Build(
        "RECOVERY",
        recovery_candidate(options.recovery, folder),
        options.recovery_bin,
        8802,
        folder,
    )
    release = Build("RELEASE", ROOT, options.release_bin, 8803, folder)
    chatgpt = ChatGPT("CHATGPT", ROOT, options.release_bin, 8804, folder)
    version = server.one("postgres", "SHOW server_version")
    started = time.time()
    try:
        server.drop_all()
        part(f"Fictional people on LIVE (PostgreSQL {version})")
        live = server.create("live")
        check(
            "LIVE builds its schema and is healthy",
            old.start(server.url(live)),
            old.log,
        )
        check(
            "… at 0036",
            server.one(live, "SELECT version_num FROM alembic_version") == OLD,
        )
        tokens = {who: old.sign_up(who) for who in ("Ann", "Ben")}
        for who, token in tokens.items():
            old.works_for(who, token)
        old.waitlist_works()
        old.stop()
        server.sql(live, BULK)
        left = fill_empty_tables(server, live)
        check("every table has a row", not left, left)
        restored = backup_is_checked(server, live, old, tokens["Ann"], folder)
        migration_fails(
            server, live, restored, old, recovery, release, tokens["Ann"], folder
        )
        schema_first(server, live, old, recovery, tokens, folder)
        eve = release_and_back(
            server, live, restored, recovery, release, chatgpt, tokens, folder
        )
        good = writes_are_paused(server, live, release, chatgpt, tokens, eve, folder)
        damage_is_repaired(server, live, good, release, tokens, folder)
    finally:
        for build in (old, recovery, release, chatgpt):
            build.stop()
        server.drop_all()
        server.sql("postgres", "DROP ROLE IF EXISTS mita_rehearsal_mcp")
    failed = [name for name, ok in RESULTS if ok is False]
    passed = sum(1 for _, ok in RESULTS if ok)
    summary = (
        f"{passed} passed, {len(failed)} failed, {time.time() - started:.0f} s,"
        f" PostgreSQL {version}"
    )
    print(f"\n{summary}\nlogs: {folder}")
    if options.report:
        lines = [f"# Production rehearsal: {summary}", ""]
        for name, ok in RESULTS:
            lines.append(
                f"\n## {name}\n"
                if ok is None
                else f"- {'pass' if ok else '**FAIL**'}: {name}"
            )
        lines += ["", "## Measured", "", *(f"- {f}" for f in FACTS), ""]
        options.report.write_text("\n".join(lines))
    return 1 if failed else 0


def new_keys() -> dict:
    from app.mcp.auth.keys import generate_private_key_pem

    names = ("SECRET_KEY", "JWT_SECRET", "MCP_LOGIN_CSRF_SECRET", "MCP_DATA_SECRET",
             "MCP_GRANT_FINGERPRINT_SECRET", "MCP_ANALYTICS_SECRET")  # fmt: skip
    keys = {name: secrets.token_hex(32) for name in names}
    return {**keys, "MCP_OAUTH_PRIVATE_KEY": generate_private_key_pem(2048)}


if __name__ == "__main__":
    KEYS = new_keys()
    sys.exit(main())

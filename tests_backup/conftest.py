"""The daily backup job against real things: a PostgreSQL with MITA's own schema
and made-up people, a store that speaks S3, a monitor that listens. Everything
runs on this computer, on addresses of its own, and is gone afterwards.

    PATH="$(pg_config --bindir):$PATH" MITA_PYTHON=.venv-mcp/bin/python \\
        python -m pytest -c tests_backup/pytest.ini tests_backup

The programs of PostgreSQL come from PATH. MITA_PYTHON is a Python that can run
the migrations: one with alembic and the packages of requirements.txt.
"""

from __future__ import annotations

import http.server
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

import boto3
import psycopg2
import pytest
from moto.server import ThreadedMotoServer
from pyrage import x25519

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts" / part) for part in ("backup", "release")]

import copies  # noqa: E402
import run_backup  # noqa: E402

PASSWORD = "made-up-password-of-the-backup-user"
NOW = datetime(2027, 3, 1, 7, 10, tzinfo=timezone.utc)

# Values that a copy could spoil, and that no log may show
PEOPLE = """
INSERT INTO users (id, email, password_hash, country, created_at, currency,
    monthly_income, timezone, savings_goal, budget_method, notifications_enabled,
    dark_mode_enabled, has_onboarded, failed_login_attempts, updated_at,
    token_version, password_reset_attempts, email_verified, name)
  SELECT gen_random_uuid(), 'made-up-' || g || '@example.test', 'secret-hash-' || g,
    'US', now(), 'USD', 2000 + g, 'America/New_York', 100, '50/30/20 Rule', true,
    false, true, 0, now(), 0, 0, false,
    (ARRAY['Zoë', 'Михаил', '李雷', E'O''Brien\\t"x"', '🙂', ''])[1 + g % 6]
    FROM generate_series(1, 120) g;
INSERT INTO transactions (id, user_id, category, amount, currency, merchant,
    spent_at, created_at, is_recurring, updated_at)
  SELECT gen_random_uuid(), u.id, 'groceries', round((g * 7.77)::numeric, 2), 'USD',
    (ARRAY['Secret Café №1', E'two\\nlines', NULL, 'back\\slash', '50% off'])[1 + g % 5],
    now() - g * interval '7 hours', now(), false, now()
    FROM users u, generate_series(1, 40) g;
INSERT INTO daily_plan (user_id, date, category, planned_amount, spent_amount, status)
  SELECT u.id, date_trunc('month', now()) + d * interval '1 day', 'dining', 12.34,
    CASE d WHEN 0 THEN (SELECT sum(amount) FROM transactions WHERE user_id = u.id)
    ELSE 0 END, 'green' FROM users u, generate_series(0, 27) d;
INSERT INTO goals (id, user_id, title, target_amount, saved_amount, status, progress,
    created_at, last_updated, priority)
  SELECT gen_random_uuid(), id, 'Secret holiday', 1000, 0.01, 'active', 10, now(),
    now(), 'medium' FROM users;
"""
PRIVATE = ("example.test", "secret-hash", "Secret", "Михаил", "Zoë", PASSWORD)


class Live:
    """The database as production has it: the job comes over the network, with a
    password, and may only read."""

    def __init__(self, server: str):
        self.owner = server.replace("/postgres?", "/mita?")
        port = re.search(r":(\d+)/", server)[1]
        self.reader = f"postgresql://mita_backup:{PASSWORD}@127.0.0.1:{port}/mita"

    def sql(self, query: str, url: str = ""):
        conn = psycopg2.connect(url or self.owner)
        conn.autocommit = True
        try:
            with conn.cursor() as cur:
                cur.execute(query)
                return cur.fetchall() if cur.description else None
        finally:
            conn.close()


def a_free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def server():
    with copies.empty_server() as url:
        folder, port = Path(re.search("host=(.*)", url)[1]), a_free_port()
        with (folder / "data" / "postgresql.conf").open("a") as settings:
            settings.write(f"listen_addresses = '127.0.0.1'\nport = {port}\n")
            settings.write("max_connections = 30\n")
        (folder / "data" / "pg_hba.conf").write_text(
            "local all all trust\nhost mita mita_backup 127.0.0.1/32 scram-sha-256\n"
        )
        command = ["pg_ctl", "-D", folder / "data", "-l", folder / "log", "-w"]
        command, env = [*command, "restart"], os.environ | copies.ENGLISH
        subprocess.run(command, env=env, check=True, capture_output=True)
        yield url.replace(":5432/", f":{port}/")


@pytest.fixture(scope="session")
def filled(server):
    """MITA's tables from its migrations, with people in them."""
    live = Live(server)
    # Another order of words than in the server that tests the copies, and the one
    # extension that Railway offers with a click
    live.sql("CREATE DATABASE mita TEMPLATE template0 LOCALE 'en_US.UTF-8'", server)
    live.sql("CREATE EXTENSION pg_stat_statements")
    python = os.environ.get("MITA_PYTHON", str(ROOT / ".venv-mcp" / "bin" / "python"))
    subprocess.run(
        [python, "-m", "alembic", "upgrade", "head"],
        cwd=ROOT,
        env=os.environ | {"DATABASE_URL": live.owner, "PYTHONPATH": str(ROOT)},
        check=True,
        capture_output=True,
    )
    live.sql(PEOPLE)
    role = ROOT / "scripts" / "backup" / "backup_role.sql"
    command = ["psql", live.owner, "-q", "-v", f"backup_password={PASSWORD}"]
    subprocess.run([*command, "-f", str(role)], check=True, capture_output=True)
    return live


@pytest.fixture
def live(filled):
    """The same people for every test."""
    conn = psycopg2.connect(filled.owner.replace("/mita?", "/postgres?"))
    conn.autocommit = True
    conn.cursor().execute("CREATE DATABASE spare TEMPLATE mita")
    yield filled
    drop = "DROP DATABASE {} WITH (FORCE)"
    conn.cursor().execute(drop.format("mita"))
    conn.cursor().execute("ALTER DATABASE spare RENAME TO mita")
    conn.cursor().execute("GRANT CONNECT ON DATABASE mita TO mita_backup")
    conn.close()


@pytest.fixture
def empty(live):
    """An empty database next to the live one, as after "New service"."""
    live.sql("CREATE DATABASE target")
    yield live.owner.replace("/mita?", "/target?")
    live.sql("DROP DATABASE target WITH (FORCE)")


@pytest.fixture(scope="session")
def s3():
    server = ThreadedMotoServer(ip_address="127.0.0.1", port=0, verbose=False)
    server.start()
    yield "http://%s:%s" % server.get_host_and_port()
    server.stop()


class Monitor:
    """Keeps what it is told, and answers like healthchecks.io."""

    def __init__(self):
        self.heard, self.answer = [], (200, b"OK")
        monitor = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                text = self.rfile.read(int(self.headers["Content-Length"]))
                monitor.heard.append((self.path, text.decode()))
                self.send_response(monitor.answer[0])
                self.end_headers()
                self.wfile.write(monitor.answer[1])

            def log_message(self, *_):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/the-secret-address"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def last(self) -> tuple:
        """(good, bad or start; the sentence)"""
        path, text = self.heard[-1]
        kind = path.removeprefix("/the-secret-address")
        return {"": "good", "/fail": "bad", "/start": "start"}[kind], text


@pytest.fixture
def monitor():
    it = Monitor()
    yield it
    it.server.shutdown()
    it.server.server_close()


@pytest.fixture(scope="session")
def owner():
    """The owner's key pair. The job never sees the private half."""
    return x25519.Identity.generate()


class Job:
    def __init__(self, live, s3, monitor, owner, capsys):
        self.capsys, self.monitor, self.waits = capsys, monitor, []
        self.env = {
            "DATABASE_URL": live.reader,
            "BACKUP_PUBLIC_KEYS": str(owner.to_public()),
            "BACKUP_MONITOR_URL": monitor.url,
            "AWS_ENDPOINT_URL": s3,
            "AWS_S3_BUCKET_NAME": "made-up-" + uuid.uuid4().hex[:12],
            "AWS_ACCESS_KEY_ID": "made-up-id",
            "AWS_SECRET_ACCESS_KEY": "made-up-store-secret",
            "AWS_DEFAULT_REGION": "us-east-1",
        }
        self.bucket.create_bucket(Bucket=self.env["AWS_S3_BUCKET_NAME"])

    @property
    def bucket(self):
        names = {
            "AWS_ENDPOINT_URL": "endpoint_url",
            "AWS_DEFAULT_REGION": "region_name",
        }
        names |= {"AWS_ACCESS_KEY_ID": "aws_access_key_id"}
        names |= {"AWS_SECRET_ACCESS_KEY": "aws_secret_access_key"}
        return boto3.client("s3", **{names[k]: self.env[k] for k in names})

    @property
    def store(self) -> copies.Store:
        return copies.Store(self.env)

    def run(self, now=NOW, **more) -> int:
        status = run_backup.main(self.env | more, now)
        self.log = self.capsys.readouterr().out
        return status

    def nothing_private(self, *more: str) -> None:
        """Neither the log nor the monitor may hold a value, an address, a key."""
        told = self.log + str(self.monitor.heard)
        secrets = [self.env[k] for k in self.env if k not in ("AWS_DEFAULT_REGION",)]
        for text in (*PRIVATE, *secrets, *more, "AGE-SECRET"):
            assert text not in told.replace("/the-secret-address", ""), text


@pytest.fixture
def job(live, s3, monitor, owner, capsys, monkeypatch, tmp_path):
    # What the job leaves behind would be found here. A socket's path is short.
    short = Path("/tmp") / f"mt{uuid.uuid4().hex[:6]}"
    short.mkdir()
    monkeypatch.setattr("tempfile.tempdir", str(short))
    # Waiting is tested by what it was asked to wait, not by waiting
    job = Job(live, s3, monitor, owner, capsys)
    monkeypatch.setattr("run_backup.time.sleep", job.waits.append)
    yield job
    left = list(short.iterdir())
    subprocess.run(["rm", "-rf", str(short)], check=True)
    assert not left, "the job left files behind"


@pytest.fixture
def programs(monkeypatch, tmp_path):
    """Puts a script in front of one of PostgreSQL's programs, from then on."""

    def replace(name: str, script: str) -> None:
        real = shutil.which(name)
        (tmp_path / name).write_text(f'#!/bin/bash\nreal="{real}"\n{script}\n')
        (tmp_path / name).chmod(0o755)
        monkeypatch.setenv("PATH", f"{tmp_path}:{Path(real).parent}:/usr/bin:/bin")

    return replace


@pytest.fixture
def closed_port():
    return a_free_port()

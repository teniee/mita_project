"""What the daily backup job and the restore tool share (docs/release/backups.md):
the store, the encryption, and a PostgreSQL that lives as long as one check."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import boto3
import pyrage
from botocore.config import Config
from botocore.exceptions import ClientError
from psycopg2.extensions import parse_dsn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release"))
from compare_databases import Database, named, sql  # noqa: E402

# The privacy policy says: gone from the backups after 30 days at most. The
# store's own rule deletes after 29 days too, for the day this job does not run.
KEEP_DAYS = 29
NAME = "%Y-%m-%dT%H-%M-%SZ"
COPY, TESTED = ".dump.age", ".ok"

# The parts of another program's error that may be repeated. The rest of it can
# quote an address or a person's row, and neither a log nor a mail may do that.
KNOWN = (
    "Connection refused",
    "could not translate host name",
    "timeout expired",
    "server closed the connection",
    "password authentication failed",
    "too many connections",
    "too many clients",
    "remaining connection slots are reserved",
    "permission denied",
    "lock timeout",
    "No space left on device",
    "File too large",
    "unsupported version",
)


# Every program speaks English to us, or the list above recognises nothing: on a
# Russian Mac pg_restore answers in Russian. And on a Mac PostgreSQL does not
# start at all without a language.
ENGLISH = {"LC_ALL": "C"}


class Refused(Exception):
    """A reason in our own words, fit for the log and for the monitor."""


def reason(error: BaseException) -> str:
    if isinstance(error, Refused):
        return str(error)
    said = [type(error).__name__]
    if isinstance(error, ClientError):
        said.append(error.response["Error"]["Code"])
    return ", ".join([*said, *known(str(error))])


def known(text: str) -> list:
    return [words for words in KNOWN if words in text]


def setting(env, name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise Refused(f"{name} is not set")
    return value


# --- the store ----------------------------------------------------------------


@dataclass(frozen=True)
class Copy:
    name: str
    size: int
    tested: bool

    @property
    def made(self) -> datetime:
        return datetime.strptime(self.name, NAME).replace(tzinfo=timezone.utc)

    @property
    def last_day(self) -> str:
        """The day on which the job deletes it."""
        return (self.made + timedelta(days=KEEP_DAYS)).date().isoformat()

    def age(self, now: datetime) -> int:
        """In days of the calendar, UTC."""
        return (now.date() - self.made.date()).days


class Store:
    """A private bucket: Railway's, or any other that speaks S3."""

    def __init__(self, env):
        self.bucket = setting(env, "AWS_S3_BUCKET_NAME")
        self.folder = "mita/"
        self.client = boto3.client(
            "s3",
            endpoint_url=setting(env, "AWS_ENDPOINT_URL"),
            aws_access_key_id=setting(env, "AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=setting(env, "AWS_SECRET_ACCESS_KEY"),
            region_name=env.get("AWS_DEFAULT_REGION") or "auto",
            config=Config(
                connect_timeout=10,
                read_timeout=60,
                retries={"mode": "standard", "total_max_attempts": 5},
                # https://<bucket>.<store>/…: the only form Railway's buckets take
                s3={"addressing_style": "virtual"},
                # Not every store knows Amazon's newer checksums. The job fetches
                # back what it stored and compares that instead.
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

    def files(self) -> dict:
        """{name: size} of everything in the folder"""
        pages = self.client.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=self.folder
        )
        return {
            file["Key"].removeprefix(self.folder): file["Size"]
            for page in pages
            for file in page.get("Contents", ())
        }

    def copies(self) -> list:
        """The oldest first. What this job did not name is none of its business."""
        files, found = self.files(), []
        for file, size in sorted(files.items()):
            name = file.removesuffix(COPY)
            try:
                datetime.strptime(name, NAME)
            except ValueError:
                continue
            if name != file:
                found.append(Copy(name, size, name + TESTED in files))
        return found

    def put(self, name: str, path: Path) -> None:
        with path.open("rb") as body:
            self.client.put_object(
                Bucket=self.bucket, Key=self.folder + name + COPY, Body=body
            )

    def get(self, name: str, path: Path) -> None:
        self.client.download_file(self.bucket, self.folder + name + COPY, str(path))

    def mark(self, name: str, facts: dict) -> None:
        """For a copy that was restored and compared, and for no other."""
        self.client.put_object(
            Bucket=self.bucket,
            Key=self.folder + name + TESTED,
            Body=json.dumps(facts, indent=1).encode(),
        )

    def facts(self, name: str) -> dict:
        answer = self.client.get_object(
            Bucket=self.bucket, Key=self.folder + name + TESTED
        )
        return json.loads(answer["Body"].read())

    def delete(self, name: str) -> None:
        # In this order: interrupted, it leaves a copy that the next run deletes
        for kind in (TESTED, COPY):
            self.client.delete_object(Bucket=self.bucket, Key=self.folder + name + kind)

    def own_rule(self) -> str:
        """After how many days the store deletes by itself, as far as it tells."""
        try:
            answer = self.client.get_bucket_lifecycle_configuration(Bucket=self.bucket)
        except ClientError as error:
            code = error.response["Error"]["Code"]
            return "never" if code == "NoSuchLifecycleConfiguration" else code
        days = [
            rule.get("Expiration", {}).get("Days")
            for rule in answer["Rules"]
            if rule["Status"] == "Enabled"
        ]
        return f"after {min(filter(None, days))} days" if any(days) else "never"


# --- the encryption -------------------------------------------------------------
# The age format, https://age-encryption.org. Its own program opens a copy without
# any of this: age -d -i key.txt copy.dump.age > copy.dump


def sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


LIBPQ = {
    "host": "PGHOST",
    "port": "PGPORT",
    "user": "PGUSER",
    "password": "PGPASSWORD",
    "dbname": "PGDATABASE",
    "sslmode": "PGSSLMODE",
}


def to(url: str) -> dict:
    """The environment for a program that talks to this database. No command line
    shows the password."""
    parts = {LIBPQ[k]: v for k, v in parse_dsn(url).items() if k in LIBPQ}
    return os.environ | ENGLISH | parts


def dump(url: str, moment: str, lock_wait: str, path: Path, keys: list) -> None:
    """pg_dump straight into the encryption: the readable copy is never a file."""
    command = ["pg_dump", "--format=custom", "--no-password"]
    command += [f"--snapshot={moment}", f"--lock-wait-timeout={lock_wait}"]
    with tempfile.TemporaryFile() as said, subprocess.Popen(
        command, env=to(url), stdout=subprocess.PIPE, stderr=said
    ) as tool:
        try:
            with path.open("wb") as out:
                pyrage.encrypt_io(tool.stdout, out, keys)
        except BaseException:
            tool.kill()
            raise
        # It may have stopped half-way, and what it gave us looks complete
        ended(tool, said)


DAMAGED = "the copy is damaged or cut short"


def restore(path: Path, key, url: str) -> None:
    """Decrypted straight into pg_restore, for the same reason."""
    command = ["pg_restore", "--exit-on-error", "--no-owner", "--no-acl"]
    command += ["--no-password", "-d", parse_dsn(url)["dbname"]]
    with tempfile.TemporaryFile() as said, subprocess.Popen(
        command, env=to(url), stdin=subprocess.PIPE, stderr=said
    ) as tool:
        wrong = ""
        try:
            with path.open("rb") as copy:
                pyrage.decrypt_io(copy, tool.stdin, [key])
        except BrokenPipeError:
            pass  # pg_restore hung up, and says why below
        except pyrage.DecryptError as error:
            other_key = "No matching keys" in str(error)
            wrong = "this key does not open the copy" if other_key else DAMAGED
        except OSError:
            wrong = DAMAGED
        # What is still on its way may meet a closed door again
        with suppress(BrokenPipeError):
            tool.stdin.close()
        if wrong:
            raise Refused(wrong)
        ended(tool, said)


def ended(tool, said) -> None:
    if tool.wait():
        said.seek(0)
        why = known(said.read().decode(errors="replace"))
        what = f"{tool.args[0]} ended with status {tool.returncode}"
        raise Refused(", ".join([what, *why]))


# --- a PostgreSQL for one check -------------------------------------------------

ROOMS = []


@contextmanager
def room():
    """A folder that only this user can open, deleted afterwards."""
    folder = Path(tempfile.mkdtemp(prefix="mita-"))
    ROOMS.append(folder)
    try:
        yield folder
    finally:
        clear(folder)


def clear(folder: Path) -> None:
    """What was in it is everybody's data. So the server that runs there goes first,
    and once is not enough: a program that was just stopped may still be writing."""
    stop = ["pg_ctl", "-D", folder / "data", "-m", "immediate", "-w", "stop"]
    for wait in (0.1, 0.3, 1, 3, 0):
        if (folder / "data").exists():
            subprocess.run(stop, env=os.environ | ENGLISH, capture_output=True)
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            ROOMS.remove(folder)
            return
        time.sleep(wait)
    raise Refused(f"could not delete {folder}, and it may hold people's data")


THROWAWAY = """
listen_addresses = ''
port = 5432
unix_socket_directories = '{folder}'
max_connections = 10
shared_buffers = 64MB
maintenance_work_mem = 128MB
wal_level = minimal
max_wal_senders = 0
dynamic_shared_memory_type = mmap
fsync = off
full_page_writes = off
autovacuum = off
"""


# What a closed window, Ctrl-C and a polite request to end send
ENDINGS = (signal.SIGHUP, signal.SIGINT, signal.SIGTERM)


@contextmanager
def undisturbed():
    """They wait until this is over, for the programs started here as well."""
    before = signal.pthread_sigmask(signal.SIG_BLOCK, ENDINGS)
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, before)


@contextmanager
def empty_server():
    """No network address, and gone afterwards with everything in it. It takes a second
    to start, and nothing cuts that short: a PostgreSQL that is killed while it begins
    keeps its place in the shared memory, and a Mac has 32 of them. When they are used
    up no PostgreSQL starts there any more, the owner's neither."""

    def run(*command) -> None:
        env = os.environ | ENGLISH
        done = subprocess.run(command, env=env, capture_output=True, text=True)
        if done.returncode:
            what = f"{command[0]} ended with status {done.returncode}"
            raise Refused(", ".join([what, *known(done.stdout + done.stderr)]))

    with room() as folder:
        data = folder / "data"
        with undisturbed():
            run("initdb", "-D", data, "-U", "check", "-A", "trust", "-E", "UTF8",
                "--locale=C", "--no-sync")  # fmt: skip
            with (data / "postgresql.conf").open("a") as settings:
                settings.write(THROWAWAY.format(folder=folder))
            # Its log can quote rows: it stays in this folder and goes with it
            run("pg_ctl", "-D", data, "-l", folder / "log", "-w", "start")
        yield f"postgresql://check@:5432/postgres?host={folder}"


def major(program: str) -> int:
    """18 for "pg_dump (PostgreSQL) 18.7 (Debian 18.7-1.pgdg13+1)" """
    done = subprocess.run([program, "--version"], capture_output=True, text=True)
    return int(done.stdout.split(")")[1].split()[0].split(".")[0])


def contents(database: Database) -> dict:
    """What it holds, in numbers and without a single value."""

    def one(query):
        return database.rows(query)[0][0]

    if not {"public.users", "public.alembic_version"} <= set(database.columns):
        raise Refused("this is not MITA's database")
    count = sql.SQL("SELECT count(*) FROM {}")
    return {
        "server": one("SHOW server_version").split()[0],
        "schema": one("SELECT version_num FROM public.alembic_version"),
        "tables": len(database.columns),
        "rows": sum(one(count.format(named(table))) for table in database.columns),
        "accounts": one("SELECT count(*) FROM public.users"),
    }

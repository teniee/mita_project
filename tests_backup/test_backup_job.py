"""One day of the backup job, a good one and every bad one we could think of."""

import itertools
import json
import os
import re
import resource
import shutil
import subprocess
import sys
import threading
import time
import uuid
from collections import Counter
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

import copies
import psycopg2
import pyrage
import pytest
import run_backup
from compare_databases import Database, unequal
from conftest import NOW, PASSWORD, PRIVATE, ROOT
from pyrage import x25519

DAY = timedelta(days=1)


def bad_day(job, words: str, now=NOW + DAY, **settings) -> str:
    """Yesterday was good, today is not: the owner is told what, how old the last
    good copy is, and nothing private. Yesterday's copy is still there."""
    assert job.run(now - DAY) == 0, job.log
    good = job.store.copies()
    assert job.run(now, **settings) == 1, job.log
    kind, text = job.monitor.last
    assert kind == "bad" and words in text, text
    assert "FAILED    " + text in job.log
    job.nothing_private(*settings.values())
    if "AWS_ENDPOINT_URL" not in settings and "AWS_S3_BUCKET_NAME" not in settings:
        assert "The last good copy is 2027-03-01T07-10-00Z, 1 day old." in text
        assert "It is deleted on 2027-03-30." in text
    kept = [copy for copy in good if copy.age(now) < copies.KEEP_DAYS]
    assert [copy for copy in job.store.copies() if copy.tested] == kept
    return text


@pytest.fixture
def programs(monkeypatch, tmp_path):
    """Puts a script in front of one of PostgreSQL's programs, from then on."""

    def replace(name: str, script: str) -> None:
        real = shutil.which(name)
        (tmp_path / name).write_text(f'#!/bin/bash\nreal="{real}"\n{script}\n')
        (tmp_path / name).chmod(0o755)
        monkeypatch.setenv("PATH", f"{tmp_path}:{Path(real).parent}:/usr/bin:/bin")

    return replace


# --- a good day -----------------------------------------------------------------


def test_a_good_day(job):
    assert job.run() == 0, job.log
    (copy,) = job.store.copies()
    assert copy.tested and copy.name == "2027-03-01T07-10-00Z"
    assert [path[-6:] for path, _ in job.monitor.heard] == ["/start", "ddress"]
    kind, text = job.monitor.last
    assert kind == "good" and "tested" in text and str(copy.size) in text
    assert "IDENTICAL" in job.log
    assert f"keys that end in {job.env['BACKUP_PUBLIC_KEYS'][-6:]}\n" in job.log
    job.nothing_private()
    facts = job.store.facts(copy.name)
    assert (facts["schema"], facts["accounts"]) == ("0047", 120)
    assert facts["bytes"] == copy.size and facts["rows"] > 8000


def test_as_railway_starts_it(job):
    """A program of its own that gets nothing but its settings. In CI it is the
    image, with PostgreSQL 18."""
    settings = json.loads((ROOT / "deploy" / "backup" / "railway.json").read_text())
    command = settings["deploy"]["startCommand"].split()
    file = (ROOT / settings["build"]["dockerfilePath"]).read_text()
    assert f"CMD {json.dumps(command)}" in file
    image = os.environ.get("MITA_BACKUP_IMAGE")
    if image:
        names = [part for name in job.env for part in ("--env", name)]
        command = ["docker", "run", "--rm", "--network", "host", *names, image]
    else:
        command[0] = sys.executable
    more = {"PATH": os.environ["PATH"], "TMPDIR": copies.tempfile.gettempdir()}
    done = subprocess.run(
        command, cwd=ROOT, env=job.env | more, capture_output=True, text=True
    )
    job.log = done.stdout + done.stderr
    assert done.returncode == 0 and done.stderr == "", job.log
    assert "IDENTICAL" in job.log and job.store.copies()[0].tested
    assert job.monitor.last[0] == "good"
    job.nothing_private()


def test_what_is_stored_can_be_read_by_nobody_else(job, owner):
    assert job.run() == 0
    name, bucket = job.env["AWS_S3_BUCKET_NAME"], job.bucket
    key = "mita/2027-03-01T07-10-00Z.dump.age"
    stored = bucket.get_object(Bucket=name, Key=key)["Body"].read()
    assert stored.startswith(b"age-encryption.org/v1\n")
    for text in (*PRIVATE, "PGDMP", "transactions"):
        assert text.encode() not in stored
    with pytest.raises(pyrage.DecryptError):
        pyrage.decrypt(stored, [x25519.Identity.generate()])
    opened = pyrage.decrypt(stored, [owner])
    assert opened.startswith(b"PGDMP") and b"transactions" in opened


USERS = """country, created_at, currency, monthly_income, timezone, savings_goal,
    budget_method, notifications_enabled, dark_mode_enabled, has_onboarded,
    failed_login_attempts, updated_at, token_version, password_reset_attempts,
    email_verified, name, password_hash"""
SPENT = """UPDATE daily_plan SET spent_amount = (SELECT coalesce(sum(amount), 0)
    FROM transactions WHERE user_id = %(one)s) WHERE user_id = %(one)s
    AND date = (SELECT min(date) FROM daily_plan WHERE user_id = %(one)s)"""
# What people do to MITA, each a transaction of several statements as in the service:
# {what: (seconds between the statements, the statements)}
CHANGING = {
    "an expense": (0.005, ["""INSERT INTO transactions (id, user_id, category, amount,
        currency, spent_at, created_at, is_recurring, updated_at) VALUES (%(new)s,
        %(one)s, 'dining', 1.23, 'USD', now(), now(), false, now())""", SPENT]),
    "a correction": (0.005, ["""UPDATE transactions SET amount = amount + 0.5
        WHERE user_id = %(one)s""", SPENT]),
    "a deletion": (0.005, ["""DELETE FROM transactions WHERE id = (SELECT id FROM
        transactions WHERE user_id = %(one)s LIMIT 1)""", SPENT]),
    "a new account": (0.005, [f"""INSERT INTO users (id, email, {USERS})
        SELECT %(new)s, %(new)s, {USERS} FROM users WHERE id = %(one)s""",
        """INSERT INTO goals (id, user_id, title, target_amount, saved_amount, status,
        progress, created_at, last_updated, priority) SELECT %(new)s, %(new)s, title, 1,
        0, status, 0, now(), now(), priority FROM goals WHERE user_id = %(one)s"""]),
    "a deleted account": (0.04, [f"DELETE FROM {table} WHERE {column} = %(one)s"
        for table, column in (("goals", "user_id"), ("transactions", "user_id"),
                              ("daily_plan", "user_id"), ("users", "id"))]),
    # Open for so long that one of them always is, whatever the moment of the copy
    "a slow expense": (0.3, []),
}  # fmt: skip
CHANGING["a slow expense"][1].extend(CHANGING["an expense"][1])
# True of no moment of the database, only of a change that is there by half
BY_HALF = """SELECT count(*) FROM users u
    WHERE NOT EXISTS (SELECT 1 FROM goals WHERE user_id = u.id)
       OR (SELECT coalesce(sum(amount), 0) FROM transactions WHERE user_id = u.id)
       <> (SELECT coalesce(sum(spent_amount), 0) FROM daily_plan WHERE user_id = u.id)"""


@contextmanager
def people_writing(live):
    """All of it at the same time, over and over, each on twenty accounts of its own.
    Gives how often each was done."""
    accounts = [row[0] for row in live.sql("SELECT id FROM users ORDER BY email")]
    counter = live.sql("SELECT schemaname || '.' || sequencename FROM pg_sequences")[0]
    over, done, failed = threading.Event(), Counter(), []

    def write(what, mine):
        pause, statements = CHANGING[what]
        conn = psycopg2.connect(live.owner)
        try:
            for one in mine if what == "a deleted account" else itertools.cycle(mine):
                if over.is_set():
                    break
                values = {"one": one, "new": str(uuid.uuid4())}
                with conn, conn.cursor() as cur:
                    cur.execute("SELECT nextval(%s)", counter)
                    for statement in statements:
                        cur.execute(statement, values)
                        over.wait(pause)  # time.sleep only takes notes here
                done[what] += 1
        except psycopg2.Error as error:
            failed.append(error)
        conn.close()

    threads = [
        threading.Thread(target=write, args=(what, accounts[i * 20 : i * 20 + 20]))
        for i, what in enumerate(CHANGING)
    ]
    for thread in threads:
        thread.start()
    try:
        yield done
    finally:
        over.set()
        for thread in threads:
            thread.join()
    assert not failed, failed


def test_people_go_on_writing(job, live, owner, empty):
    """The copy is one moment of the database. The job finds it identical, although the
    database is another one by then, and nothing that people did is in it by half."""
    with people_writing(live) as done:
        threading.Event().wait(0.4)
        status = job.run()
    assert status == 0, job.log
    assert set(done) == set(CHANGING) and min(done.values()) >= 2, done
    name = job.store.copies()[0].name
    path = Path(copies.tempfile.gettempdir(), "copy")
    job.store.get(name, path)
    copies.restore(path, owner, empty)
    path.unlink()
    assert live.sql(BY_HALF, empty) == live.sql(BY_HALF) == [(0,)]
    first, second = (Database(url) for url in (live.owner, empty))
    changed = {line.split(":")[0] for line in unequal(first, second)}
    first.conn.close(), second.conn.close()
    assert changed == {
        f"public.{table}" for table in ("daily_plan", "goals", "transactions", "users")
    }


def test_a_change_by_half_would_be_noticed(live):
    """The question of the test above, asked in the middle of each change."""
    conn = psycopg2.connect(live.owner)
    one = live.sql("SELECT id FROM users LIMIT 1")[0][0]
    for _, statements in CHANGING.values():
        with conn.cursor() as cur:
            cur.execute(statements[0], {"one": one, "new": str(uuid.uuid4())})
            cur.execute(BY_HALF)
            assert cur.fetchone()[0] == 1, statements[0]
        conn.rollback()
    conn.close()


def test_one_cent_is_seen_while_people_write(job, live, programs):
    """And nothing else is called different, though people write to four tables."""
    psql, (statement, _) = shutil.which("psql"), CHANGES["one cent"]
    programs("pg_restore", f'"$real" "$@" && "{psql}" -q -c "{statement}"')
    with people_writing(live):
        assert job.run() == 1
    (found,) = re.findall(r"with the database: DIFFERENT, (.*)\. There is", job.log)
    same_number = r"public\.transactions: \d+ rows in both, but not the same"
    assert re.fullmatch(same_number, found), found


def test_a_copy_of_another_moment_is_refused(job, live, programs):
    """So "identical" does mean the same moment: a third of a second is enough."""
    others = 'for a; do shift; [[ $a = --snapshot=* ]] || set -- "$@" "$a"; done'
    programs("pg_dump", f'[ "$1" = --version ] || sleep 0.3; {others}; "$real" "$@"')
    with people_writing(live):
        assert job.run() == 1
    assert "DIFFERENT, public.daily_plan" in job.log


def test_nothing_is_sorted_on_the_live_database(job, live):
    """The sort of a large table takes room on its server's disk: 190 MB for a table
    of two million rows. The live database may have none to spare."""

    def files() -> int:
        # They are counted when a connection ends
        while live.sql("SELECT 1 FROM pg_stat_activity WHERE usename = 'mita_backup'"):
            threading.Event().wait(0.02)
        counted = "SELECT temp_files FROM pg_stat_database WHERE datname = 'mita'"
        return live.sql(counted)[0][0]

    live.sql(
        """INSERT INTO transactions (id, user_id, category, amount, currency,
        spent_at, created_at, is_recurring, updated_at) SELECT gen_random_uuid(), id,
        'dining', 1, 'USD', now(), now(), false, now()
        FROM users, generate_series(1, 200)"""
    )
    live.sql("ALTER ROLE mita_backup SET work_mem = '1MB'")
    try:
        before = files()
        assert job.run() == 0, job.log
        assert files() == before
        # A sort of that table would have been counted
        reader = Database(live.reader)
        next(reader.digests("public.transactions", ["id"], ["id"]))
        reader.conn.close()
        assert files() > before
    finally:
        live.sql("ALTER ROLE mita_backup RESET work_mem")


def test_the_jobs_user_reads_everything_and_changes_nothing(live):
    live.sql("CREATE TABLE of_a_later_release (id int); ")
    assert live.sql("SELECT count(*) FROM of_a_later_release", live.reader)[0][0] == 0
    for statement in (
        "INSERT INTO of_a_later_release VALUES (1)",
        "UPDATE users SET name = 'x'",
        "DELETE FROM goals",
        "TRUNCATE transactions",
        "CREATE TABLE mine (id int)",
        "DROP TABLE goals",
        "GRANT mita_backup TO pg_monitor",
    ):
        # Read only by default, and without the right when somebody asks to write
        for first, code in ("", "25006"), ("BEGIN READ WRITE; ", "42501"):
            with pytest.raises(psycopg2.Error) as caught:
                live.sql(first + statement, live.reader)
            assert caught.value.pgcode in (code, "42501"), statement


def test_the_script_for_the_user_can_run_twice(live):
    script = ROOT / "scripts" / "backup" / "backup_role.sql"
    command = ["psql", live.owner, "-q", "-v", "backup_password=another", "-f", script]
    assert subprocess.run(command, capture_output=True).returncode == 0
    assert live.sql("SELECT 1", live.reader) == [(1,)]


# --- how long copies live ---------------------------------------------------------


def test_sixty_days(job):
    """Every day one, each gone after 29 days, whatever else lies in the folder."""
    name = job.env["AWS_S3_BUCKET_NAME"]
    for key in ("mita/notes.txt", "mita/2020-01-01.dump.age", "else/2020.dump.age"):
        job.bucket.put_object(Bucket=name, Key=key, Body=b"not ours")
    empty = Path(__file__).with_name("pytest.ini")
    for day in range(60):
        now = NOW + day * DAY + timedelta(seconds=day * 37 % 50)
        run = run_backup.Run(job.env, now)
        job.store.put(run.name, empty)
        job.store.mark(run.name, {})
        run.clean(job.store)
        there = job.store.copies()
        assert len(there) == min(day + 1, 29)
        assert there[-1].name == run.name
        assert max(copy.age(now) for copy in there) == min(day, 28)
    left = job.bucket.list_objects_v2(Bucket=name)["Contents"]
    assert len(left) == 29 * 2 + 3
    assert not run_backup.Run(job.env, now + 100 * DAY).clean(job.store)
    assert job.store.copies() == []
    assert len(job.bucket.list_objects_v2(Bucket=name)["Contents"]) == 3


def test_old_copies_go_on_a_bad_day_too(job):
    old, young = NOW - 28 * DAY, NOW - 27 * DAY
    for then in (old, young):
        job.store.put(then.strftime(copies.NAME), Path(__file__))
        job.store.mark(then.strftime(copies.NAME), {"accounts": 1})
    text = bad_day(job, "PUBLIC_KEYS", BACKUP_PUBLIC_KEYS="age1nonsense")
    names = [copy.name for copy in job.store.copies()]
    assert names == [young.strftime(copies.NAME), NOW.strftime(copies.NAME)], text


def test_the_last_day_is_the_day_it_is_deleted(job):
    job.store.put(NOW.strftime(copies.NAME), Path(__file__))
    (copy,) = job.store.copies()
    for days, left in ((28, 1), (29, 0)):
        now = NOW + days * DAY
        run_backup.Run(job.env, now).clean(job.store)
        assert len(job.store.copies()) == left
    assert copy.last_day == now.date().isoformat() == "2027-03-30"


# --- bad days: the database -------------------------------------------------------


def test_the_database_is_away(job, closed_port):
    url = f"postgresql://mita_backup:{PASSWORD}@127.0.0.1:{closed_port}/mita"
    bad_day(job, "Could not read the database: OperationalError, Connection refused.",
            DATABASE_URL=url)  # fmt: skip
    # It restarts for an update now and then: asked three times, 25 s apart in all
    assert [wait for wait in job.waits if wait in (5, 20)] == [5, 20]


def test_a_wrong_password(job, live):
    url = live.reader.replace(PASSWORD, "wrong-password")
    text = bad_day(job, "password authentication failed", DATABASE_URL=url)
    assert "wrong-password" not in text


def test_no_place_left_for_another_connection(job, live):
    """MITA and its people take them all."""
    taken = []
    try:
        with pytest.raises(psycopg2.OperationalError):
            while True:
                taken.append(psycopg2.connect(live.owner))
        assert job.run() == 1
    finally:
        for conn in taken:
            conn.close()
    assert "Could not read the database: OperationalError, " in job.log
    assert "too many clients" in job.log or "connection slots are" in job.log


def test_a_user_who_may_not_read_everything(job, live):
    live.sql("DROP ROLE IF EXISTS half; CREATE ROLE half LOGIN; "
             "GRANT SELECT ON users, alembic_version, goals TO half")  # fmt: skip
    url = live.owner.replace("//check@", "//half@")
    bad_day(job, "Could not make the copy: pg_dump ended with status 1, permission"
            " denied.", DATABASE_URL=url)  # fmt: skip


def test_another_database(job, live):
    bad_day(job, "this is not MITA's database",
            DATABASE_URL=live.owner.replace("/mita?", "/postgres?"))  # fmt: skip


def test_a_migration_holds_a_table(job, live, monkeypatch):
    monkeypatch.setattr(run_backup, "LOCK_WAIT", "300ms")
    assert job.run(NOW) == 0
    conn = psycopg2.connect(live.owner)
    conn.cursor().execute("LOCK TABLE goals IN ACCESS EXCLUSIVE MODE")
    started = time.monotonic()
    assert job.run(NOW + DAY) == 1
    assert time.monotonic() - started < 10
    conn.close()
    assert "Could not read the database: LockNotAvailable, lock timeout" in job.log


def test_most_accounts_are_gone(job, live):
    """The copy is faithful, but of a database that somebody emptied."""
    assert job.run(NOW) == 0
    live.sql("DELETE FROM users WHERE email NOT LIKE '%1%'")
    assert job.run(NOW + DAY) == 1
    kind, text = job.monitor.last
    assert kind == "bad" and text.startswith(
        "More than half of the accounts are missing"
    )
    assert (
        "since the copy 2027-03-01T07-10-00Z. That one is deleted on 2027-03-30."
        in text
    )
    job.nothing_private()
    assert [copy.tested for copy in job.store.copies()] == [True, True]
    # Once is enough: a warning that comes every day is not read any more
    assert job.run(NOW + 2 * DAY) == 0, job.log


# --- bad days: the copy -------------------------------------------------------------


def test_the_dump_stops_half_way(job, programs):
    assert job.run(NOW) == 0
    programs("pg_dump", '"$real" "$@" | head -c 100000; [ "$1" = --version ] || exit 1')
    assert job.run(NOW + DAY) == 1
    assert "Could not make the copy: pg_dump ended with status 1." in job.log
    assert len(job.store.copies()) == 1, "half a copy was stored"


def test_the_dump_stops_half_way_and_does_not_say_so(job, programs):
    assert job.run(NOW) == 0
    programs("pg_dump", '"$real" "$@" | head -c 100000')
    assert job.run(NOW + DAY) == 1
    assert "Could not restore the copy: pg_restore ended with status 1." in job.log
    assert [copy.tested for copy in job.store.copies()] == [True, False]
    job.nothing_private()


@pytest.mark.parametrize("program", ["pg_dump", "pg_restore"])
def test_an_error_that_quotes_a_row(job, programs, program):
    """PostgreSQL writes the value next to what is wrong with it."""
    quote = "Key (email)=(made-up-7@example.test) already exists. permission denied"
    # Asleep first: by then we are in the middle of writing to it
    said = f'echo "{quote}" >&2; exit 3'
    programs(program, f'[ "$1" = --version ] && exec "$real" "$@"; sleep 0.3; {said}')
    assert job.run() == 1
    assert f"{program} ended with status 3, permission denied." in job.log
    job.nothing_private("made-up-7", "already exists")


@pytest.mark.parametrize("what, left", [("table-data", "0."), ("table", "no; ")])
def test_the_dump_leaves_out_a_table(job, programs, what, left):
    programs("pg_dump", f'exec "$real" "$@" --exclude-{what}=daily_plan')
    assert job.run() == 1
    assert f"DIFFERENT, public.daily_plan: 3360 rows and {left}" in job.log
    assert "There is NO good copy." in job.monitor.last[1]
    job.nothing_private()


CHANGES = {
    "one cent": ("UPDATE transactions SET amount = amount + 0.01 WHERE ctid = '(0,1)'",
                 "public.transactions: 4800 rows in both, but not the same"),
    "one row": ("DELETE FROM goals WHERE ctid = '(0,1)'", "public.goals: 120 rows and 119"),
    "one letter": ("UPDATE users SET name = name || ' ' WHERE ctid = '(0,1)'",
                   "public.users: 120 rows in both, but not the same"),
    "an index": ("DROP INDEX ix_transactions_user_id", "indexes: 1 only in FIRST"),
    "a rule": ("ALTER TABLE users ALTER email DROP NOT NULL",
               "columns: 1 only in FIRST"),
}  # fmt: skip


@pytest.mark.parametrize("what", CHANGES)
def test_a_small_difference_is_seen(job, programs, what):
    statement, words = CHANGES[what]
    psql = shutil.which("psql")
    script = f'"$real" "$@" && "{psql}" -q -v ON_ERROR_STOP=1 -c "{statement}"'
    programs("pg_restore", script)
    assert job.run() == 1
    assert "Could not compare the copy with the database: DIFFERENT" in job.log
    assert words in job.log
    job.nothing_private()


def test_an_older_pg_dump_than_the_server(job, programs):
    programs("pg_dump", 'echo "pg_dump (PostgreSQL) 14.9 (Debian 14.9-1)"')
    assert job.run() == 1
    assert "and this image is older: 14" in job.log
    assert job.store.copies() == []


@pytest.mark.parametrize(
    "limit, words",
    [
        (100_000, "Could not make the copy: EncryptError, File too large."),
        (2_000_000, "Could not restore the copy: initdb ended with status 1"),
    ],
)
def test_no_room_on_the_disk(job, limit, words):
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    assert job.run(NOW) == 0
    resource.setrlimit(resource.RLIMIT_FSIZE, (limit, hard))
    try:
        assert job.run(NOW + DAY) == 1
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, (soft, hard))
    assert words in job.log
    assert [c.tested for c in job.store.copies()][0]


# --- bad days: the store --------------------------------------------------------------


def test_the_store_is_away(job, closed_port):
    text = bad_day(job, "Could not store the copy: EndpointConnectionError",
                   AWS_ENDPOINT_URL=f"http://127.0.0.1:{closed_port}")  # fmt: skip
    assert "The store does not answer, so nobody knows the last good copy." in text


def test_the_bucket_is_gone(job):
    bad_day(job, "Could not store the copy: NoSuchBucket, NoSuchBucket",
            AWS_S3_BUCKET_NAME="somebody-elses-name")  # fmt: skip


@pytest.mark.parametrize("damage", ["cut", "changed", "yesterday's"])
def test_the_store_keeps_something_else(job, monkeypatch, damage):
    put = copies.Store.put

    def damaged(self, name, path):
        put(self, name, path)
        data = path.read_bytes()
        data = {
            "cut": data[:-1],
            "changed": data[:5000] + bytes([data[5000] ^ 1]) + data[5001:],
            "yesterday's": pyrage.encrypt(b"another", [x25519.Identity.generate().to_public()]),
        }[damage]  # fmt: skip
        key = self.folder + name + copies.COPY
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data)

    monkeypatch.setattr(copies.Store, "put", damaged)
    assert job.run() == 1
    assert "the store gave back something else than it was given" in job.log
    assert not job.store.copies()[0].tested


def test_how_a_real_store_is_addressed(job):
    """Railway's buckets know only https://<bucket>.<store>/. The one in these tests
    has no name, only a number, so it would not notice another form."""
    env = job.env | {"AWS_ENDPOINT_URL": "https://t3.storageapi.dev"}
    asked = []

    class Stop(Exception):
        pass

    def look(request, **_):
        asked.append(request.url)
        raise Stop

    store = copies.Store(env | {"AWS_S3_BUCKET_NAME": "mita-abc"})
    store.client.meta.events.register("before-send.s3", look)
    for action in (
        store.copies,
        lambda: store.put("x", Path(__file__)),
        lambda: store.get("x", Path("never")),
        lambda: store.delete("x"),
    ):
        with pytest.raises(Stop):
            action()
    assert len(asked) == 4
    for url in asked:
        assert url.startswith("https://mita-abc.t3.storageapi.dev/"), url


def test_an_interrupted_deletion_is_finished_the_next_time(job):
    old = (NOW - 40 * DAY).strftime(copies.NAME)
    job.store.put(old, Path(__file__))
    job.store.mark(old, {})
    store, asked = job.store, []
    real = store.client.delete_object

    def once(**more):
        asked.append(more["Key"])
        if len(asked) == 2:
            raise ConnectionError("cut")
        return real(**more)

    store.client.delete_object = once
    with pytest.raises(ConnectionError):
        run_backup.Run(job.env, NOW).clean(store)
    assert len(job.store.files()) == 1
    run_backup.Run(job.env, NOW).clean(job.store)
    assert job.store.files() == {}


# --- bad days: the monitor, the settings, the clock --------------------------------------


@pytest.mark.parametrize("answer", [(200, b"OK (not found)"), (500, b""), None])
def test_the_monitor_does_not_take_it(job, answer, closed_port):
    """The copy is good, but nobody would hear of a bad one."""
    more = {}
    if answer:
        job.monitor.answer = answer
    else:
        more["BACKUP_MONITOR_URL"] = f"http://127.0.0.1:{closed_port}/x"
    assert job.run(**more) == 1
    assert "The monitor could not be told." in job.log
    assert job.store.copies()[0].tested
    assert job.waits[-4:] == [0, 2, 10, 30]


@pytest.mark.parametrize(
    "name",
    ["DATABASE_URL", "BACKUP_PUBLIC_KEYS", "BACKUP_MONITOR_URL", "AWS_ENDPOINT_URL",
     "AWS_S3_BUCKET_NAME", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"],
)  # fmt: skip
def test_a_missing_setting(job, name):
    assert job.run(**{name: " "}) == 1
    assert f"Could not read the settings: {name} is not set." in job.log
    if name == "BACKUP_MONITOR_URL":
        assert job.store.copies()[0].tested, "the copy matters more"
    else:
        assert job.monitor.last[0] == "bad"
        assert job.store.copies() == []


def test_a_private_key_in_the_wrong_place(job, owner):
    assert job.run(BACKUP_PUBLIC_KEYS=str(owner)) == 1
    assert "holds a private key. It is no secret any more" in job.log
    assert str(owner) not in job.log + str(job.monitor.heard)


def test_never_over_a_public_address(job):
    assert job.run(DATABASE_URL="postgresql://mita_backup:pw@db.invalid:5432/mita") == 1
    assert "DATABASE_URL is not the private address" in job.log
    assert "db.invalid" not in job.log + str(job.monitor.heard)
    for host in (
        "roundhouse.proxy.rlwy.net",
        "railway.internal.example.com",
        "10.0.0.1",
    ):
        with pytest.raises(copies.Refused):
            run_backup.private_address(
                {"DATABASE_URL": f"postgresql://u:p@{host}/mita"}
            )


def test_the_private_address_is_taken():
    url = "postgresql://mita_backup:pw@postgres.railway.internal:5432/railway"
    assert run_backup.private_address({"DATABASE_URL": url}) == url


def test_it_gives_up_when_it_hangs(job, programs):
    """Railway starts no new run while the old one is still there."""
    programs("pg_dump", '[ "$1" = --version ] && exec "$real" "$@"; sleep 8')
    folder = copies.tempfile.gettempdir()
    more = {"PATH": os.environ["PATH"], "TMPDIR": folder}
    said = subprocess.run(
        [sys.executable, "-c", "import run_backup; run_backup.main(minutes=0.05)"],
        env=job.env | more | {"PYTHONPATH": str(ROOT / "scripts" / "backup")},
        capture_output=True,
        text=True,
        timeout=7,
    )
    assert said.returncode == 1, said
    assert "Gave up after 0.05 minutes. It was to make the copy." in said.stdout
    assert job.monitor.last[0] == "bad"
    # In a container everything ends with it. Here its folder is left
    for left in Path(folder).iterdir():
        shutil.rmtree(left)


def test_the_copies_are_made_for_another_key(job, owner):
    """The daily test would go well for ever: it opens them with a key of its own."""
    mine, other = (str(k.to_public()) for k in (owner, x25519.Identity.generate()))
    ends = ", ".join(sorted([mine[-6:], other[-6:]]))
    assert job.run(NOW) == 0, job.log
    assert job.run(NOW + DAY, BACKUP_PUBLIC_KEYS=f"{other}, {mine}") == 1
    kind, text = job.monitor.last
    assert kind == "bad" and f"end in {ends}, before it was {mine[-6:]}. " in text
    assert "restore_backup.py drill" in text and "a key of before" not in text
    job.nothing_private(other)
    # Once is enough, and the same two in another order are the same two
    assert job.run(NOW + 2 * DAY, BACKUP_PUBLIC_KEYS=f"{mine},{other}") == 0, job.log
    # From now on nobody who has only the first key can open a new copy
    assert job.run(NOW + 3 * DAY, BACKUP_PUBLIC_KEYS=other) == 1
    text = job.monitor.last[1]
    assert f"end in {other[-6:]}, before it was {ends}." in text
    assert [copy.tested for copy in job.store.copies()] == [True] * 4


def test_the_owners_key_is_replaced(job, owner):
    other = str(x25519.Identity.generate().to_public())
    assert job.run(NOW) == 0, job.log
    assert job.run(NOW + DAY, BACKUP_PUBLIC_KEYS=other) == 1
    last = "The last copy for a key of before is deleted on 2027-03-30. "
    assert last in job.monitor.last[1]


def test_two_keys(job, owner):
    """One in the password manager, one in a safe: either opens every copy."""
    spare = x25519.Identity.generate()
    both = f"{owner.to_public()}, {spare.to_public()}"
    assert job.run(BACKUP_PUBLIC_KEYS=both) == 0, job.log
    path = Path(copies.tempfile.gettempdir(), "copy")
    job.store.get(job.store.copies()[0].name, path)
    opened = {pyrage.decrypt(path.read_bytes(), [key])[:5] for key in (owner, spare)}
    path.unlink()
    assert opened == {b"PGDMP"}


def test_the_dumps_password_is_on_no_command_line(job, live, programs, tmp_path):
    seen = tmp_path / "seen"
    programs("pg_dump", f'echo "$0 $@" >> "{seen}"; exec "$real" "$@"')
    assert job.run() == 0
    assert "--snapshot=" in seen.read_text() and PASSWORD not in seen.read_text()

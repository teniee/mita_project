"""The owner's side: what is there, does my key open it, bring one back."""

import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from contextlib import suppress
from pathlib import Path

import compare_databases
import copies
import pytest
import restore_backup
from conftest import NOW, ROOT
from pyrage import x25519
from test_backup_job import DAY


@pytest.fixture
def keyfile(owner, tmp_path):
    """As age-keygen writes it."""
    path = tmp_path / "key.txt"
    path.write_text(
        f"# created: 2026-12-24T17:00:00+02:00\n# public key: {owner.to_public()}\n"
        f"{owner}\n"
    )
    return str(path)


@pytest.fixture
def tool(job, monkeypatch, capsys):
    """(exit status, what it said) of the command as the owner types it"""

    def run(*arguments, **settings):
        for name, value in (job.env | settings).items():
            monkeypatch.setenv(name, value)
        # It needs the store and the key, never the live database
        monkeypatch.delenv("DATABASE_URL")
        monkeypatch.setattr(sys, "argv", ["restore_backup.py", *arguments])
        status = restore_backup.main()
        said = capsys.readouterr()
        return status, said.out + said.err

    return run


def test_a_drill(job, tool, keyfile):
    assert job.run() == 0
    status, said = tool("drill", "--key", keyfile)
    assert status == 0, said
    assert "schema 0047, 51 tables" in said and "120 accounts" in said
    assert "The same numbers as on the day it was made and tested." in said


def test_back_into_an_empty_database(job, tool, keyfile, live, empty):
    assert job.run() == 0
    status, said = tool("restore", "--key", keyfile, TARGET_URL=empty)
    assert status == 0, said
    assert "mcp_service_role.sql" in said and "backup_role.sql" in said
    first, second = (compare_databases.Database(url) for url in (live.owner, empty))
    assert compare_databases.compare(first, second)[1] == []
    assert compare_databases.structure(first, second) == []
    first.conn.close(), second.conn.close()


def test_never_over_anything(job, tool, keyfile, live):
    assert job.run() == 0
    live.sql("DELETE FROM goals")
    status, said = tool("restore", "--key", keyfile, TARGET_URL=live.owner)
    assert status == 1 and "TARGET_URL is not empty" in said
    assert live.sql("SELECT count(*) FROM goals") == [(0,)]


def test_without_our_own_programs(job, live, empty, keyfile, tmp_path):
    """The two commands of the document, if nothing of this repository is left."""
    assert job.run() == 0
    file, dump = tmp_path / "copy.dump.age", tmp_path / "copy.dump"
    job.store.get(job.store.copies()[0].name, file)
    age = shutil.which("age")
    assert age or not os.environ.get("CI"), "CI has to try the program itself"
    if age:
        command = [age, "-d", "-i", keyfile, "-o", dump, file]
        assert subprocess.run(command).returncode == 0
    else:
        key = restore_backup.owners_key(keyfile)
        dump.write_bytes(copies.pyrage.decrypt(file.read_bytes(), [key]))
    command = ["pg_restore", "--exit-on-error", "--no-owner", "--no-acl", "-d", empty]
    assert subprocess.run([*command, dump]).returncode == 0
    assert live.sql("SELECT count(*) FROM users", empty) == [(120,)]


def test_a_strangers_key(job, tool, keyfile, tmp_path):
    assert job.run() == 0
    other = tmp_path / "other.txt"
    other.write_text(str(x25519.Identity.generate()))
    status, said = tool("drill", "--key", str(other))
    assert status == 1 and "this key does not open the copy" in said
    for content in ("", "age1public", "AGE-SECRET-KEY-1WRONG", f"{owner_twice()}"):
        other.write_text(content)
        status, said = tool("drill", "--key", str(other))
        assert status == 1 and "holds no private key, or more than one" in said
        assert "AGE-SECRET" not in said


def owner_twice() -> str:
    return "\n".join(str(x25519.Identity.generate()) for _ in range(2))


def test_the_newest_tested_one_is_taken(job, tool, keyfile, live):
    assert job.run(NOW) == 0
    live.sql("DELETE FROM goals")
    assert job.run(NOW + DAY) == 0
    # A day on which the copy was stored, but not tested to the end
    third = (NOW + 2 * DAY).strftime(copies.NAME)
    key = restore_backup.owners_key(keyfile).to_public()
    file = copies.Path(copies.tempfile.gettempdir(), "x")
    file.write_bytes(copies.pyrage.encrypt(b"not a dump", [key]))
    job.store.put(third, file)
    file.unlink()
    status, said = tool("drill", "--key", keyfile)
    assert status == 0 and f"the last is {third}" in said, said
    assert "Restored 2027-03-02T07-10-00Z" in said
    rows = int(re.search(r"(\d+) rows", said)[1])
    status, said = tool("drill", "--key", keyfile, "--copy", "2027-03-01T07-10-00Z")
    assert status == 0 and f"{rows + 120} rows" in said
    status, said = tool("drill", "--key", keyfile, "--copy", third)
    assert status == 1 and "pg_restore ended with status 1" in said
    status, said = tool("drill", "--key", keyfile, "--copy", "2027-03-09T07-10-00Z")
    assert status == 1 and "there is no such copy" in said


def test_a_copy_that_changed_after_its_test(job, tool, keyfile):
    assert job.run() == 0
    name = job.store.copies()[0].name
    file = copies.Path(copies.tempfile.gettempdir(), "x")
    file.write_bytes(b"something else")
    job.store.put(name, file)
    file.unlink()
    status, said = tool("drill", "--key", keyfile)
    assert status == 1 and "this is not the file that was tested" in said


def test_the_numbers_have_to_be_the_same(job, tool, keyfile):
    assert job.run() == 0
    name = job.store.copies()[0].name
    job.store.mark(name, job.store.facts(name) | {"accounts": 121})
    status, said = tool("drill", "--key", keyfile)
    assert status == 1 and "not those of the day it was tested" in said


def test_a_damaged_file_is_never_taken(owner, server, tmp_path):
    """Cut or changed by one bit: at the start, inside, at the end."""
    good, bad = tmp_path / "good", tmp_path / "bad"
    with compare_databases.Database(server).conn as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT pg_export_snapshot()")
        copies.dump(server, cursor.fetchone()[0], "60s", good, [owner.to_public()])
    conn.close()
    data = good.read_bytes()
    text = data.index(b"\n---") + 1  # the head's last line; 16 bytes later the data
    body = data.index(b"\n", text) + 17
    for at in (0, 30, text + 5, body - 1, body, body + 70, len(data) - 1):
        bit = data[:at] + bytes([data[at] ^ 1]) + data[at + 1 :]
        for damaged in (data[:at], bit):
            # At 30 begins the name of the one key it was made for
            why = "does not open" if (at, damaged) == (30, bit) else "is damaged"
            bad.write_bytes(damaged)
            with pytest.raises(copies.Refused, match=why):
                copies.restore(bad, owner, server)
    copies.restore(good, owner, server)


def test_a_computer_that_speaks_another_language(owner, server, tmp_path, monkeypatch):
    """The owner's Mac is set to Russian, and a reason is known by English words."""
    monkeypatch.setenv("LC_ALL", "ru_RU.UTF-8")
    file, from_the_future = tmp_path / "copy", b"PGDMP\x01\x63\x00\x04\x08\x01"
    file.write_bytes(copies.pyrage.encrypt(from_the_future, [owner.to_public()]))
    with pytest.raises(copies.Refused, match="unsupported version"):
        copies.restore(file, owner, server)


def test_older_programs_than_the_database(job, tool, keyfile):
    assert job.run() == 0
    name = job.store.copies()[0].name
    job.store.mark(name, job.store.facts(name) | {"server": "99.1"})
    status, said = tool("drill", "--key", keyfile)
    assert status == 1 and "the copy is of PostgreSQL 99.1" in said


class InTerminal:
    """The command as a program of its own. ``stop`` tells it and everything it has
    started, as a closed window and Ctrl-C do."""

    def __init__(self, job, *arguments, **settings):
        self.folder = Path(copies.tempfile.gettempdir())
        more = {"PATH": os.environ["PATH"], "TMPDIR": str(self.folder)}
        self.program = subprocess.Popen(
            [sys.executable, restore_backup.__file__, *arguments],
            env=job.env | more | settings,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        )

    def wait(self, moment) -> None:
        """So many seconds, or until this is true. `job` has switched time.sleep off."""
        limit = time.monotonic() + (8 if callable(moment) else moment)
        while self.program.poll() is None and time.monotonic() < limit:
            if callable(moment) and moment():
                break
            threading.Event().wait(0.01)

    def at_work(self) -> bool:
        return any(self.folder.iterdir())

    def stop(self, ends) -> None:
        # A Mac refuses when the program has just ended
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(self.program.pid, ends)

    def left(self) -> tuple:
        """(exit status, its files, its programs), what it said"""
        said = self.program.communicate(timeout=20)[0]
        files = [path.name for path in self.folder.iterdir()]
        ask = ["pgrep", "-f", self.folder]
        running = subprocess.run(ask, capture_output=True, text=True).stdout.split()
        return (self.program.returncode, files, running), said


@pytest.fixture
def slow(job, programs, tmp_path):
    """There is a copy. Two short moments of what comes next take longer from now on:
    everything is restored, and it clears up."""
    assert job.run() == 0
    restored, clearing = tmp_path / "restored", tmp_path / "clearing"
    ask = '[ "$1" = --version ] && exec "$real" "$@"; '
    programs("pg_restore", f'{ask}"$real" "$@"; touch "{restored}"; sleep 1')
    stop = f'[[ "$*" == *stop* ]] && touch "{clearing}" && sleep 0.5; '
    programs("pg_ctl", f'{stop}exec "$real" "$@"')
    return {"restored": restored.exists, "clearing": clearing.exists}


@pytest.mark.parametrize("ends", (signal.SIGHUP, signal.SIGINT, signal.SIGTERM))
@pytest.mark.parametrize("moments", (("restored", "clearing", 0.2), ("clearing", 0.2)))
def test_a_drill_that_is_interrupted(job, slow, keyfile, ends, moments):
    """The window is closed, or Ctrl-C, pressed again and again. By then the drill has
    restored everybody's data: neither that nor its server may stay on the Mac."""
    drill = InTerminal(job, "drill", "--key", keyfile)
    for moment in moments:
        drill.wait(slow.get(moment, moment))
        drill.stop(ends)
    left, said = drill.left()
    assert left == (1, [], []), said
    assert "Stopped. Everything it restored is deleted again.\n" in said


def test_a_drill_that_is_interrupted_at_any_moment(job, keyfile):
    def begun():
        drill = InTerminal(job, "drill", "--key", keyfile)
        drill.wait(drill.at_work)
        return time.monotonic(), drill

    assert job.run() == 0
    began, drill = begun()
    left, said = drill.left()
    assert left == (0, [], []), said
    work, during = time.monotonic() - began, 0
    for i in range(12):
        _, drill = begun()
        drill.wait(work * i / 12)
        drill.stop((signal.SIGHUP, signal.SIGINT)[i % 2])
        (_, *left), said = drill.left()
        assert left == [[], []], (i, said)
        during += "Stopped. Everything it restored is deleted again." in said
    # On a busy computer a late one may find it done, and that proves nothing
    assert during >= 4


def test_the_start_of_its_server_is_not_cut_short(job, programs, tmp_path, keyfile):
    """Killed while it begins, it would keep one of the 32 places a Mac has."""
    assert job.run() == 0
    begins, done = tmp_path / "begins", tmp_path / "done"
    programs("initdb", f'touch "{begins}"; sleep 0.5; "$real" "$@" && touch "{done}"')
    drill = InTerminal(job, "drill", "--key", keyfile)
    drill.wait(begins.exists)
    drill.stop(signal.SIGINT)
    left, said = drill.left()
    assert (left, done.exists()) == ((1, [], []), True), said


def test_a_folder_that_does_not_go(monkeypatch):
    """A program that was just stopped may still be writing into it. So it is tried
    again, and what stays is said: it may hold everybody's data."""
    tries = []
    monkeypatch.setattr("copies.time.sleep", lambda _: None)
    monkeypatch.setattr("copies.shutil.rmtree", lambda *_, **__: tries.append(1))
    with pytest.raises(copies.Refused, match="could not delete /.*people's data"):
        with copies.room() as folder:
            (folder / "copy").write_text("made up")
    assert folder.exists() and len(tries) == 5
    monkeypatch.undo()
    copies.clear(folder)
    assert not folder.exists() and folder not in copies.ROOMS


def test_a_restore_that_is_interrupted(job, slow, keyfile, empty):
    tool = InTerminal(job, "restore", "--key", keyfile, TARGET_URL=empty)
    tool.wait(slow["restored"])
    tool.stop(signal.SIGINT)
    left, said = tool.left()
    assert left == (1, [], []), said
    assert "TARGET_URL may hold a part of the copy. Next time an empty one.\n" in said


def test_the_list(job, tool, monkeypatch):
    status, said = tool("list")
    assert status == 1 and "0 copies" in said and "NO good copy" in said
    assert "The store itself deletes: never." in said
    assert job.run(NOW) == 0

    class Clock(copies.datetime):
        today = NOW

        @classmethod
        def now(cls, _):
            return cls.today

    monkeypatch.setattr(restore_backup, "datetime", Clock)
    name = job.env["AWS_S3_BUCKET_NAME"]
    job.bucket.put_object(Bucket=name, Key="mita/other.txt", Body=b"x")
    rule = {"ID": "old", "Status": "Enabled", "Filter": {"Prefix": "mita/"}}
    job.bucket.put_bucket_lifecycle_configuration(
        Bucket=name,
        LifecycleConfiguration={"Rules": [rule | {"Expiration": {"Days": 29}}]},
    )
    for days, expected in ((0, 0), (1, 0), (2, 1)):
        Clock.today = NOW + days * DAY
        status, said = tool("list")
        assert status == expected, said
        assert f"{days} days old  tested, deleted on 2027-03-30" in said
        assert "1 copies, 1 of them tested, 1 other files." in said
        assert "The store itself deletes: after 29 days." in said


def test_what_the_commands_say_of_themselves():
    """The names in the document and in the help are the ones that work."""
    tool = ROOT / "scripts" / "backup" / "restore_backup.py"
    done = subprocess.run(
        [sys.executable, tool, "drill"], capture_output=True, text=True, env={}
    )
    assert done.returncode == 2 and "--key is needed" in done.stderr
    done = subprocess.run(
        [sys.executable, tool, "list"], capture_output=True, text=True, env={}
    )
    assert done.returncode == 1
    assert done.stderr == "Stopped: AWS_S3_BUCKET_NAME is not set.\n"

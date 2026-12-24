#!/usr/bin/env python3
"""The daily backup of MITA's database, for a plan that has none of its own.

One run (docs/release/backups.md):

1. reads the database as it is at one moment, as a user who may only read;
2. encrypts the copy for the owner's public key while it is being made;
3. puts it into the store and fetches it back;
4. decrypts what came back, restores it into an empty PostgreSQL of its own and
   compares every row with the moment of step 1. Only then it counts as a copy;
5. deletes the copies that are 29 days old, whether today's worked or not;
6. tells the monitor. After a bad word, or none at all, the monitor writes to
   the owner.

    python scripts/backup/run_backup.py

Settings: DATABASE_URL, BACKUP_PUBLIC_KEYS, BACKUP_MONITOR_URL and the five of
the bucket. Exit status: 0 only if all of it worked. The log and the monitor
get sentences of our own and numbers, never an address, a key or a value.
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
import urllib.request
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

import psycopg2
from psycopg2.extensions import make_dsn, parse_dsn
from pyrage import RecipientError, x25519

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copies import (  # noqa: E402
    KEEP_DAYS,
    NAME,
    Refused,
    Store,
    contents,
    dump,
    empty_server,
    major,
    reason,
    restore,
    setting,
    sha256,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release"))
from compare_databases import Database, structure, unequal  # noqa: E402

# Railway skips tomorrow's run while today's is still going
MINUTES = 45
# A migration that holds a table shall not keep us, nor we those behind us
LOCK_WAIT = "60s"
LOCAL = ("localhost", "127.0.0.1", "::1")


class Notice(Refused):
    """The copy is good, and still the owner has to know something."""


def say(text: str) -> None:
    print(text, flush=True)


class Monitor:
    """Somebody outside who notices silence. By HTTPS, because Railway lets no
    mail out on Hobby. Made for healthchecks.io: /start, /fail, or neither."""

    def __init__(self, url: str):
        if not url.startswith(("https://", "http://127.0.0.1:")):
            raise Refused("BACKUP_MONITOR_URL has to begin with https://")
        self.url = url.rstrip("/")

    def tell(self, text: str, what: str = "", waits=(0, 2, 10, 30)) -> bool:
        for wait in waits:
            time.sleep(wait)
            try:
                with urllib.request.urlopen(  # nosec B310: https, see above
                    self.url + what, text.encode(), timeout=10
                ) as answer:
                    # It answers 200 to a wrong address too, but not with "OK"
                    if answer.read(100).strip() == b"OK":
                        return True
            except Exception:  # whatever it was, nobody was told
                pass
        return False


def private_address(env) -> str:
    url = setting(env, "DATABASE_URL")
    host = parse_dsn(url).get("host", "")
    if host in LOCAL or host.startswith("/") or host.endswith(".railway.internal"):
        return url
    raise Refused("DATABASE_URL is not the private address, …railway.internal")


def public_keys(env) -> dict:
    """{the end of the key, to recognise it by: the key}"""
    keys = {}
    for text in setting(env, "BACKUP_PUBLIC_KEYS").split(","):
        if "AGE-SECRET" in text.upper():
            raise Refused(
                "BACKUP_PUBLIC_KEYS holds a private key. It is no secret any more:"
                " make a new pair"
            )
        try:
            keys[text.strip()[-6:]] = x25519.Recipient.from_str(text.strip())
        except RecipientError:
            raise Refused(
                "BACKUP_PUBLIC_KEYS holds something that is no public key, age1…"
            ) from None
    return keys


def connected(url: str, waits=(0, 5, 20)) -> Database:
    """The database restarts for a security update now and then."""
    for wait in waits:
        time.sleep(wait)
        try:
            return Database(make_dsn(url, options=f"-c lock_timeout={LOCK_WAIT}"))
        except psycopg2.OperationalError as error:
            last = error
    raise last


class Run:
    """One day. ``step`` is what it was doing when something went wrong."""

    def __init__(self, env, now: datetime):
        self.env, self.now, self.step = env, now, "read the settings"
        self.name = now.strftime(NAME)

    def make(self, store: Store) -> dict:
        url, keys = private_address(self.env), public_keys(self.env)
        # Opens today's copy only, is written nowhere, and is gone with this
        # process. So the test needs no key that could open the others.
        once = x25519.Identity.generate()
        with ExitStack() as held:
            folder = held.enter_context(tempfile.TemporaryDirectory(prefix="mita-"))
            made, back = Path(folder, "made"), Path(folder, "back")

            self.step = "read the database"
            live = connected(url)
            held.callback(live.conn.close)
            facts = contents(live)
            if major("pg_dump") < int(facts["server"].split(".")[0]):
                raise Refused(
                    f"the database is PostgreSQL {facts['server']} and this image is"
                    f" older: {major('pg_dump')}"
                )
            ((moment,),) = live.rows("SELECT pg_export_snapshot()")
            say(f"read      PostgreSQL {facts['server']}, schema {facts['schema']},"
                f" {facts['tables']} tables, {facts['rows']} rows")  # fmt: skip

            self.step = "make the copy"
            dump(url, moment, LOCK_WAIT, made, [*keys.values(), once.to_public()])
            facts |= {"bytes": made.stat().st_size, "sha256": sha256(made)}
            facts |= {"keys": sorted(keys)}
            say(f"made      {facts['bytes']} bytes, only for the keys that end in"
                f" {', '.join(keys)}")  # fmt: skip

            self.step = "store the copy"
            store.put(self.name, made)
            made.unlink()

            self.step = "fetch the copy back"
            store.get(self.name, back)
            if sha256(back) != facts["sha256"]:
                raise Refused("the store gave back something else than it was given")
            say(f"stored    {self.name}, and fetched back unchanged")

            self.step = "restore the copy"
            scratch = held.enter_context(empty_server())
            restore(back, once, scratch)
            self.step = "compare the copy with the database"
            second = Database(scratch)
            held.callback(second.conn.close)
            self.same(live, second)
            say("tested    decrypted, restored, compared row by row: IDENTICAL")

        self.step = "mark the copy as tested"
        before = [copy for copy in store.copies() if copy.tested]
        store.mark(self.name, facts)
        if before:
            self.news(before[-1], store.facts(before[-1].name), facts)
        return facts

    @staticmethod
    def same(live: Database, second: Database) -> None:
        # Both read one moment: ``live`` still has the one that the copy was made
        # of, whatever people have written since
        wrong = unequal(live, second) + structure(live, second)
        if wrong:
            raise Refused("DIFFERENT, " + "; ".join(wrong))

    @staticmethod
    def news(last, then: dict, now: dict) -> None:
        """Said once: tomorrow today's copy is the one before."""
        words = []
        # A faithful copy of a database that somebody emptied is no good news, and
        # in 29 days there would be no other kind left
        if then["accounts"] >= 10 and now["accounts"] < then["accounts"] / 2:
            words.append(
                "More than half of the accounts are missing in the database since the"
                f" copy {last.name}. That one is deleted on {last.last_day}. Today's"
                " shows the database as it is now."
            )
        # The daily test opens a copy with a key of its own. So it would go well for
        # ever if the copies were made for a key that nobody has
        keys, old = now["keys"], then.get("keys", now["keys"])
        if old != keys:
            words.append(
                "Since today the copies are made for other keys: the ones that end in"
                f" {', '.join(keys)}, before it was {', '.join(old)}. Nothing here can"
                " tell whether you have the private half. Try it today:"
                " restore_backup.py drill."
            )
            if not set(old) & set(keys):
                words.append(
                    f"The last copy for a key of before is deleted on {last.last_day}."
                )
        if words:
            raise Notice(" ".join(words))

    def clean(self, store: Store) -> None:
        self.step = "delete the old copies"
        old = [copy for copy in store.copies() if copy.age(self.now) >= KEEP_DAYS]
        for copy in old:
            store.delete(copy.name)
        say(f"deleted   {len(old)} of {KEEP_DAYS} days or more")

    def standing(self, store) -> str:
        """What the owner has to know after a bad day."""
        try:
            good = [copy for copy in store.copies() if copy.tested]
        except Exception:
            return "The store does not answer, so nobody knows the last good copy."
        if not good:
            return "There is NO good copy."
        last = good[-1]
        days = last.age(self.now)
        return (
            f"The last good copy is {last.name}, {days} day{'s' * (days != 1)} old."
            f" It is deleted on {last.last_day}."
        )


def main(env=os.environ, now: datetime = None, minutes: float = MINUTES) -> int:
    started = time.monotonic()
    run = Run(env, now or datetime.now(timezone.utc))
    problems, monitor, store, facts = [], None, None, None
    say(f"MITA backup {run.name}")

    def attempt(action):
        try:
            return action()
        except Notice as error:
            problems.append(str(error))
        except Exception as error:
            problems.append(f"Could not {run.step}: {reason(error)}.")

    monitor = attempt(lambda: Monitor(setting(env, "BACKUP_MONITOR_URL")))

    def give_up() -> None:
        text = f"Gave up after {minutes:g} minutes. It was to {run.step}."
        say("FAILED    " + text)
        if monitor:
            monitor.tell(text, "/fail", waits=(0, 2))
        os._exit(1)

    # A thread, because a program that hangs in PostgreSQL's library hears nothing
    alarm = threading.Timer(minutes * 60, give_up)
    alarm.daemon = True
    alarm.start()
    if monitor:
        monitor.tell("", "/start", waits=(0,))
    store = attempt(lambda: Store(env))
    if store:
        facts = attempt(lambda: run.make(store))
        attempt(lambda: run.clean(store))
    seconds = time.monotonic() - started
    if problems:
        text = " ".join([*problems, run.standing(store)])
    else:
        text = f"Copy {run.name}, {facts['bytes']} bytes, tested, {seconds:.0f} s."
    if monitor and not monitor.tell(text, "/fail" if problems else ""):
        problems.append("The monitor could not be told.")
        text += " The monitor could not be told."
    alarm.cancel()
    say(("FAILED    " if problems else "OK        ") + text)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

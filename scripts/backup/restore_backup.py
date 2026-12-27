#!/usr/bin/env python3
"""Look at the copies of the daily backup job, try one, bring one back.

    python scripts/backup/restore_backup.py list
    python scripts/backup/restore_backup.py drill --key FILE [--copy NAME]
    TARGET_URL=postgresql://... \\
        python scripts/backup/restore_backup.py restore --key FILE [--copy NAME]

``list``     what is in the store. Exit status 1 when the last good copy is more
             than a day old.
``drill``    opens a copy with the owner's own key and restores it into a
             PostgreSQL that is gone a minute later. The daily job tests every
             copy, but with a key of its own: only a drill proves that the
             owner's key still opens them. Every three months.
``restore``  the same into TARGET_URL, which has to be empty. Never over the live
             database (docs/release/backups.md, "When it is needed").

Both take the newest tested copy unless --copy names another. FILE is what
``age-keygen`` wrote. The settings of the bucket are the job's own; its
read-only pair is enough. The PostgreSQL programs have to be as new as the
database was.
"""

from __future__ import annotations

import argparse
import os
import signal
import sys
from datetime import datetime, timezone
from pathlib import Path

from pyrage import IdentityError, x25519

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copies import (  # noqa: E402
    ENDINGS,
    ROOMS,
    Refused,
    Store,
    clear,
    contents,
    empty_server,
    major,
    reason,
    restore,
    room,
    setting,
    sha256,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release"))
from compare_databases import Database  # noqa: E402


def owners_key(path: str) -> x25519.Identity:
    lines = Path(path).expanduser().read_text().split()
    try:
        (key,) = [line for line in lines if line.startswith("AGE-SECRET-KEY-")]
        return x25519.Identity.from_str(key)
    except (ValueError, IdentityError):
        raise Refused("this file holds no private key, or more than one") from None


def show(store: Store, now: datetime) -> int:
    copies = store.copies()
    for copy in copies:
        print(
            f"{copy.name}  {copy.size / 1e6:9.2f} MB  {copy.age(now):3} days old"
            f"  {'tested' if copy.tested else 'NOT TESTED'}, deleted on {copy.last_day}"
        )
    good = [copy for copy in copies if copy.tested]
    others = len(store.files()) - len(copies) - len(good)
    print(f"{len(copies)} copies, {len(good)} of them tested, {others} other files.")
    print(f"The store itself deletes: {store.own_rule()}.")
    if good and good[-1].age(now) <= 1:
        return 0
    print("There is NO good copy of today or yesterday.")
    return 1


def chosen(store: Store, name: str):
    copies = store.copies()
    found = [c for c in copies if (c.name == name if name else c.tested)]
    if not found:
        raise Refused("there is no such copy" if name else "there is no tested copy")
    newer = [copy.name for copy in copies if copy.name > found[-1].name]
    if newer:
        print(f"Note: there are newer ones, the last is {newer[-1]}.")
    return found[-1]


def bring(store: Store, copy, key, url: str) -> None:
    """Into this empty database, and count what arrived."""
    facts = store.facts(copy.name) if copy.tested else {}
    if facts and major("pg_restore") < int(facts["server"].split(".")[0]):
        raise Refused(
            f"the copy is of PostgreSQL {facts['server']}, the programs here are"
            f" {major('pg_restore')}"
        )
    with room() as folder:
        file = folder / "copy"
        store.get(copy.name, file)
        if facts and sha256(file) != facts["sha256"]:
            raise Refused("this is not the file that was tested")
        restore(file, key, url)
    there = Database(url)
    held = contents(there)
    there.conn.close()
    print(
        f"Restored {copy.name}: schema {held['schema']}, {held['tables']} tables,"
        f" {held['rows']} rows, {held['accounts']} accounts."
    )
    counted = ("schema", "tables", "rows", "accounts")
    if not facts:
        print("This copy was never tested. Nothing says what it should hold.")
    elif any(held[name] != facts[name] for name in counted):
        raise Refused("the numbers are not those of the day it was tested")
    else:
        print("The same numbers as on the day it was made and tested.")


STOPPED = {
    "drill": " Everything it restored is deleted again.",
    "restore": " TARGET_URL may hold a part of the copy. Next time an empty one.",
}
stopped = False


def tidy_up_first(*_) -> None:
    """The window is closed, or Ctrl-C. Left alone, a drill ends at once and leaves
    everybody's data on the disk, with its server running. A second signal must not
    stop the tidying up, nor the programs that do it: they inherit this."""
    global stopped
    stopped = True
    for ending in ENDINGS:
        signal.signal(ending, signal.SIG_IGN)
    raise SystemExit(1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("what", choices=("list", "drill", "restore"))
    parser.add_argument("--key", help="the file age-keygen wrote")
    parser.add_argument("--copy", help="a name from the list")
    options = parser.parse_args()
    if options.what != "list" and not options.key:
        parser.error("--key is needed to open a copy")
    try:
        store = Store(os.environ)
        if options.what == "list":
            return show(store, datetime.now(timezone.utc))
        key, copy = owners_key(options.key), chosen(store, options.copy)
        if options.what == "drill":
            with empty_server() as url:
                bring(store, copy, key, url)
            print("The drill worked. Everything it restored is deleted again.")
            return 0
        url = setting(os.environ, "TARGET_URL")
        target = Database(url)
        if target.columns:
            raise Refused("TARGET_URL is not empty. A copy never goes over anything")
        target.conn.close()
        bring(store, copy, key, url)
        print(
            "Users and passwords of the database are not in a copy. Next:"
            " scripts/mcp/mcp_service_role.sql and scripts/backup/backup_role.sql,"
            " then the new DATABASE_URL of the service and of the backup job."
        )
        return 0
    except (Exception, SystemExit) as error:
        if stopped:
            # It may have come while a folder was being cleared. Nothing stops this
            for folder in [*ROOMS]:
                clear(folder)
            print(f"Stopped.{STOPPED.get(options.what, '')}", file=sys.stderr)
        else:
            print(f"Stopped: {reason(error)}.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    for ending in ENDINGS:
        signal.signal(ending, tidy_up_first)
    sys.exit(main())

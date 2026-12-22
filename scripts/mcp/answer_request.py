#!/usr/bin/env python3
"""Answer a request that a person can only make by writing to support.

    umask 077; python scripts/mcp/answer_request.py copy > copy.json
    python scripts/mcp/answer_request.py password           # they forgot theirs
    python scripts/mcp/answer_request.py waitlist           # off the website's waitlist

Deleting an account is ``delete_account.py``. Run it where ``DATABASE_URL`` is
the database of the account (the API's container has this file and that
variable). First make sure the request came from the account's own address,
and send the answer only to that address.

The address is typed when asked, never given as an argument (those stay in
the shell's history), and never printed. ``copy`` writes the copy, and nothing
else, to the standard output. ``password`` sets a new random password, shows
it once and lifts the pause after wrong passwords. ChatGPT has to connect
again at once, the app within 30 minutes.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import secrets
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
# The app's modules log to the standard output, where only the answer belongs
logging.disable(logging.CRITICAL)


def say(text: str) -> None:
    print(text, file=sys.stderr)


def new_password() -> str:
    from app.core.password_policy import password_policy_violation

    while True:
        password = f"{secrets.token_urlsafe(15)}-{secrets.randbelow(90) + 10}"
        if password_policy_violation(password) is None:
            return password


async def answer(db, request: str, address: str) -> int:
    from sqlalchemy import delete, select

    from app.core.password_security import hash_password_async
    from app.db.models import User
    from app.db.models.waitlist import WaitlistEntry
    from app.services.account_export import copy_of_account

    if request == "waitlist":
        gone = await db.execute(
            delete(WaitlistEntry).where(WaitlistEntry.email == address)
        )
        await db.commit()
        say("Removed." if gone.rowcount else "This address is not on the waitlist.")
        return 0 if gone.rowcount else 1

    found = await db.execute(select(User).where(User.email == address))
    user = found.scalar_one_or_none()
    if user is None:
        say("There is no account with this address. Nothing was changed.")
        return 1

    if request == "copy":
        copy = await copy_of_account(db, user.id, address)
        plain = lambda v: v.isoformat() if isinstance(v, date) else str(v)  # noqa: E731
        print(json.dumps(copy, default=plain, ensure_ascii=False, indent=1))
        say(f"{sum(map(len, copy.values()))} rows from {len(copy)} tables.")
        return 0

    password = new_password()
    user.password_hash = await hash_password_async(password)
    user.token_version = (user.token_version or 0) + 1
    user.failed_login_attempts = 0
    user.account_locked_until = None
    user.password_reset_token = None
    user.password_reset_expires = None
    await db.commit()
    print(password)
    say("This is the new password. It is not shown again.")
    return 0


async def run(request: str) -> int:
    from app.core.async_session import close_database, get_async_db_context
    from app.core.email_policy import normalize_email

    say("Address the request came from:")
    address = normalize_email(input())
    if address is None:
        say("That is not an e-mail address. Nothing was changed.")
        return 2
    if request != "copy":
        say("The same address again:")
        if normalize_email(input()) != address:
            say("The two addresses differ. Nothing was changed.")
            return 2
    try:
        async with get_async_db_context() as db:
            return await answer(db, request, address)
    finally:
        await close_database()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("request", choices=("copy", "password", "waitlist"))
    return asyncio.run(run(parser.parse_args().request))


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Delete one MITA account because its owner asked for it.

An account made in ChatGPT has no button for this: ChatGPT only disconnects,
and the MITA app, which has one, is not released. Until it is, the person
writes to support, and whoever answers runs this where ``DATABASE_URL`` is the
database of the account (the API's container has this file and that variable):

    python scripts/mcp/delete_account.py            # shows what would go
    python scripts/mcp/delete_account.py --delete   # deletes it, for good

First make sure the request is the owner's: it came from the account's own
address. The address is typed when asked, never given as an argument (those
stay in the shell's history), and never printed; the output is the number of
rows by table. Showing is the same deletion, rolled back.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


async def run(delete: bool) -> int:
    from sqlalchemy import select

    from app.core.async_session import close_database, get_async_db_context
    from app.core.email_policy import normalize_email
    from app.db.models import User
    from app.services.account_deletion import delete_account

    address = normalize_email(input("Address of the account: "))
    print()
    if address is None:
        print("That is not an e-mail address. Nothing was deleted.")
        return 2
    if delete:
        again = normalize_email(input("The same address again, to delete it: "))
        print()
        if again != address:
            print("The two addresses differ. Nothing was deleted.")
            return 2
    try:
        async with get_async_db_context() as db:
            found = await db.execute(select(User.id).where(User.email == address))
            user_id = found.scalar_one_or_none()
            if user_id is None:
                print("There is no account with this address. Nothing was deleted.")
                return 1
            for table, rows in (await delete_account(db, user_id)).items():
                print(f"  {table}: {rows}")
            if delete:
                await db.commit()
                print("The account and everything above were deleted.")
            else:
                await db.rollback()
                print("Nothing was deleted: this is what --delete would remove.")
            return 0
    finally:
        await close_database()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--delete", action="store_true", help="delete it, for good")
    return asyncio.run(run(parser.parse_args().delete))


if __name__ == "__main__":
    sys.exit(main())

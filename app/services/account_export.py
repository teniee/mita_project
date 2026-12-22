"""A copy of what MITA keeps about one person, for that person.

The tables are read from the database, as for a deletion
(``account_deletion``), so a table added later is in the copy without a change
here. Left out are secrets and their digests: a copy sent by mail must not
help anybody to sign in.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List
from uuid import UUID

from sqlalchemy import MetaData, Table, Uuid, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.services.account_deletion import tables_about_people

_SECRET = re.compile(r"password|token|hash|secret|challenge")

Rows = List[Dict[str, Any]]


def _rows(db: Session, name: str, column: str, value: Any, schema=None) -> Rows:
    table = Table(
        name,
        MetaData(),
        schema=schema,
        autoload_with=db.connection(),
        resolve_fks=False,
    )
    owner = table.c[column]
    if isinstance(value, UUID) and not isinstance(owner.type, Uuid):
        value = str(value)
    shown = [c for c in table.columns if not _SECRET.search(c.name)]
    return [
        dict(row) for row in db.execute(select(*shown).where(owner == value)).mappings()
    ]


async def copy_of_account(
    db: AsyncSession, user_id: UUID, address: str
) -> Dict[str, Rows]:
    """Every row about this person, by table. Reads only.

    Usage events are linked by a key of their own, and the website's waitlist
    knows only an address, so both are looked up by that.
    """
    copy = {"users": await db.run_sync(_rows, "users", "id", user_id)}
    for name in await tables_about_people(db):
        copy[name] = await db.run_sync(_rows, name, "user_id", user_id)
    for identity in copy.get("analytics_identities", []):
        copy["usage_events"] = await db.run_sync(
            _rows, "events", "user_key", identity["user_key"], "analytics"
        )
    copy["waitlist"] = await db.run_sync(_rows, "waitlist", "email", address)
    return {name: rows for name, rows in copy.items() if rows}

"""Deleting an account: every row about the person, at once or not at all.

Most tables go with the ``users`` row (ON DELETE CASCADE), but not all. The
ledger does not, on purpose: a stray delete of a user must fail, never take
the expenses with it silently (migration 0036). Several older tables have no
rule, or no link to ``users`` at all. So the tables are read from the
database: every table with a ``user_id`` is emptied of this person's rows,
then the ``users`` row goes, and with it what cascades (usage events linked
to them included). A table added later is covered without a change here, and
one that keeps the ``users`` row in any other way fails the whole deletion.

Two things stay, because neither is about a person: ChatGPT's own client
registration (``mcp_oauth_clients``; other people's connections may use the
same one) and usage events never linked to anybody.
"""

from __future__ import annotations

from typing import Dict
from uuid import UUID

from sqlalchemy import String, Uuid, column, delete, table, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User
from app.services.core.engine.expense_tracker import lock_user_ledger

_TABLES = text(
    """
    SELECT c.table_name, c.udt_name = 'uuid' AS is_uuid
      FROM information_schema.columns c
      JOIN information_schema.tables t USING (table_schema, table_name)
     WHERE c.table_schema = current_schema() AND c.column_name = 'user_id'
       AND t.table_type = 'BASE TABLE'
     ORDER BY 1
    """
)
# Rows of these are pointed at by rows of the others: emptied last, in order.
_LAST = ("scheduled_expenses", "transactions", "installments", "habits", "goals")


async def tables_about_people(db: AsyncSession) -> Dict[str, bool]:
    """Every table with a ``user_id``, and whether that column is a UUID."""
    return {row.table_name: row.is_uuid for row in await db.execute(_TABLES)}


async def delete_account(db: AsyncSession, user_id: UUID) -> Dict[str, int]:
    """Delete the account and every row about its owner; the caller commits.

    Returns how many rows went from each table that had any (rows that went
    by cascade are not counted). Holds the user's ledger lock, so an expense
    being recorded at the same moment is not left behind.
    """
    await db.run_sync(lock_user_ledger, user_id)
    found = await tables_about_people(db)
    in_order = [t for t in found if t not in _LAST] + [t for t in _LAST if t in found]
    gone: Dict[str, int] = {}
    for name in in_order:
        owner = column("user_id", Uuid() if found[name] else String())
        value = user_id if found[name] else str(user_id)
        result = await db.execute(delete(table(name, owner)).where(owner == value))
        if result.rowcount:
            gone[name] = result.rowcount
    result = await db.execute(
        delete(User.__table__).where(User.__table__.c.id == user_id)
    )
    gone["users"] = result.rowcount
    return gone

"""Deleting an account deletes the account (release audit, 2026-12-22).

Through the app's real routes and database. Until 2.13.0:

* the app sends ``confirmation`` in the request body and the route read it
  from the query only, so the app's own request was always refused (422);
* with the query form, one recorded expense was enough for a 500 and nothing
  deleted: the ledger does not go with the ``users`` row (migration 0036);
* rows in the older tables without a link to ``users`` would have stayed.

Every table that holds a user's rows is read from the database, so a table
added later is covered here too.

Requires: PostgreSQL at DATABASE_URL (test_mita) with migrations at head.
"""

import logging
import subprocess
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, Table, Uuid, delete, func, insert, select, text

# As mobile_app/lib/services/api_service.dart sends it
APP_BODY = {"timestamp": "2026-12-22T12:00:00.000", "confirmation": True}
PATH = "/api/auth/delete-account"
SCRIPT = Path(__file__).resolve().parents[2] / "scripts/mcp/delete_account.py"

# What a check constraint or a short column asks for; anything else is filled
# by its type.
SPECIAL = {
    ("mcp_month_rules", "month"): date(2026, 12, 1),
    ("mcp_month_rules", "replaces"): [],
    ("mcp_income_receipts", "kind"): "pay",
    ("mcp_obligation_reviews", "action"): "confirmed",
    ("mcp_obligation_reviews", "source"): "user",
    ("mcp_setup_answers", "topic"): "regular_payments",
    ("mcp_setup_answers", "answer"): "none",
    ("mcp_window_decisions", "month"): date(2026, 12, 1),
    ("mcp_window_decisions", "decision"): "accepted",
    ("product_feedback", "type"): "other",
    ("product_feedback", "feature_area"): "budget",
    ("spending_patterns", "kind"): "flexible",
}
BY_TYPE = {
    bool: True,
    date: date(2026, 12, 22),
    datetime: datetime(2026, 12, 22, tzinfo=timezone.utc),
    Decimal: 1,
    dict: {},
    float: 1.0,
    int: 1,
}
OWNED = """
    SELECT c.table_name FROM information_schema.columns c
      JOIN information_schema.tables t USING (table_schema, table_name)
     WHERE c.table_schema = 'public' AND c.column_name = 'user_id'
       AND t.table_type = 'BASE TABLE' ORDER BY 1"""
TABLES = MetaData()


@pytest.fixture(scope="module")
def client():
    from app.main import app

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def db():
    import app.core.session as session_module

    gen = session_module.get_db()
    session = next(gen)
    try:
        yield session
    finally:
        session.rollback()
        gen.close()


def table_of(db, name) -> Table:
    """The table as the database has it, not as the models describe it."""
    return Table(name, TABLES, autoload_with=db.connection())


def owned(db) -> list:
    return [table_of(db, name) for name in db.execute(text(OWNED)).scalars()]


def his(table, user_id):
    column = table.c.user_id
    return column == (user_id if isinstance(column.type, Uuid) else str(user_id))


def add_row(db, table, user_id, made):
    """One row of ``table`` for this user, with the rows it points at."""
    if table.name in made:
        return made[table.name]
    values = {}
    for column in table.columns:
        kind = column.type.python_type
        if column.name == "user_id":
            values["user_id"] = user_id if kind is UUID else str(user_id)
        elif column.server_default is not None or column.nullable:
            continue
        elif column.foreign_keys:
            (link,) = column.foreign_keys
            values[column.name] = add_row(db, link.column.table, user_id, made)
        elif (table.name, column.name) in SPECIAL:
            values[column.name] = SPECIAL[(table.name, column.name)]
        elif kind is UUID:
            values[column.name] = uuid4()
        elif kind is str:
            values[column.name] = uuid4().hex[: min(12, column.type.length or 12)]
        else:
            values[column.name] = BY_TYPE[kind]
    row = db.execute(insert(table).values(values).returning(table)).mappings().one()
    made[table.name] = row.get("id", row.get("client_id"))
    return made[table.name]


def rows(db, user_id) -> dict:
    """Rows about this user, by table."""
    db.rollback()
    count = select(func.count())
    found = {
        table.name: db.execute(count.where(his(table, user_id))).scalar_one()
        for table in owned(db)
    }
    users = table_of(db, "users")
    found["users"] = db.execute(count.where(users.c.id == user_id)).scalar_one()
    return found


class Person:
    """An account made on the app's own sign-up route, with one row in every
    table that can hold something about its owner."""

    def __init__(self, client, db):
        self.email = f"leaving_{uuid4().hex[:10]}@mita.app"
        made = client.post(
            "/api/auth/register",
            json={
                "email": self.email,
                "password": "Str0ng!passw0rd#2026",
                "country": "US",
            },
        )
        assert made.status_code in (200, 201), made.text
        self.headers = {
            "Authorization": f"Bearer {made.json()['data']['access_token']}"
        }
        self.id = db.execute(
            text("SELECT id FROM users WHERE email = :e"), {"e": self.email}
        ).scalar_one()
        self.rows = {}
        for table in owned(db):
            add_row(db, table, self.id, self.rows)
        key = db.execute(
            text("SELECT user_key FROM analytics_identities WHERE user_id = :u"),
            {"u": self.id},
        ).scalar_one()
        self.key = key
        db.execute(
            text(
                "INSERT INTO analytics.events (occurred_at, user_key, event_name,"
                " status, surface, server_version, tool_contract_version)"
                " VALUES (now(), :k, 'tool_call_succeeded', 'ok', 'chatgpt', '0', '0')"
            ),
            {"k": key},
        )
        db.commit()

    def events(self, db):
        db.rollback()
        return db.execute(
            text("SELECT count(*) FROM analytics.events WHERE user_key = :k"),
            {"k": self.key},
        ).scalar_one()


@pytest.fixture
def people(client, db):
    leaving, staying = Person(client, db), Person(client, db)
    assert set(rows(db, leaving.id).values()) == {1}, rows(db, leaving.id)
    yield leaving, staying
    db.rollback()
    for person in (leaving, staying):
        for table in owned(db):
            db.execute(delete(table).where(his(table, person.id)))
        db.execute(text("DELETE FROM users WHERE id = :u"), {"u": person.id})
    db.commit()


@pytest.mark.parametrize(
    "request_as",
    [{"json": APP_BODY}, {"params": {"confirmation": "true"}}],
    ids=["the app's own request", "in the query"],
)
def test_nothing_about_the_person_is_left(client, db, people, request_as, caplog):
    leaving, staying = people
    caplog.set_level(logging.INFO)
    answer = client.request("DELETE", PATH, headers=leaving.headers, **request_as)
    assert answer.status_code == 200, answer.text

    assert {t: n for t, n in rows(db, leaving.id).items() if n} == {}
    assert leaving.events(db) == 0
    # Everybody else keeps everything
    assert set(rows(db, staying.id).values()) == {1}
    assert staying.events(db) == 1
    # The sign-in is worth nothing, and the log does not keep the address
    assert client.get("/api/users/me", headers=leaving.headers).status_code == 401
    assert client.get("/api/users/me", headers=staying.headers).status_code == 200
    assert leaving.email not in caplog.text


@pytest.mark.parametrize(
    "request_as",
    [
        {},
        {"json": {**APP_BODY, "confirmation": False}},
        {"json": {"timestamp": APP_BODY["timestamp"]}},
        {"params": {"confirmation": "false"}},
        # Contradicting answers are not a yes
        {"params": {"confirmation": "false"}, "json": APP_BODY},
        {"params": {"confirmation": "true"}, "json": {"confirmation": False}},
    ],
)
def test_without_a_yes_nothing_is_deleted(client, db, people, request_as):
    leaving, _ = people
    answer = client.request("DELETE", PATH, headers=leaving.headers, **request_as)
    assert answer.status_code == 422, answer.text
    assert set(rows(db, leaving.id).values()) == {1}


def test_it_is_all_or_nothing(client, db, people):
    """A table that keeps the ``users`` row and that nobody told MITA about:
    the deletion fails, says so, and nothing is half-deleted."""
    leaving, _ = people
    db.execute(text("CREATE TABLE zz_keeps_users (person uuid REFERENCES users (id))"))
    try:
        db.execute(
            text("INSERT INTO zz_keeps_users VALUES (:u)"), {"u": str(leaving.id)}
        )
        db.commit()
        answer = client.request(
            "DELETE", PATH, headers=leaving.headers, params={"confirmation": "true"}
        )
        assert answer.status_code == 500
        assert set(rows(db, leaving.id).values()) == {1}
        assert leaving.events(db) == 1
    finally:
        db.rollback()
        db.execute(text("DROP TABLE zz_keeps_users"))
        db.commit()


def test_where_the_ledger_keeps_the_user_row(client, db, people):
    """The models declare the ledger's links without ON DELETE, and migration
    0036 found production like that; a database built from the migrations has
    no such rule. The account goes either way."""
    leaving, staying = people
    db.execute(
        text("UPDATE transactions SET goal_id = :g WHERE user_id = :u"),
        {"g": str(leaving.rows["goals"]), "u": str(leaving.id)},
    )
    links = {"zz_user": ("user_id", "users"), "zz_goal": ("goal_id", "goals")}
    try:
        for name, (column, target) in links.items():
            db.execute(
                text(
                    f"ALTER TABLE transactions ADD CONSTRAINT {name} FOREIGN KEY"
                    f" ({column}) REFERENCES {target} (id) NOT VALID"
                )
            )
        db.commit()
        answer = client.request("DELETE", PATH, headers=leaving.headers, json=APP_BODY)
        assert answer.status_code == 200, answer.text
        assert {t: n for t, n in rows(db, leaving.id).items() if n} == {}
        assert set(rows(db, staying.id).values()) == {1}
    finally:
        db.rollback()
        for name in links:
            db.execute(
                text(f"ALTER TABLE transactions DROP CONSTRAINT IF EXISTS {name}")
            )
        db.commit()


def test_support_deletes_an_account_on_request(client, db, people):
    """scripts/mcp/delete_account.py: until the app is released, the only way
    for a person who signed up in ChatGPT. It shows first, deletes only with
    --delete and the address typed twice, and never prints an address."""
    leaving, staying = people

    def script(*arguments, typed):
        done = subprocess.run(
            [sys.executable, str(SCRIPT), *arguments],
            input="".join(f"{line}\n" for line in typed),
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert leaving.email not in done.stdout + done.stderr
        return done.returncode, done.stdout

    code, shown = script(typed=[leaving.email.upper()])
    assert code == 0 and "Nothing was deleted" in shown and "transactions: 1" in shown
    code, shown = script("--delete", typed=[leaving.email, staying.email])
    assert code == 2 and "Nothing was deleted" in shown
    code, shown = script("--delete", typed=["nobody@mita.app"] * 2)
    assert code == 1 and "no account" in shown
    assert set(rows(db, leaving.id).values()) == {1}

    code, shown = script("--delete", typed=[leaving.email] * 2)
    assert code == 0 and "were deleted" in shown
    assert {t: n for t, n in rows(db, leaving.id).items() if n} == {}
    assert set(rows(db, staying.id).values()) == {1}
    code, shown = script("--delete", typed=[leaving.email] * 2)
    assert code == 1

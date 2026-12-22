"""scripts/mcp/answer_request.py: what the policy promises and only support can
do until the app is released (launch preparation, 2026-12-22). A copy of
everything about the person and nothing about anybody else; a way back in for
someone who forgot the password; off the waitlist.

Requires: PostgreSQL at DATABASE_URL (test_mita) with migrations at head.
"""

import json
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text

# The two people of the deletion tests: one row in every table about a person
from app.tests.test_account_deletion import (  # noqa: F401
    client,
    db,
    owned,
    people,
    rows,
)

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/mcp/answer_request.py"
OLD_PASSWORD = "Str0ng!passw0rd#2026"


def script(request, *typed):
    done = subprocess.run(
        [sys.executable, str(SCRIPT), request],
        input="".join(f"{line}\n" for line in typed),
        capture_output=True,
        text=True,
        timeout=120,
    )
    for line in typed:
        assert line.lower() not in done.stderr.lower()
    return done.returncode, done.stdout, done.stderr


def sign_in(client, person, password):  # noqa: F811
    said = {"email": person.email, "password": password}
    return client.post("/api/auth/login", json=said)


def test_a_copy_of_everything_about_one_person(db, people):  # noqa: F811
    asking, other = people
    secret = {"h": uuid4().hex, "u": asking.id}
    db.execute(
        text("UPDATE mcp_oauth_refresh_tokens SET token_hash = :h WHERE user_id = :u"),
        secret,
    )
    db.commit()
    code, shown, said = script("copy", asking.email.upper())
    assert code == 0, said
    copy = json.loads(shown)

    tables = {table.name for table in owned(db)}
    assert set(copy) == tables | {"users", "usage_events"}
    assert {len(kept) for kept in copy.values()} == {1}
    assert copy["users"][0]["email"] == asking.email
    # Nobody else, and nothing that would open the account
    assert other.email not in shown and str(other.id) not in shown
    assert other.key not in shown
    assert secret["h"] not in shown and "$2b$" not in shown
    assert not [c for kept in copy.values() for c in kept[0] if "password" in c]
    # Reading changes nothing
    assert set(rows(db, asking.id).values()) == {1}


def test_a_way_back_in_for_a_forgotten_password(client, db, people):  # noqa: F811
    forgot, other = people
    db.execute(
        text(
            "UPDATE users SET failed_login_attempts = 5,"
            " account_locked_until = now() + interval '30 minutes' WHERE id = :u"
        ),
        {"u": forgot.id},
    )
    db.commit()
    code, shown, _ = script("password", forgot.email, other.email)
    assert (code, shown) == (2, "")
    assert client.get("/api/users/me", headers=forgot.headers).status_code == 200

    code, shown, said = script("password", forgot.email, forgot.email)
    assert code == 0 and "not shown again" in said
    password = shown.strip()
    assert len(password) >= 20
    assert sign_in(client, forgot, OLD_PASSWORD).status_code == 401
    assert sign_in(client, forgot, password).status_code == 200
    # Every earlier connection is over. ChatGPT is refused on its next call
    # (tests_mcp/test_oauth_flow.py); the app looks at tokens over 30 minutes old.
    db.rollback()
    version = "SELECT token_version FROM users WHERE id = :u"
    assert db.execute(text(version), {"u": forgot.id}).scalar_one() == 2
    assert db.execute(text(version), {"u": other.id}).scalar_one() == 1
    # The budget is untouched
    assert set(rows(db, forgot.id).values()) == {1}


def test_off_the_waitlist(client, db, people):  # noqa: F811
    leaving, staying = people
    for person in people:
        said = client.post("/api/waitlist/join", json={"email": person.email})
        assert said.status_code == 201
    assert "waitlist" in json.loads(script("copy", leaving.email)[1])

    assert script("waitlist", leaving.email, leaving.email)[0] == 0
    left = "SELECT email FROM waitlist WHERE email = ANY(:a)"
    both = {"a": [leaving.email, staying.email]}
    db.rollback()
    assert db.execute(text(left), both).scalars().all() == [staying.email]
    assert script("waitlist", leaving.email, leaving.email)[0] == 1
    # The account is another matter
    assert rows(db, leaving.id)["users"] == 1
    db.execute(text("DELETE FROM waitlist WHERE email = ANY(:a)"), both)
    db.commit()


def test_nobody_by_that_address():
    nobody = f"nobody_{uuid4().hex[:8]}@mita.app"
    assert script("copy", nobody)[:2] == (1, "")
    assert script("password", nobody, nobody)[:2] == (1, "")
    assert script("copy", "not an address")[:2] == (2, "")

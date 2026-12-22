"""An invitation link is made to be passed around, so it must not say who sent
it (launch preparation, 2026-12-22). Until then ``GET /api/waitlist/status``
answered anybody who had the link with the sender's full e-mail address, and
every sign-up wrote the address to the log: the confirmation mail cannot be
sent yet, and the warning about that named it.

Requires: PostgreSQL at DATABASE_URL (test_mita) with migrations at head.
"""

import logging
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text


@pytest.fixture(scope="module")
def client():
    from app.main import app

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def join(client):
    import app.core.session as session_module

    joined = []

    def one(ref_code=None):
        address = f"waiting_{uuid4().hex[:10]}@mita.app"
        joined.append(address)
        said = {"email": address, **({"ref_code": ref_code} if ref_code else {})}
        answer = client.post("/api/waitlist/join", json=said)
        assert answer.status_code == 201, answer.text
        return address, answer.json()

    yield one
    gen = session_module.get_db()
    db = next(gen)
    db.execute(text("DELETE FROM waitlist WHERE email = ANY(:a)"), {"a": joined})
    db.commit()
    gen.close()


def test_the_link_does_not_say_whose_it_is(client, join):
    address, mine = join()
    shown = client.get(f"/api/waitlist/status/{mine['ref_code']}")
    assert shown.status_code == 200
    assert address not in shown.text and "email" not in shown.json()
    # What the page needs is still there
    assert shown.json()["effective_position"] == mine["effective_position"]
    assert shown.json()["referral_link"].endswith(f"?ref={mine['ref_code']}")


def test_no_address_in_the_log(join, caplog):
    # The app's loggers do not pass their lines on, so listen at the source
    source = logging.getLogger("app")
    source.addHandler(caplog.handler)
    try:
        first, mine = join()
        second, _ = join(ref_code=mine["ref_code"])
    finally:
        source.removeHandler(caplog.handler)
    assert "Waitlist confirmation email failed for entry" in caplog.text
    assert first not in caplog.text and second not in caplog.text

"""A reset token never leaves in a link to a place MITA does not run (launch
preparation, 2026-12-22). The links named app.mita.finance. Nobody has
registered mita.finance, so whoever does would receive every token that is
clicked, with the address it opens."""

from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest

from app.core.config import settings
from app.services import email_queue_service, email_service

ADDRESS = "sam+mita@example.test"


@pytest.fixture
def mailed(monkeypatch):
    sent = []

    async def keep(**mail):
        sent.append(mail["variables"])
        return "job"

    monkeypatch.setattr(email_queue_service, "queue_email", keep)
    monkeypatch.setattr(email_service.email_service, "send_email", keep)
    return sent


async def both():
    await email_queue_service.queue_password_reset_email(ADDRESS, "Sam", "tok", "1")
    user = SimpleNamespace(email=ADDRESS, id="1")
    await email_service.send_password_reset_email(user, "tok", None)


@pytest.mark.asyncio
async def test_no_page_no_link(mailed, monkeypatch):
    assert type(settings).model_fields["WEB_APP_URL"].default == ""
    monkeypatch.setattr(settings, "WEB_APP_URL", "")
    with pytest.raises(RuntimeError, match="WEB_APP_URL"):
        await email_queue_service.queue_password_reset_email(ADDRESS, "S", "tok", "1")
    with pytest.raises(RuntimeError, match="WEB_APP_URL"):
        await email_service.send_password_reset_email(
            SimpleNamespace(email=ADDRESS, id="1"), "tok", None
        )
    assert mailed == []


@pytest.mark.asyncio
async def test_the_link_leads_to_the_configured_site(mailed, monkeypatch):
    monkeypatch.setattr(settings, "WEB_APP_URL", "https://app.example.test/")
    await both()
    assert len(mailed) == 2
    for variables in mailed:
        link = urlsplit(variables["reset_link"])
        assert (link.netloc, link.path) == ("app.example.test", "/reset-password")
        # A "+" in the address survives
        assert parse_qs(link.query) == {"token": ["tok"], "email": [ADDRESS]}

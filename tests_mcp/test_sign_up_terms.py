"""The terms and the privacy policy on the page where people create an account.

Until 2026-12-24 that page named neither, although the terms say "By creating a
MITA account, you agree to them" (docs/release/sign-up-terms.md). The rules:

* a new account needs the tick at the terms, from the browser and again from the
  server; the box starts empty, and the terms and the policy are one tap away;
* the box is the agreement and what the terms ask about age, nothing else: no
  date of birth, no consent to statistics, no claim that MITA checks;
* a refusal makes nothing, counts nothing and forgets nothing but the passwords;
* without both addresses the page is what it was; production has to have them.
"""

import re
from html import unescape
from pathlib import Path

import pytest
from sqlalchemy import text

from app.mcp.auth import pages
from app.mcp.auth.login import TERMS_NOT_TICKED
from app.mcp.config import McpConfigError, load_settings
from tests_mcp.conftest import PASSWORD, Harness, make_settings
from tests_mcp.test_auth_ui import element, parse, visible_text
from tests_mcp.test_registration import (
    NEW_PASSWORD,
    _login_url,
    _sign_in,
    _sign_up,
    _user_row,
)
from tests_mcp.test_secret_separation import _env_for

TERMS, PRIVACY = make_settings().terms_url, make_settings().privacy_url
REPO = Path(__file__).resolve().parents[1]


def boxes(html: str) -> dict:
    return {
        attrs["name"]: attrs
        for tag, attrs in parse(html).tags
        if tag == "input" and attrs.get("type") == "checkbox"
    }


def links(html: str) -> dict:
    return {
        attrs["href"]: attrs
        for tag, attrs in parse(html).tags
        if tag == "a" and attrs.get("href", "").startswith("https://")
    }


def said(sentence: str) -> str:
    """A sentence of the page as a person reads it."""
    return sentence.format(terms=pages.TERMS_NAME, privacy=pages.PRIVACY_NAME)


def card(html: str) -> str:
    return html.split('id="auth"', 1)[1].split("</section>", 1)[0]


async def _tabs(http):
    _, _, url = await _login_url(http)
    return await http.get(url), await http.get(url + "&mode=register")


# --- what the page shows -----------------------------------------------------------


async def test_a_new_account_needs_the_tick_and_shows_both_pages(mcp):
    async with mcp.http() as http:
        _, sign_up = await _tabs(http)
    html = sign_up.text
    box = boxes(html)["terms"]
    assert "required" in box and "checked" not in box and box["value"] == "1"
    words = visible_text(card(html)).replace(" .", ".")
    for sentence in (pages.TERMS_LABEL, pages.PRIVACY_NOTE):
        assert said(sentence) in words, sentence
    # Both open beside the form: what the person has typed stays.
    for address in (TERMS, PRIVACY):
        assert links(html)[address]["target"] == "_blank"
        assert links(html)[address]["rel"] == "noopener noreferrer"
    # The last thing before the button, after everything that is optional.
    order = [
        html.index(part)
        for part in (
            'name="usage_stats"',
            'name="terms"',
            f'href="{PRIVACY}"',
            '<button class="btn btn-primary"',
        )
    ]
    assert order == sorted(order)


async def test_the_words_ask_what_the_terms_ask_and_claim_no_check(mcp):
    """From 13 or the country's higher age, under 18 with a parent's or legal
    guardian's permission (the owner, 2026-12-24). No date of birth."""
    label = said(pages.TERMS_LABEL)
    for part in ("at least 13", "older if my country requires it", "under 18"):
        assert part in label
    assert "parent’s or legal guardian’s permission" in label
    # Reading the policy is not agreeing to it.
    assert "agree" not in pages.PRIVACY_NOTE and pages.PRIVACY_NAME not in label
    async with mcp.http() as http:
        for page in await _tabs(http):
            inputs = [a for tag, a in parse(page.text).tags if tag == "input"]
            assert not {a["type"] for a in inputs} & {"date", "number"}
            assert not re.search(
                r"birth|verif(y|ied) (your|age)|we check", visible_text(page.text), re.I
            )


async def test_signing_in_agrees_to_nothing_and_shows_both_pages(mcp, seed):
    user = await seed.user()
    async with mcp.http() as http:
        sign_in, _ = await _tabs(http)
        _, _, url = await _login_url(http)
        done = await _sign_in(http, url, user.email, PASSWORD)
    assert "terms" not in boxes(sign_in.text)
    assert {TERMS, PRIVACY} <= set(links(sign_in.text))
    assert done.status_code == 302


async def test_the_statistics_stay_a_choice_and_say_who_should_leave_them(mcp):
    async with mcp.http() as http:
        for page in await _tabs(http):
            box = boxes(page.text)["usage_stats"]
            assert "required" not in box and "checked" not in box
            assert pages.USAGE_STATS_NOTE in visible_text(page.text)
    assert "Optional" in pages.USAGE_STATS_NOTE and "16" in pages.USAGE_STATS_NOTE


# --- what the server does -----------------------------------------------------------


async def test_without_the_tick_nothing_is_made_and_nothing_counted(
    make_service, connection
):
    """The browser stops it first; this is for one that does not."""
    harness = Harness(make_service, make_settings(registrations_per_hour=1))
    email = "no.tick@example.test"
    async with harness.http() as http:
        _, _, url = await _login_url(http)
        for value in (None, "", "0", "on"):
            _, refused = await _sign_up(http, url, email, terms=value)
            assert refused.status_code == 400, value
            assert "location" not in refused.headers
            assert await _user_row(connection, email) is None
        html = refused.text
        # The same request goes on: the one sign-up of this hour is still there.
        _, done = await _sign_up(http, url, email)
        assert done.status_code == 302, done.text
    assert await _user_row(connection, email) is not None

    page = parse(html)
    box = boxes(html)["terms"]
    assert box["aria-invalid"] == "true" and "autofocus" in box
    assert box["aria-describedby"] == "form-error"
    assert element(page, "form-error")["role"] == "alert"
    assert unescape(html).count(TERMS_NOT_TICKED) == 1
    # Said beside the box, not a screen above it.
    assert html.index('name="usage_stats"') < html.index('id="form-error"')
    assert html.index('id="form-error"') < html.index('name="terms"')
    # What was typed stays, but for the passwords; the other choice too.
    assert element(page, "email")["value"] == email
    assert "aria-invalid" not in element(page, "email")
    assert "checked" in boxes(html)["usage_stats"]
    assert NEW_PASSWORD not in html


async def test_the_tick_stays_when_something_else_is_wrong(mcp, connection):
    async with mcp.http() as http:
        _, _, url = await _login_url(http)
        _, wrong = await _sign_up(
            http, url, "typo@example.test", confirm="Other-Pass-2026!"
        )
        _, both = await _sign_up(
            http, url, "typo@example.test", confirm="Other-Pass-2026!", terms=None
        )
    assert wrong.status_code == both.status_code == 400
    assert "checked" in boxes(wrong.text)["terms"]
    # One thing at a time, from the top of the form to its end.
    assert "do not match" in both.text and TERMS_NOT_TICKED not in unescape(both.text)
    assert "checked" not in boxes(both.text)["terms"]
    for page in (wrong, both):  # an error above the form stays above the form
        assert page.text.index('id="form-error"') < page.text.index("<form ")
    assert await _user_row(connection, "typo@example.test") is None


async def test_agreeing_to_the_terms_is_no_consent_to_statistics(
    mcp, connection, analytics_sink
):
    async with mcp.http() as http:
        _, _, url = await _login_url(http)
        _, agreed = await _sign_up(http, url, "agreed@example.test", usage=None)
        _, _, url = await _login_url(http)
        _, helped = await _sign_up(http, url, "helped@example.test", terms=None)
    assert agreed.status_code == 302
    assert helped.status_code == 400  # and the other way round
    row = await _user_row(connection, "agreed@example.test")
    enabled = await connection.scalar(
        text(
            "SELECT usage_analytics_enabled FROM mcp_user_profiles WHERE user_id = :u"
        ),
        {"u": row.id},
    )
    assert enabled is False
    for event in analytics_sink.events:
        assert event.user_key is None and event.session_key is None


# --- without the addresses ------------------------------------------------------------


async def test_without_the_addresses_the_page_is_what_it_was(make_service, connection):
    """Until the website is published there is nothing to link to."""
    harness = Harness(make_service, make_settings(terms_url="", privacy_url=""))
    async with harness.http() as http:
        for page in await _tabs(http):
            assert set(boxes(page.text)) == {"usage_stats"}
            body = visible_text(page.text)
            for words in (
                pages.TERMS_NAME,
                pages.PRIVACY_NAME,
                pages.USAGE_STATS_NOTE,
                "at least 13",
            ):
                assert words not in body, words
        _, _, url = await _login_url(http)
        _, done = await _sign_up(http, url, "before@example.test", terms=None)
    assert done.status_code == 302
    assert await _user_row(connection, "before@example.test") is not None


def _production(monkeypatch):
    _env_for(monkeypatch, "production")
    monkeypatch.setenv("MCP_WIDGET_DOMAIN", "https://mcp.example.test")


def test_production_refuses_to_start_without_both_pages(monkeypatch):
    _production(monkeypatch)
    settings = load_settings()
    assert settings.terms_url == TERMS and settings.privacy_url == PRIVACY
    monkeypatch.delenv("MCP_TERMS_URL")
    monkeypatch.delenv("MCP_PRIVACY_URL")
    with pytest.raises(McpConfigError, match="required in production"):
        load_settings()


@pytest.mark.parametrize("environment", ["production", "staging", "test"])
@pytest.mark.parametrize("missing", ["MCP_TERMS_URL", "MCP_PRIVACY_URL"])
def test_one_page_without_the_other_is_refused(monkeypatch, environment, missing):
    _production(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", environment)
    monkeypatch.delenv(missing)
    with pytest.raises(McpConfigError, match="belong together"):
        load_settings()


@pytest.mark.parametrize("name", ["MCP_TERMS_URL", "MCP_PRIVACY_URL"])
@pytest.mark.parametrize(
    "address",
    [
        "http://www.example.test/terms",
        "www.example.test/terms",
        "https:///terms",
        "https://somebody:secret@www.example.test/terms",
        "https://www.example.test/te rms",
        "javascript:alert(1)",
        "/terms",
    ],
)
def test_only_an_https_page_is_accepted(monkeypatch, name, address):
    _production(monkeypatch)
    monkeypatch.setenv(name, address)
    with pytest.raises(McpConfigError, match=f"{name} must be the https address"):
        load_settings()


def test_staging_may_run_without_the_pages(monkeypatch):
    _env_for(monkeypatch, "staging")
    monkeypatch.delenv("MCP_TERMS_URL")
    monkeypatch.delenv("MCP_PRIVACY_URL")
    assert load_settings().terms_url == load_settings().privacy_url == ""


# --- the documents say what the page says ------------------------------------------------


def test_the_note_for_the_lawyer_quotes_the_page_word_for_word():
    note = " ".join(
        (REPO / "docs/release/sign-up-terms.md")
        .read_text()
        .replace("\n> ", " ")
        .split()
    )
    for sentence in (
        said(pages.TERMS_LABEL),
        said(pages.PRIVACY_NOTE),
        pages.USAGE_STATS_NOTE,
        TERMS_NOT_TICKED,
    ):
        assert sentence.replace("’", "'") in note.replace("’", "'"), sentence

"""The plugin package validates, and the validator rejects what OpenAI rejects."""

import copy
import importlib.util
import json
import re
from pathlib import Path

import pytest

from app.mcp.tools.calendar import SHOW_DESCRIPTION
from tests_mcp.conftest import PUBLIC_URL

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "build_plugin", ROOT / "scripts/mcp/build_plugin.py"
)
build_plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_plugin)


def _docs(**changed):
    values = {**build_plugin.CHECK_VALUES, **changed}
    plugin = json.loads(
        build_plugin.render(
            (build_plugin.PLUGIN_DIR / "plugin.template.json").read_text(), values
        )
    )
    mcp = json.loads(
        build_plugin.render(
            (build_plugin.PLUGIN_DIR / "mcp.template.json").read_text(), values
        )
    )
    return plugin, mcp


def _auth(package):
    server = package["mcpServers"]["mita-finance"]
    return server["extensions"]["com.openai"]["auth"]


def test_package_is_valid():
    assert build_plugin.main(["--check"]) == 0


def test_listing_states_mita_cannot_move_money():
    plugin, _ = _docs()
    listing = plugin["extensions"]["com.openai"]["interface"]["longDescription"]
    assert (
        "MITA cannot initiate, execute or facilitate payments, money transfers or trades"
        in listing
    )


async def test_the_package_names_the_sign_in_addresses_the_service_publishes(mcp):
    """The portal reads the server's authentication from mcp.json. For DCR it
    requires the three addresses "even if your provider publishes discovery
    metadata" and refuses the ZIP without them (``mcp_auth_incomplete``;
    developers.openai.com/plugins/deploy/submission, "Configure authentication
    for submission"). Until 2.13.0 the package named only the mode. They are
    compared with what MITA's authorization server itself publishes."""
    async with mcp.http() as http:
        published = (await http.get("/.well-known/oauth-authorization-server")).json()
    _, package = _docs(MCP_PUBLIC_URL=PUBLIC_URL)
    assert package["mcpServers"]["mita-finance"]["url"] == f"{PUBLIC_URL}/mcp"
    assert _auth(package) == {
        "type": "oauth",
        "authorizationUrl": published["authorization_endpoint"],
        "tokenUrl": published["token_endpoint"],
        "registrationUrl": published["registration_endpoint"],
        "client": {"mode": "dcr"},
    }


def test_listing_makes_no_promise_about_the_unreleased_app():
    """mitafinance.com says the MITA app is "Coming soon": the listing, the
    onboarding skill and the tool descriptions must not promise ChatGPT users
    their records "in the MITA app". Change this when the app is in the stores."""
    from app.mcp.tools.transactions import ADD_DESCRIPTION

    plugin, _ = _docs()
    ui = plugin["extensions"]["com.openai"]["interface"]
    skill = (build_plugin.PLUGIN_DIR / "skills/setup/SKILL.md").read_text()
    for where, text in (
        ("longDescription", ui["longDescription"]),
        (
            "release_notes",
            plugin["extensions"]["com.openai"]["publication"]["release_notes"],
        ),
        ("setup skill", skill),
        ("add_transaction", ADD_DESCRIPTION),
    ):
        assert "MITA app" not in text.replace("\n", " "), where


def test_review_cases_cover_the_ui_component():
    """The calendar is the only UI component; review checks UI errors, so a
    positive case exercises it with the calendar starter prompt."""
    plugin, _ = _docs()
    positive = plugin["extensions"]["com.openai"]["review"]["test_cases"]["positive"]
    calendar = [
        c for c in positive if c["tools_triggered"] == "show_financial_calendar"
    ]
    assert len(calendar) == 1
    prompts = plugin["extensions"]["com.openai"]["interface"]["defaultPrompt"]
    assert calendar[0]["prompt"] in prompts


def test_release_notes_describe_the_package_version():
    """OpenAI: release notes summarize the package version being submitted."""
    plugin, _ = _docs()
    notes = plugin["extensions"]["com.openai"]["publication"]["release_notes"]
    assert notes.startswith(plugin["version"] + " ")
    # A summary, not a manual: 692 words had grown there by 2.13.1.
    assert len(notes.split()) <= 250
    page = ROOT / "docs/chatgpt-app/review/release-notes.md"
    quoted = "\n".join(("> " + line).rstrip() for line in notes.split("\n"))
    assert quoted in page.read_text(), "copy the text into release-notes.md"


def test_test_cases_reference_only_published_tools():
    from app.mcp.tools import PUBLISHED_TOOLS

    assert build_plugin.published_tools() == list(PUBLISHED_TOOLS)


@pytest.mark.parametrize(
    "mutate,message",
    [
        (
            lambda p, m: p["extensions"]["com.openai"]["review"]["test_cases"][
                "positive"
            ].pop(),
            "exactly 5",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["review"]["test_cases"][
                "negative"
            ].pop(),
            "exactly 5",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["interface"].update(
                displayName="x" * 31
            ),
            "displayName",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["interface"].update(
                shortDescription="y" * 31
            ),
            "shortDescription",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"].update(apps="./.app.json"),
            "cannot currently be submitted",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["review"]["test_cases"][
                "positive"
            ][0].update(tools_triggered="transfer_money"),
            "unknown tool",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["review"].update(commerce=True),
            "commerce",
        ),
        (
            lambda p, m: m["mcpServers"]["mita-finance"].update(
                url="http://mcp.example.invalid/mcp"
            ),
            "streamable-http",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["interface"].update(
                defaultPrompt=["a", "b", "c", "d"]
            ),
            "at most 3 starter prompts",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["interface"].update(
                defaultPrompt=["Record an expense.", "record an expense."]
            ),
            "unique",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["interface"].update(
                defaultPrompt=["@MITA how am I doing?"]
            ),
            "@mention",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"].update(
                onboardingSkill="./skills/missing/SKILL.md"
            ),
            "onboardingSkill",
        ),
        # The fields outside the listing (developers.openai.com, 2026-12-22).
        (lambda p, m: p.update(keywords=["budget"] * 26), "at most 25 keywords"),
        (lambda p, m: p["author"].update(name="n" * 121), "author.name"),
        (lambda p, m: p["author"].update(email=""), "author.email"),
        (
            lambda p, m: p.update(homepage="https://u:p@www.example.invalid"),
            "homepage",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["interface"].update(
                supportURL="https://u:p@www.example.invalid/support"
            ),
            "supportURL",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["publication"].update(
                release_notes="2.13.1 \u200b hidden"
            ),
            "does not support",
        ),
        # Current submission rules (developers.openai.com, 2026-10-27).
        (lambda p, m: p.update(description="d" * 1025), "1..1024"),
        (
            lambda p, m: p["extensions"]["com.openai"]["interface"].update(
                category="Budgeting"
            ),
            "category",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["interface"].update(
                brandColor="#FFF0F0"
            ),
            "contrast",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["interface"].update(
                brandColorDark="#303030"
            ),
            "contrast",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["interface"].update(
                shortDescription="Budget,\nexpenses"
            ),
            "single line",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["interface"].update(
                defaultPrompt=["Record an expense.", "Record  an expense."]
            ),
            "unique",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["publication"].update(
                release_notes=" "
            ),
            "release_notes",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["review"].pop(
                "demo_recording_url"
            ),
            "demo_recording_url",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["review"].update(
                test_credentials={"username": "x"}
            ),
            "test_credentials",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["review"]["test_cases"][
                "negative"
            ][0].pop("expected_behavior"),
            "negative case missing expected_behavior",
        ),
        (
            lambda p, m: p["extensions"]["com.openai"]["interface"].update(
                screenshots=["./assets/icon.svg"]
            ),
            "one per starter prompt",
        ),
        (
            lambda p, m: m["mcpServers"]["mita-finance"].pop("extensions"),
            "auth",
        ),
        (
            lambda p, m: m["mcpServers"]["mita-finance"]["extensions"]["com.openai"][
                "auth"
            ].update(type="none"),
            "oauth",
        ),
        (
            lambda p, m: m["mcpServers"]["mita-finance"]["extensions"]["com.openai"][
                "auth"
            ]["client"].update(clientId="mita"),
            "no client id",
        ),
        (
            lambda p, m: m["mcpServers"]["mita-finance"].update(
                headers={"Authorization": "Bearer x"}
            ),
            "headers",
        ),
        (lambda p, m: _auth(m).pop("authorizationUrl"), "authorizationUrl"),
        (lambda p, m: _auth(m).pop("tokenUrl"), "tokenUrl"),
        (lambda p, m: _auth(m).pop("registrationUrl"), "registrationUrl"),
        (
            lambda p, m: _auth(m).update(tokenUrl="http://mcp.example.invalid/token"),
            "tokenUrl",
        ),
        (
            lambda p, m: _auth(m).update(tokenUrl="https://elsewhere.invalid/token"),
            "tokenUrl",
        ),
        (
            lambda p, m: _auth(m).update(
                registrationUrl="https://u:p@mcp.example.invalid/register"
            ),
            "registrationUrl",
        ),
    ],
)
def test_validator_rejects(mutate, message):
    plugin, mcp = _docs()
    plugin, mcp = copy.deepcopy(plugin), copy.deepcopy(mcp)
    mutate(plugin, mcp)
    with pytest.raises(build_plugin.PluginError, match=message):
        build_plugin.validate(plugin, mcp, build_plugin.published_tools())


def test_release_refuses_placeholders_and_unowned_domain(monkeypatch):
    for key in build_plugin.PLACEHOLDERS:
        monkeypatch.setenv(key, build_plugin.CHECK_VALUES[key])
    with pytest.raises(build_plugin.PluginError, match="cannot be submitted"):
        build_plugin.release_values()
    monkeypatch.setenv("MCP_PUBLIC_URL", "https://mcp.mita.finance")
    with pytest.raises(build_plugin.PluginError, match="mita.finance"):
        build_plugin.release_values()


def test_onboarding_skill_is_declared_valid_and_shipped(tmp_path, monkeypatch):
    plugin, _ = _docs()
    ext = plugin["extensions"]["com.openai"]
    assert ext["onboardingSkill"] == "./skills/setup/SKILL.md"
    meta = build_plugin.skill_frontmatter(
        build_plugin.PLUGIN_DIR / "skills/setup/SKILL.md"
    )
    assert meta["name"] == "setup"
    assert "get_setup_status" in meta["description"]
    monkeypatch.setattr(build_plugin, "DIST", tmp_path)
    target = build_plugin.build(build_plugin.CHECK_VALUES, write_zip=True)
    import zipfile

    names = zipfile.ZipFile(target).namelist()
    assert "skills/setup/SKILL.md" in names and "plugin.json" in names


def test_the_icons_are_the_master_logomark():
    """The listing's four icons carry the mark of MITA's Figma Brand
    Guidelines, the vectors the sign-in page uses — until 2.13.0 they were
    four rounded squares drawn by hand (brand rule: master files only)."""
    from app.mcp.auth import pages

    path = r'<path fill="(#[0-9A-F]{6})" d="([^"]+)"/>'
    master = re.findall(path, pages._MARK_PATHS)
    assert len(master) == 4
    for name, ground in (
        ("icon.svg", "#FFF9F0"),
        ("logo.svg", "#FFF9F0"),
        ("icon-dark.svg", "#193C57"),
        ("logo-dark.svg", "#193C57"),
    ):
        svg = (ROOT / "plugin" / "mita" / "assets" / name).read_text()
        assert re.findall(path, svg) == master, name
        assert re.findall(r'<rect [^>]*fill="([^"]+)"', svg) == [ground], name


def test_skill_names_only_published_tools():
    import re

    from app.mcp.tools import PUBLISHED_TOOLS

    text = (build_plugin.PLUGIN_DIR / "skills/setup/SKILL.md").read_text()
    named = set(re.findall(r"`([a-z_]+)`", text)) - {
        "known",
        "missing_fields",
        "draft_token",
        "insufficient_data",
        "category_label",  # a result field
        "ask_about_obligations",  # a suggested_next_step value
        "budget_lines",  # an argument of preview_monthly_budget
        "replaces",  # a field of a budget line
        "set_by_you",  # a source value in its result
        "budget_line",  # an argument of add_transaction
        "describe_spending",  # a suggested_next_step value
        "spending_patterns",  # an argument of preview_monthly_budget
        "not_applicable",  # a spending pattern kind
        "next_purchases",  # a field of save_spending_patterns' result
        "plans_to_review",  # a field of save_spending_patterns' result
        "spending_type",  # a field of a preview line
        "per_day",  # a field of a preview line
        "per_day_rounded",  # a field of a preview line
        "income_shortfall",  # a field of every answer that says what is left
        "left_to_spend",  # the figure of money left in those answers
        "obligation_ref",  # an argument of add_transaction / update_transaction
        "us_state",  # an argument of update_financial_profile (2.12)
        # 2.8 personalized onboarding
        "spending",  # a field of get_setup_status
        "established",  # an onboarding.stage value
        "country",  # an argument of update_financial_profile
        "minimum_monthly_income",  # an argument of update_financial_profile
        "setup_answers",  # an argument of update_financial_profile
        "none",  # a setup answer
        "described",  # a setup answer
        "skipped",  # a setup answer
        "personalization",  # a field of preview_monthly_budget's result
        "personalized",  # a personalization level
        "preliminary",  # a personalization level
        "not_included",  # a field of preview_monthly_budget's result
        "described_not_budgeted",  # a field of preview_monthly_budget's result (2.13.2)
        "notes",  # a field of save_spending_patterns' result (2.13.2)
        "variable_income",  # a field of preview_monthly_budget's result
        "calculated_by_mita",  # a source value
        "mita_suggested",  # a line_status value
        "recorded_average",  # a field of a preview line (2.8 M4)
        "regional_comparison",  # a field of a preview line (2.8 M4)
        "recommendation",  # a field of a preview line (2.9)
        "verified_local_prices",  # a field of the preview's recommendations
        # 2.11 economic personalization
        "income_position",  # a field of preview_monthly_budget's result
        "amount_basis",  # a field of a preview line
        "not_classified",  # an income_position status
        # final release sprint (2026-12-09)
        "suggestions",  # a field of get_calendar_month's result
        "reminders",  # a field of get_calendar_month's result
        "left_per_day",  # a field of a calendar line (an average)
        "average_per_day",  # a field of the calendar's summary (an average)
        "flexible_per_day",  # a field of the calendar's summary (an average)
        # owner brief 2026-12-20, §1-§2
        "say",  # a field of get_spending_now's result
        "today_summary",  # a field of get_calendar_month's result
        "include_averages",  # an argument of get_calendar_month / the preview
        "planned_per_day",  # a field of a calendar line (analytics only)
        "preliminary_confirmed",  # an argument of save_monthly_budget
        "open_topics",  # a field of the preview's personalization
        "save_needs_choice",  # a field of the preview's personalization
        # owner brief 2026-12-22, §2-§3
        "changes",  # a field of preview_monthly_budget's result (amounts)
        "schedule_changes",  # a field of preview_monthly_budget's result
        "summary",  # a field of each of the preview's schedule_changes
        "carried_over",  # a field of preview_monthly_budget's result
        "question",  # a field of the preview's carried_over
        "remove_lines",  # an argument of the preview and the save
        # design review 2026-12-25 (2.14.0)
        "available",  # a budget's one amount, in every answer that has budgets
        "remaining",  # the plan minus the spending of a budget, not the above
        "used_elsewhere_say",  # why the budgets have less, once
        "average_from_today",  # what is left ÷ the days left, today included
        "counts_on_label",  # a field of a recorded expense
    }
    assert named and named <= set(PUBLISHED_TOOLS), named - set(PUBLISHED_TOOLS)


def test_starter_prompts_are_the_planned_three():
    """Set up, spend, see. OpenAI allows three starter prompts (submission
    page, re-read 2026-12-09). The calendar replaced "How am I doing
    financially this month?" (owner, 2026-10-25); the final release sprint
    (owner brief 2026-12-09) asks for MITA's spending opportunities to be
    discoverable from the first contact, so "What can I spend this weekend?"
    takes the second place — recording an expense is in the onboarding
    skill's first message and the cheat sheet."""
    plugin, _ = _docs()
    assert plugin["extensions"]["com.openai"]["interface"]["defaultPrompt"] == [
        "Build my monthly budget.",
        "What can I spend this weekend?",
        "Show my financial calendar for this month.",
    ]
    golden = json.loads((ROOT / "tests_mcp" / "golden_prompts.json").read_text())
    weekend = next(
        g for g in golden["prompts"] if g["prompt"] == "What can I spend this weekend?"
    )
    assert weekend["expected_tools"] == ["get_calendar_month"]


def test_the_calendar_starter_prompt_opens_the_interactive_calendar():
    """The starter prompt is a golden prompt routed to the render tool, whose
    description names the request, so ChatGPT shows the calendar component
    rather than a text table."""
    plugin, _ = _docs()
    prompt = plugin["extensions"]["com.openai"]["interface"]["defaultPrompt"][2]
    golden = json.loads((ROOT / "tests_mcp" / "golden_prompts.json").read_text())[
        "prompts"
    ]
    entry = next(g for g in golden if g["prompt"] == prompt)
    assert entry["expected_tools"] == ["show_financial_calendar"]
    assert entry["description_mentions"] in SHOW_DESCRIPTION


def test_listing_advertises_no_pricing_or_premium():
    plugin, _ = _docs()
    ui = plugin["extensions"]["com.openai"]["interface"]
    listing = " ".join(
        [ui["displayName"], ui["shortDescription"], ui["longDescription"]]
        + ui["capabilities"]
        + ui["defaultPrompt"]
        + [plugin["description"]]
    ).lower()
    for word in (
        "free",
        "price",
        "pricing",
        "trial",
        "premium",
        "discount",
        "upgrade",
        "$",
    ):
        assert word not in listing, word

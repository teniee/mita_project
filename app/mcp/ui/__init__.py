"""MITA's UI components for ChatGPT (MCP Apps, ``io.modelcontextprotocol/ui``).

One component: the financial calendar (``financial_calendar.html``), a single
HTML document with its own CSS and script, rendered by the host in a
sandboxed iframe. Rules (docs/chatgpt-app/financial-calendar.md):

* **It loads nothing and connects nowhere.** The resource declares an empty
  CSP allowlist, so the host's restrictive default applies (no network, no
  third-party assets). Data reaches it only from tool results the host
  delivers, and it asks for more only by calling MITA's own read tools
  through the host (``tools/call``).
* **It writes nothing.** The component calls read tools only; there is no
  write tool it can reach and no form that submits anywhere.
* **Untrusted input.** Every value from a tool result is set as text, never
  parsed as HTML.
* **The URI is the cache key.** Bump the ``-vN`` suffix for a breaking change
  to the component, so no host serves a stale template to new tool results.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

from mcp.server.apps import APP_MIME_TYPE, Apps
from mcp.server.mcpserver.resources import TextResource

from app.mcp.config import McpSettings

# v2 (2026-11-03): the redesigned calendar — a new cache key, so ChatGPT
# fetches it instead of a template it cached for v1. v3 (2.7.0): bills paid
# by link, planned purchases, flexible budgets. v4 (2.10.0, 2026-11-11): a
# flexible budget is on no date — the category filter, the image and the
# date's detail no longer draw its stored daily share (v3 drew €3.33 on every
# date of a €100 monthly limit); reads the version 2 month payload only. v5
# (2.11.0, 2026-11-13): the average left per day back on today and the dates
# ahead as a labelled layer of its own (never an amount a date holds, never
# called a recommendation), a switch to hide it, cents kept on a phone (€1.50
# was drawn as "2"). v6 (2.11 economic personalization, owner brief
# 2026-12-01, after the model's independent reviews): MITA's suggestions — a
# mark on each date with one, the date's suggestions line by line in its
# detail, the budgets with no date folded with their question; reads the
# version 3 month payload only. v7 (final release sprint, owner brief
# 2026-12-09): the money available first, then today's suggestions, the bills
# coming up and the calendar; the daily average OFF by default (an optional
# reference, never the default view of a date); the method folded under "How
# is this worked out?"; every date of the inline card can be picked and shows
# its day at once; the day's detail lists what is left in each budget. The
# same version 3 payload — a new cache key so no host keeps v6's defaults.
# v8 (2.12, owner brief 2026-12-18, §8): the periods MITA proposes for a
# budget with no known days, or the user's own (get_calendar_month.windows) —
# in today's box with "until" dates, a bar on each period's first date, the
# date's detail and a "Periods" list under the calendar; never a date's
# amount, a total or in the image. The same version 3 payload (windows is an
# additive field a v7 component ignores) — a new cache key so hosts fetch it.
CALENDAR_URI = "ui://mita/financial-calendar-v8.html"
# URIs an earlier MITA served (v5 from 2026-11-16, v7 from 2026-12-10 on
# staging) and a host may still hold in a tool definition it has not
# refreshed: they serve the CURRENT component, which reads the same version 3
# payload every tool call returns now. OpenAI (Remote MCP server review
# requirements, "Other changes"): keep each published UI resource URI working
# while an updated tool definition is not yet live — a host keeps the old one
# until its checks pass. Owner brief 2026-12-19, §4 ("stale cache").
LEGACY_CALENDAR_URIS = (
    "ui://mita/financial-calendar-v7.html",
    "ui://mita/financial-calendar-v5.html",
)
CALENDAR_FILE = Path(__file__).with_name("financial_calendar.html")
DISPLAY_MODES = ("inline", "fullscreen")

# ChatGPT reads this when the component loads, so it does not narrate what is
# already on screen.
CALENDAR_DESCRIPTION = (
    "MITA's financial calendar for one month of the signed-in user's own account is "
    "on screen: first the money left to spend this month (after bills not paid yet "
    "and savings), then today's suggestions — how much of a budget could go on "
    "today, from the days the user named or their own records — and the bills "
    "coming up, then the month: on each date what was recorded and what is "
    "scheduled (planned purchases, saved bills due), and a mark on each date with "
    "MITA's suggestions, listed in the date's detail (suggestions, never purchases "
    "or limits) with what is left in each budget. A budget with no days the "
    "user named shows the periods MITA suggests for it, or the user's own, with "
    "what is left in each and the date it has to last until (a share of one "
    "budget in time, never a daily amount); budgets with no date yet are "
    "listed with the question that would date them. The daily average (an "
    "arithmetic average of what is left, never a recommendation) is off unless "
    "the user turns it on. The user can pick a date, filter by category, change "
    "month and save an image. Do not repeat every figure; answer the user's "
    "questions with MITA's tools."
)


@lru_cache(maxsize=1)
def calendar_html() -> str:
    return CALENDAR_FILE.read_text(encoding="utf-8")


def calendar_resource_meta(settings: McpSettings) -> Dict[str, Any]:
    ui: Dict[str, Any] = {
        "prefersBorder": True,
        # Declared empty on purpose: no fetch/XHR and no external asset.
        "csp": {"connectDomains": [], "resourceDomains": []},
    }
    if settings.widget_domain:
        ui["domain"] = settings.widget_domain
    return {
        "ui": ui,
        "openai/ui": {"availableDisplayModes": list(DISPLAY_MODES)},
        "openai/widgetDescription": CALENDAR_DESCRIPTION,
    }


def apps_extension(settings: McpSettings) -> Apps:
    """The MCP Apps extension with MITA's component templates; passed to the
    server at construction, which also advertises the extension."""
    apps = Apps()
    apps.add_resource(
        TextResource(
            uri=CALENDAR_URI,
            name="mita-financial-calendar",
            title="MITA financial calendar",
            description=CALENDAR_DESCRIPTION,
            mime_type=APP_MIME_TYPE,
            meta=calendar_resource_meta(settings),
            text=calendar_html(),
        )
    )
    for uri in LEGACY_CALENDAR_URIS:
        # the same component under an older address (no tool points at it)
        apps.add_resource(
            TextResource(
                uri=uri,
                name="mita-financial-calendar-" + uri.rsplit("-", 1)[1][:-5],
                title="MITA financial calendar (earlier address)",
                description=CALENDAR_DESCRIPTION,
                mime_type=APP_MIME_TYPE,
                meta=calendar_resource_meta(settings),
                text=calendar_html(),
            )
        )
    return apps


def render_tool_meta(**extra: Any) -> Dict[str, Any]:
    """``_meta`` keys that bind a render tool to the calendar component: the
    MCP Apps field and ChatGPT's compatibility alias for older clients."""
    return {
        "ui": {"resourceUri": CALENDAR_URI},
        "openai/outputTemplate": CALENDAR_URI,
        **extra,
    }


def component_callable_meta(**extra: Any) -> Dict[str, Any]:
    """``_meta`` for a data tool the component may call through the host
    (visible to both the model and the component; ChatGPT's legacy flag too)."""
    return {
        "ui": {"visibility": ["model", "app"]},
        "openai/widgetAccessible": True,
        **extra,
    }

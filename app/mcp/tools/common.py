"""Shared tool metadata."""

from __future__ import annotations

from typing import Any, Dict, Optional

from mcp_types import ToolAnnotations
from sqlalchemy.orm import Session

from app.mcp.queries import plan as plan_queries
from app.mcp.queries.periods import UserContext
from app.mcp.schemas import IncomeShortfallOut
from app.mcp.serializers import income_shortfall_out

# Stated on every tool: a fact about MITA, not an instruction about any other
# service (OpenAI forbids metadata that steers the model elsewhere).
NO_MONEY_MOVEMENT = (
    "MITA cannot initiate, execute or facilitate payments or money transfers."
)

READ_ONLY_DISCLAIMER = (
    "Read-only: this tool cannot create, change or delete anything, and MITA cannot "
    "initiate, execute or facilitate payments or money transfers."
)


# The one rule of every answer that says what is left (owner decision
# 2026-12-23): a budget the income does not cover is never shown as one that
# works.
SHORTFALL_FIRST = (
    "When income_shortfall is not null, the month's budget asks for more than "
    "the monthly income: say its sentence first and offer to review the "
    "budget; never present that budget as one that works. "
)


def month_shortfall(db: Session, ctx: UserContext) -> Optional[IncomeShortfallOut]:
    """What this month's saved budget lacks as things are now: said with every
    change of an income, a payment or a goal, and when a chat begins."""
    year, month = ctx.today.year, ctx.today.month
    found = plan_queries.month_forecast(db, ctx, year, month)
    return income_shortfall_out(ctx, found.result, year, month)


def read_only_annotations(title: str) -> ToolAnnotations:
    """Reads (or computes from) the signed-in user's own MITA data, nothing else."""
    return ToolAnnotations(
        title=title,
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    )


def write_annotations(
    title: str, *, destructive: bool, idempotent: bool
) -> ToolAnnotations:
    """Changes the signed-in user's own MITA data, nothing outside it.

    ``destructive``: the tool may delete or overwrite data the user already has,
    or send something that cannot be taken back (OpenAI: the host then asks for
    explicit approval). ``idempotent``: calling
    it again with the same arguments has no further effect — for create tools
    that is only true because the arguments include an idempotency key.
    """
    return ToolAnnotations(
        title=title,
        read_only_hint=False,
        destructive_hint=destructive,
        idempotent_hint=idempotent,
        open_world_hint=False,
    )


def tool_meta(scope: str, invoking: str, invoked: str, **extra: Any) -> Dict[str, Any]:
    return {
        "securitySchemes": [{"type": "oauth2", "scopes": [scope]}],
        "openai/toolInvocation/invoking": invoking,
        "openai/toolInvocation/invoked": invoked,
        **extra,
    }

"""Saving a reviewed monthly budget: exactly the previewed plan, or nothing.

``save_monthly_budget`` carries only a token naming the month, the digest of
the reviewed draft and — when the user set their own budget lines (F-11) —
those lines, encrypted. Under the per-user ledger lock the draft is rebuilt
from the same database facts and the same lines; if its digest differs
(income, savings target, obligations or the saved lines changed, or the
engine changed) nothing is written and the user must preview again. Otherwise
``monthly_plan_service.replace_month_plan`` makes it the month's base plan
(goal reservations kept, spend and redistribution re-derived from the ledger),
each line's kind is stamped on its rows, ``mcp_budget_lines`` records which
of MITA's lines each user line replaces and ``spending_patterns`` keeps the
patterns the preview asked for, in the caller's transaction. A line for this
month only keeps its pattern in the month's plan, never as a monthly habit.
What a line's amount is — the user's limit, or what the month's purchases cost
— stays with the plan too, for the month after it (``counted_purchases``).
"""

from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.db.models import DailyPlan, McpBudgetLine, User
from app.mcp.crypto import DataKeys
from app.mcp.errors import ValidationError
from app.mcp.queries import budget_draft, budget_lines, personalization
from app.mcp.queries import plan as plan_queries
from app.mcp.queries.periods import UserContext
from app.services.core.engine.counted_purchases import AMOUNT_KEY, counted_mark
from app.services.core.engine.expense_tracker import lock_user_ledger
from app.services.core.engine.realtime_rebalancer import REALTIME_ADJUSTMENT_KEY
from app.services.core.engine.spending_schedule import (
    ONLY_THIS_MONTH_KEY,
    SCHEDULE_SINCE_KEY,
    pattern_json,
)
from app.services.expense_lines import freeze_rules, month_rules, snapshot_legacy_rules
from app.services.financial_features import enabled
from app.services.monthly_plan_service import month_bounds, replace_month_plan
from app.services.spending_patterns import forget_pattern, save_pattern, stored_patterns

INVALID_DRAFT = (
    "This budget preview cannot be used for this account (it was changed, copied "
    "incompletely or belongs to another preview). Preview the budget again."
)
EXPIRED_DRAFT = "This budget preview has expired. Preview the budget again."
CHANGED_DRAFT = (
    "The user's income, savings target, recurring obligations or budget lines "
    "changed since the preview, so it no longer matches what MITA would save. "
    "Preview again and let the user review the new figures."
)


@dataclass(frozen=True)
class SaveOutcome:
    status: str  # saved | replaced | already_saved
    draft: budget_draft.BudgetDraft
    # True when expenses already recorded this month overspent a day of the new
    # plan and the rebuild's automatic redistribution moved money between
    # categories (the base plan is still exactly the draft).
    redistributed: bool = False


def verified_draft(
    db: Session, ctx: UserContext, keys: DataKeys, token: str, now: datetime
) -> budget_draft.BudgetDraft:
    claims = keys.open_budget_draft(ctx.user_id, token)
    if claims is None:
        raise ValidationError(INVALID_DRAFT)
    if claims.expires_at < int(now.astimezone(timezone.utc).timestamp()):
        raise ValidationError(EXPIRED_DRAFT)
    year, month = budget_draft.target_month(
        ctx, f"{claims.year:04d}-{claims.month:02d}"
    )
    lock_user_ledger(db, ctx.user_id)  # nothing moves under us from here on
    draft = budget_draft.build_draft(
        db, ctx, year, month, budget_draft.DraftRequest.from_claims(claims)
    )
    if not hmac.compare_digest(draft.digest[:16], claims.digest):
        raise ValidationError(CHANGED_DRAFT)
    return draft


def save(
    db: Session,
    ctx: UserContext,
    draft: budget_draft.BudgetDraft,
    now: Optional[datetime] = None,
) -> SaveOutcome:
    """Write the draft as the month's base plan, with the spending patterns
    the preview asked for. Does not commit."""
    now = now or datetime.now(timezone.utc)
    if draft.evidence_first and not draft.allocation.allocations:
        raise ValidationError(
            "There is nothing to save yet. Ask for one monthly amount and preview again."
        )
    if draft.moves and not draft.request.apply_existing:
        raise ValidationError(
            "Existing purchases would move. Confirm those changes and preview with apply_existing=true before saving."
        )
    first = date(draft.year, draft.month, 1)
    active = enabled("MONTH_RULES", ctx)
    if active:
        snapshot_legacy_rules(db, ctx.user_id)
    frozen = month_rules(db, ctx.user_id, first)
    if not active and any(takes is not None for _, takes in frozen.values()):
        raise ValidationError(
            "This month uses separate rules. Editing the plan is paused until those rules are enabled again."
        )
    for key in draft.request.remove:
        _take_out(db, ctx, key, now)
    view = plan_queries.month_plan(db, ctx, draft.year, draft.month)
    current = view.base
    stored = budget_lines.stored_lines(db, ctx) if draft.user_lines else {}
    lines_saved = all(
        stored.get(key) == draft.replaces.get(key, ()) for key in draft.user_lines
    )
    saved_patterns = stored_patterns(db, ctx.user_id)
    # a line for this month only keeps its pattern in the month's plan
    habits = [(k, p) for k, p in draft.request.patterns if k not in draft.once]
    patterns_saved = all(saved_patterns.get(line) == p for line, p in habits)
    if (
        current == draft.calendar_entries()
        and lines_saved
        and (
            not active
            or all(
                frozen.get(k) == (draft.replaces.get(k, ()), draft.counts.get(k))
                for k in draft.user_lines
            )
        )
        and patterns_saved
        and view.kinds == draft.line_kinds
        and all(
            view.amounts.get(line) == own.mark
            for line, own in draft.own_amounts.items()
        )
        and dict(view.once) == draft.once
        and not any(line in saved_patterns for line in draft.once)
    ):
        return SaveOutcome("already_saved", draft)
    # Which of MITA's lines each user line replaces, BEFORE the month is
    # rebuilt: the rebuild counts an expense recorded under such a line's
    # category (fuel as ``gas``) on the user's line (``expense_lines``, F-2).
    for key in draft.user_lines:
        replaces = list(draft.replaces.get(key, ()))
        row = db.get(McpBudgetLine, (ctx.user_id, key))
        if row is None:
            db.add(
                McpBudgetLine(
                    user_id=ctx.user_id,
                    line_key=key,
                    replaces=replaces,
                    created_at=now,
                    updated_at=now,
                )
            )
        elif list(row.replaces or []) != replaces:
            row.replaces = replaces
            row.updated_at = now
    if active:
        freeze_rules(
            db, ctx.user_id, first, draft.user_lines, draft.replaces, draft.counts
        )
    db.flush()
    replace_month_plan(
        db,
        ctx.user_id,
        draft.year,
        draft.month,
        draft.calendar_map,
        line_kinds=draft.line_kinds,
        # the user's local day: MITA's proposed periods start then (2.12)
        saved_on=ctx.today,
        line_metadata=_line_metadata(draft),
    )
    for line, pattern in habits:
        save_pattern(db, ctx.user_id, line, pattern, now)
    for line in draft.once:
        forget_pattern(db, ctx.user_id, line)
    user = db.get(User, ctx.user_id)
    if not user.has_onboarded:
        # The app's onboarding sets this once income and a plan are saved; a
        # budget saved in ChatGPT is the same milestone (the app then opens on
        # the dashboard instead of re-running onboarding over this plan).
        user.has_onboarded = True
    return SaveOutcome(
        "replaced" if current else "saved",
        draft,
        redistributed=_has_realtime_adjustment(db, ctx, draft.year, draft.month),
    )


def _take_out(db: Session, ctx: UserContext, key: str, now: datetime) -> None:
    """The user took one of their own lines out. Its row says when, so what
    they said of it earlier is not asked about again (``queries/described``);
    a line that was only described, never given an amount, is forgotten."""
    row = db.get(McpBudgetLine, (ctx.user_id, key))
    if row is None:
        forget_pattern(db, ctx.user_id, key)
    else:
        row.updated_at = now


def _line_metadata(draft: budget_draft.BudgetDraft):
    """What the plan's rows keep of a line beyond its kind."""
    stamps = {
        line: {SCHEDULE_SINCE_KEY: since.isoformat()}
        for line, since in draft.schedule_since.items()
    }
    for line, pattern in draft.once.items():
        stamps.setdefault(line, {})[ONLY_THIS_MONTH_KEY] = pattern_json(pattern)
    marks = {line: own.mark for line, own in draft.own_amounts.items()}
    if draft.evidence is not None:
        # a line of MITA's own with a price and days: fitted to the money
        # left, the plan has what MITA put there
        marks.update(
            (line, counted_mark(draft.allocation.allocations[line]))
            for line, evidence in draft.evidence.lines.items()
            if evidence.basis == personalization.BASIS_PATTERN
            and line in draft.allocation.discretionary
        )
    for line, mark in marks.items():
        if mark is not None:
            stamps.setdefault(line, {})[AMOUNT_KEY] = mark.json()
    return stamps


def _has_realtime_adjustment(
    db: Session, ctx: UserContext, year: int, month: int
) -> bool:
    start, end = month_bounds(year, month)
    markers = (
        db.query(DailyPlan.plan_json)
        .filter(
            DailyPlan.user_id == ctx.user_id,
            DailyPlan.date >= start,
            DailyPlan.date < end,
            DailyPlan.goal_id.is_(None),
        )
        .all()
    )
    for (plan_json,) in markers:
        if isinstance(plan_json, dict) and str(
            plan_json.get(REALTIME_ADJUSTMENT_KEY, "0")
        ) not in ("0", "0.00"):
            return True
    return False

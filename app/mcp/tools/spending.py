"""How the user spends: saving what they say about each budget line.

Conversational onboarding (docs/chatgpt-app/behavioral-budget.md): ChatGPT
asks short questions — by voice or text — and MITA stores the answers as
validated patterns (``spending_patterns``), so a later conversation never
asks again. Saving a pattern never changes a saved plan: like a new income,
it applies when the user previews a month and saves it (``plans_to_review``
names the months that still use the earlier way, or have no budget for a line
described here). What MITA cannot budget without one more answer is asked
right away (2.13.2, ``queries/described``).
"""

from __future__ import annotations

from typing import Annotated, Dict, List

from mcp.server.mcpserver import Context, MCPServer
from mcp_types import CallToolResult
from pydantic import Field

from app.mcp import analytics
from app.mcp.auth.scopes import FINANCE_WRITE
from app.mcp.categories import label as category_label
from app.mcp.errors import ValidationError
from app.mcp.queries import described, personalization
from app.mcp.queries.budget_draft import own_line_of
from app.mcp.queries.spending import (
    count_question,
    day_question,
    next_purchases,
    not_in_plan,
    own_lines_replace,
    resolve_pattern_line,
)
from app.mcp.runtime import McpRuntime
from app.mcp.schemas import SpendingPatternSavedOut, SpendingPatternsOut
from app.mcp.serializers import optional_money
from app.mcp.tools.common import NO_MONEY_MOVEMENT, tool_meta, write_annotations
from app.mcp.tools.inputs import SpendingPatternIn
from app.services.core.engine.spending_schedule import (
    KIND_NOT_APPLICABLE,
    KIND_PLANNED,
    PatternError,
    dates_are_stated,
    describe,
    line_kinds_of,
    one_of_several_days,
    only_this_month_of,
)
from app.services.core.engine.user_budget_lines import (
    ENGINE_BUCKETS,
    LINES_WITHOUT_SHARE,
    is_user_line,
)
from app.services.expense_lines import line_map, stored_replacements
from app.services.monthly_plan_service import _month_rows, budget_rows
from app.services.spending_patterns import (
    save_pattern,
    stored_patterns,
    stored_statements,
)

MAX_PATTERNS = 40

DESCRIPTION = (
    "Save how the user buys for their budget lines, as they describe it — by "
    "voice or text — e.g. 'I shop for groceries every Wednesday', 'fuel every "
    "Friday', 'a big shop twice a month', 'coffee and cigarettes whenever', 'I "
    "have no medical insurance', 'I drive, no public transport'. For each line: "
    "planned (on known days: frequency with weekdays, days of the month or a "
    "number a month — said mid-month, ask once whether the number is for the "
    "whole month or still ahead), flexible (no purchase dates: a monthly limit, "
    "never an amount a day) or not_applicable (one of MITA's suggested lines the "
    "user does not "
    "have; MITA leaves it out). A planned or flexible pattern on one of MITA's "
    "lines also records that the user has that spending: once the user has said "
    "what they regularly spend on (update_financial_profile setup_answers "
    "everyday_spending described), only such confirmed lines and the user's own "
    "are budgeted. When one of the user's own lines takes the place of a MITA "
    "line, what they say about it by either name is kept on their own line. "
    "'Once a week, on Saturday or Sunday' is one purchase a week (weekly with "
    "both days); a purchase on each day is weekdays. Send only what the user "
    "said; if the days are "
    "unclear, ask — never guess. MITA keeps it for every future month and "
    "conversation; get_setup_status shows what is known. So a purchase made once "
    "('money for a colleague on the 28th') never goes here: give it in "
    "preview_monthly_budget with its amount, only_this_month and its day. "
    "Overwrites that line's "
    "earlier pattern. It does not change a saved monthly plan: to apply it, "
    "preview the month (preview_monthly_budget) and save it after the user "
    "confirms. Amounts are not set here: the user's own monthly amounts go in "
    "preview_monthly_budget budget_lines. A price with the days makes MITA count "
    "each month's own purchases for one of its lines; a line of the user's own "
    "counts them only when they want that (budget_lines amount_is purchases). "
    + NO_MONEY_MOVEMENT
)


def missing_lines(s, user_ctx, resolved, plans) -> Dict[tuple, List[str]]:
    """``{(year, month): lines}``: what was described here and a saved plan of
    this or next month has no budget for."""
    statements = stored_statements(s, user_ctx.user_id)
    own = {line: statements[line] for line, _p in resolved if is_user_line(line)}
    mita = {line: p for line, p in resolved if line in ENGINE_BUCKETS}
    replacements = stored_replacements(s, user_ctx.user_id)
    found = {}
    for ym, rows in plans.items():
        held = {row.category for row in budget_rows(rows)}
        if not held:
            continue  # no plan saved: a preview says it
        taken = {
            code
            for codes in line_map(held, replacements).replaces.values()
            for code in codes
        }
        lines = not_in_plan(
            s,
            user_ctx,
            own,
            {line: p for line, p in mita.items() if line not in taken},
            held,
            *ym,
        )
        if lines:
            found[ym] = list(lines)
    return found


def amount_questions(s, user_ctx, resolved, held) -> List[str]:
    """What MITA must know before it can budget a line described here: a
    line's own monthly amount, or a price for a line MITA has no figure of
    its own for — unless the user's records give one. And which of them are
    saved payments, whose money this does not change. ``held``: the lines of
    the current month's saved plan."""
    year, month = user_ctx.today.year, user_ctx.today.month
    statements = stored_statements(s, user_ctx.user_id)
    said = {line: statements[line] for line, _p in resolved if is_user_line(line)}
    own = described.own_lines(s, user_ctx, said, held, year, month)
    asking = dict(own.waiting)
    unpriced = {
        line: p
        for line, p in resolved
        if line in LINES_WITHOUT_SHARE
        and (p.kind != KIND_PLANNED or p.typical_amount is None)
    }
    if unpriced:
        history = personalization.line_history(s, user_ctx, ENGINE_BUCKETS, year, month)
        asking.update(
            {line: p for line, p in unpriced.items() if history.average(line) is None}
        )
    questions = [
        item.question(user_ctx.currency)
        for item in described.not_budgeted(asking, held, year, month)
        if item.reason != described.NO_PURCHASE_THIS_MONTH
    ]
    if own.payments:
        questions.append(described.say_payments(own.payments))
    return questions


def register(server: MCPServer, runtime: McpRuntime) -> None:
    @server.tool(
        name="save_spending_patterns",
        title="Save how the user spends",
        description=DESCRIPTION,
        annotations=write_annotations(
            "Save how the user spends", destructive=True, idempotent=True
        ),
        meta=tool_meta(
            FINANCE_WRITE,
            "Saving how you spend…",
            "Saved how you spend",
        ),
    )
    async def save_spending_patterns(
        ctx: Context,
        patterns: Annotated[
            List[SpendingPatternIn],
            Field(
                min_length=1,
                max_length=MAX_PATTERNS,
                description="One item per budget line the user described.",
            ),
        ],
    ) -> Annotated[CallToolResult, SpendingPatternsOut]:
        async def body(session, user_ctx, call):
            def write(s) -> SpendingPatternsOut:
                resolved = []
                seen = set()
                # MITA's name for a line the user's own takes the place of is
                # about their own line (one purchase, one line)
                replaces = own_lines_replace(s, user_ctx)
                year, month = user_ctx.today.year, user_ctx.today.month
                following = (year + 1, 1) if month == 12 else (year, month + 1)
                plans = {
                    ym: [
                        r
                        for r in _month_rows(s, user_ctx.user_id, *ym)
                        if r.goal_id is None
                    ]
                    for ym in ((year, month), following)
                }
                one_month = {
                    line: ym
                    for ym, rows in plans.items()
                    for line in only_this_month_of(rows)
                }
                moved = {}
                for item in patterns:
                    line = resolve_pattern_line(s, user_ctx, item.line)
                    if item.kind != KIND_NOT_APPLICABLE:
                        about = own_line_of(line, replaces)
                        if about != line:
                            moved[about] = line
                            line = about
                    if line in one_month:
                        y, m = one_month[line]
                        raise ValidationError(
                            f"{category_label(line)} is for {y:04d}-{m:02d} only, so "
                            "how it is bought belongs to that month's plan: give it "
                            "in preview_monthly_budget (month and "
                            "spending_patterns), and save after the user confirms.",
                            details={"reason": "only_this_month", "line": line},
                        )
                    if line in seen:
                        raise ValidationError(
                            f"{category_label(line)} is described twice; send one "
                            "pattern per line."
                        )
                    seen.add(line)
                    try:
                        pattern = item.pattern().validated()
                    except PatternError as error:
                        raise ValidationError(
                            f"{category_label(line)}: {error}"
                        ) from None
                    question = count_question(
                        category_label(line),
                        pattern,
                        user_ctx.today.year,
                        user_ctx.today.month,
                    )
                    if question is not None:
                        raise ValidationError(
                            question,
                            details={"reason": "purchases_exceed_days", "line": line},
                        )
                    if (
                        pattern.kind == KIND_NOT_APPLICABLE
                        and line not in ENGINE_BUCKETS
                    ):
                        raise ValidationError(
                            f"{category_label(line)} is not one of MITA's suggested "
                            "lines, so it cannot be marked as not applying. To take "
                            "one of the user's own lines out of a plan, preview it "
                            "with remove_lines."
                        )
                    resolved.append((line, pattern))

                changed = [
                    line
                    for line, pattern in resolved
                    if save_pattern(s, user_ctx.user_id, line, pattern, call.now)
                ]
                s.flush()
                stored = stored_patterns(s, user_ctx.user_id)

                # Saved plans of this and next month laid out another way.
                laid_out = []
                for (y, m), rows in plans.items():
                    budget = budget_rows(rows)  # not spending without a budget
                    kinds = line_kinds_of(budget)
                    lines = {r.category for r in budget}
                    # Any change to a line the plan holds, except a line that
                    # is flexible there and stays flexible.
                    if any(
                        line in lines
                        and not (
                            pattern.kind == "flexible" and kinds.get(line) == "flexible"
                        )
                        for line, pattern in resolved
                    ):
                        laid_out.append(f"{y:04d}-{m:02d}")
                # ... and those with no budget at all for a line described here
                missing = {
                    f"{y:04d}-{m:02d}": lines
                    for (y, m), lines in missing_lines(
                        s, user_ctx, resolved, plans
                    ).items()
                }
                review = sorted({*laid_out, *missing})
                asks = amount_questions(
                    s,
                    user_ctx,
                    resolved,
                    {r.category for r in budget_rows(plans[(year, month)])},
                )
                s.commit()
                if changed:
                    analytics.emit("spending_patterns_saved", item_count=len(changed))

                notes: List[str] = []
                if laid_out:
                    notes.append(
                        "The saved plan for "
                        + " and ".join(laid_out)
                        + " still uses the earlier way of spending. Preview that "
                        "month (preview_monthly_budget) to show the user the new "
                        "plan and save it if they confirm."
                    )
                notes.extend(
                    f"The saved plan for {when} has no budget for "
                    + ", ".join(category_label(line) for line in lines)
                    + ": this changes nothing there. Preview that month "
                    "(preview_monthly_budget) to show the user the new plan and "
                    "save it if they confirm."
                    for when, lines in sorted(missing.items())
                )
                notes.extend(asks)
                notes.extend(
                    f"{category_label(code)} is what the user's own line "
                    f"{category_label(line)} is for, so this is kept on "
                    f"{category_label(line)}."
                    for line, code in sorted(moved.items())
                )
                notes.extend(
                    question
                    for line, p in resolved
                    if (question := day_question(category_label(line), p)) is not None
                )
                if any(
                    p.kind == KIND_PLANNED
                    and not dates_are_stated(p)
                    and not one_of_several_days(p)
                    for _line, p in resolved
                ):
                    notes.append(
                        "For a number of purchases a month without days, MITA "
                        "spaces them evenly over the month; tell the user which "
                        "dates that gives (next_purchases)."
                    )
                if any(is_user_line(line) for line, _p in resolved):
                    notes.append(
                        "A line of the user's own gets its monthly amount from "
                        "preview_monthly_budget budget_lines: the amount they set, "
                        "or amount_is purchases for what each month's purchases "
                        "cost."
                    )
                return SpendingPatternsOut(
                    status="saved" if changed else "unchanged",
                    saved=[
                        SpendingPatternSavedOut(
                            category=line,
                            category_label=category_label(line),
                            kind=stored[line].kind,
                            pattern=describe(stored[line]),
                            next_purchases=(
                                next_purchases(stored[line], user_ctx.today)
                                if stored[line].kind == KIND_PLANNED
                                else []
                            ),
                            purchase_dates_stated=(
                                dates_are_stated(stored[line])
                                if stored[line].kind == KIND_PLANNED
                                else None
                            ),
                            typical_amount=optional_money(stored[line].typical_amount),
                        )
                        for line, _pattern in resolved
                    ],
                    plans_to_review=review,
                    notes=notes,
                )

            return await session.run_sync(write)

        return await runtime.execute_write(
            "save_spending_patterns",
            FINANCE_WRITE,
            body,
            ctx=ctx,
            intent="spending_patterns",
        )

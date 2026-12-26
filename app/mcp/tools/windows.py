"""Spending windows and "how much can I spend today?" (2.12, owner brief
2026-12-18, §7.6-§7.8; rules: docs/chatgpt-app/release-2.12/spending-periods.md).

``get_spending_now`` is the ONE answer to "how much can I spend today?":
what is left in the periods open today and the purchases dated today, from
the same calendar month every other surface reads (``calendar_month``) —
never a daily average added to a period, never a figure of its own.
``set_spending_windows`` records the user's answer to the periods MITA
proposes for a line: accept, change (their own periods), a limit with no
dates, reject, or forget the answer. It never changes the saved plan's money,
records nothing as spent and creates no payment.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, List, Literal, Optional

from mcp.server.mcpserver import Context, MCPServer
from mcp_types import CallToolResult
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select

from app.db.models import McpWindowDecision
from app.mcp import analytics
from app.mcp.auth.scopes import FINANCE_READ, FINANCE_WRITE
from app.mcp.categories import label as category_label
from app.mcp.errors import ValidationError
from app.mcp.queries import calendar as calendar_queries
from app.mcp.queries.periods import resolve_month
from app.mcp.runtime import McpRuntime
from app.mcp.schemas import (
    SpendingNowAverageOut,
    SpendingNowBillOut,
    SpendingNowItemOut,
    SpendingNowLimitOut,
    SpendingNowOut,
    SpendingWindowsSetOut,
)
from app.mcp.serializers import (
    earlier_spending_question,
    income_shortfall_out,
    money,
    optional_money,
    plan_revision,
    stale_acceptance_question,
    windows_out,
)
from app.mcp.today_words import (
    before_start_questions,
    line_left,
    period_kind,
    today_sentences,
)
from app.mcp.tools.calendar import Month, Year, _match_category
from app.mcp.tools.common import (
    NO_MONEY_MOVEMENT,
    READ_ONLY_DISCLAIMER,
    SHORTFALL_FIRST,
    read_only_annotations,
    tool_meta,
    write_annotations,
)
from app.services.core.engine.spending_windows import (
    DECISION_ACCEPTED,
    DECISION_CHANGED,
    DECISION_LIMIT_ONLY,
    DECISION_REJECTED,
    WindowSpec,
    check_user_specs,
)

ZERO = Decimal("0.00")
MAX_WINDOWS = 10

NOW_DESCRIPTION = (
    "The one answer to 'how much can I spend today?' / 'what can I spend "
    "now?': what is left in the user's periods open today (each with the date "
    "it has to last until) and the purchases dated today, from their saved "
    "plan, after unpaid bills and savings — plus what they spent today and this "
    "month, the bills held and coming up, and the basis. Present available_now "
    "with its items and their until dates, as say words them ('MITA suggests "
    "<amount> for <budget> through <date>. Your monthly <budget> limit is "
    "<limit>.'): a period's amount lasts until its date — never an amount for "
    "today alone and never added to the monthly limit. Never add a daily "
    "average to it (both averages are null unless the user asks for one: "
    "include_average; then give average_from_today, today included). MITA does "
    "not see the user's bank balance: "
    "available_now is what the plan leaves, not cash on hand — say so when it "
    "matters and ask the question it returns. "
    + SHORTFALL_FIRST
    + "Without a saved plan every budget "
    "figure is null and only what was spent is shown. " + READ_ONLY_DISCLAIMER
)

SET_DESCRIPTION = (
    "Record the user's answer to the spending periods MITA proposes for ONE "
    "budget line this month (get_calendar_month.windows): accept — keep MITA's "
    "periods; change — the user's own periods (dates inside the month, not "
    "overlapping, amounts adding up exactly to the line's money); limit_only — "
    "'no dates, only a limit' (no periods for it this month); reject — do not "
    "propose periods for it this month; reset — forget the answer (MITA "
    "proposes again). Only after the user said so. It never changes the "
    "line's money or the saved plan, never records spending and never "
    "creates a payment. " + NO_MONEY_MOVEMENT
)

DECISION_OF = {
    "accept": DECISION_ACCEPTED,
    "change": DECISION_CHANGED,
    "limit_only": DECISION_LIMIT_ONLY,
    "reject": DECISION_REJECTED,
}


class WindowIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: date = Field(description="First local date of the period (YYYY-MM-DD).")
    end: date = Field(description="Last local date of the period, inclusive.")
    amount: Annotated[
        Decimal,
        Field(gt=0, le=1_000_000, max_digits=12, decimal_places=2),
    ] = Field(description="The user's amount for the period.")


def _first(year: int, month: int) -> date:
    return date(year, month, 1)


def _now_out(user_ctx, cal, include_average: bool = False) -> SpendingNowOut:
    today = cal.today
    spent_today = sum((d.spent for d in cal.days if d.day == today), ZERO)
    spent_month = sum((d.spent for d in cal.days), ZERO)
    if not cal.plan_generated or cal.forecast is None:
        return SpendingNowOut(
            date=today,
            currency=user_ctx.currency,
            plan_status="not_generated",
            available_now=None,
            items=[],
            no_dates=[],
            held_from_ended_periods=None,
            spent_today=money(spent_today),
            spent_this_month=money(spent_month),
            bills_held=None,
            savings_held=None,
            left_to_spend_this_month=None,
            bills_due_soon=[],
            average=None,
            balance_known=False,
            basis=(
                "No saved budget for this month: MITA can show only what was "
                "recorded, never what is left."
            ),
            question="Shall I build this month's budget? It takes a few short questions.",
            notes=[],
        )

    items: List[SpendingNowItemOut] = []
    suggestions = cal.suggestions
    if suggestions is not None:
        for o in suggestions.on(today):
            items.append(
                SpendingNowItemOut(
                    line=o.line,
                    line_label=category_label(o.line),
                    kind=(
                        "planned_purchase"
                        if o.source in ("stated", "proposed")
                        else "suggestion"
                    ),
                    amount=money(o.amount),
                    until=today,
                    source=o.source,  # type: ignore[arg-type]
                    window_id=None,
                )
            )
    windows = cal.windows
    held_ended = ZERO
    if windows is not None:
        by_line = {lw.line: lw for lw in windows.lines}
        for w in windows.on(today):
            if w.status == "closed":
                continue
            lw = by_line[w.line]
            items.append(
                SpendingNowItemOut(
                    line=w.line,
                    line_label=category_label(w.line),
                    kind="window",
                    amount=money(w.available),
                    until=w.end,
                    source=w.source,  # type: ignore[arg-type]
                    window_id=w.window_id,
                    period=period_kind(w),  # type: ignore[arg-type]
                    line_planned=money(lw.planned),
                    line_left_this_month=money(line_left(lw)),
                )
            )
        held_ended = windows.held
    windowed = {line.line for line in windows.lines} if windows is not None else set()
    no_dates: List[SpendingNowLimitOut] = []
    if suggestions is not None:
        for line in suggestions.lines:
            if line.opportunities or line.line in windowed or line.held <= ZERO:
                continue
            if windows is not None and line.line in windows.limit_only:
                reason = "limit_only"
            elif windows is not None and line.line in windows.rejected:
                reason = "periods_rejected"
            elif line.held_reason == "reserve":
                reason = "reserve"
            elif line.held_reason == "no_occasion_left":
                reason = "no_purchase_date_left"
            else:
                reason = "no_date_known"
            no_dates.append(
                SpendingNowLimitOut(
                    line=line.line,
                    line_label=category_label(line.line),
                    remaining=money(line.held),
                    reason=reason,  # type: ignore[arg-type]
                )
            )
    available = sum((Decimal(i.amount) for i in items), ZERO)
    forecast = cal.forecast
    # the forecast's own divisor (the days after today), so this reference
    # is exactly get_budget_forecast.safe_daily_limit
    days_after = forecast.days_remaining
    average = average_from_today = None
    if include_average and forecast.average_from_today is not None:
        month_end = today + timedelta(days=days_after)
        average_from_today = SpendingNowAverageOut(
            amount=money(forecast.average_from_today),
            days=forecast.days_left,
            from_date=today,
            to_date=month_end,
            note=(
                "The average to give when the user asks for one: what is left to "
                f"spend this month, spread evenly over {forecast.days_left} days, "
                "today included. Arithmetic, not advice, and never added to "
                "available_now."
            ),
        )
        average = SpendingNowAverageOut(
            amount=money(forecast.safe_daily_limit),
            days=days_after,
            from_date=today + timedelta(days=1),
            to_date=month_end,
            note=(
                f"A forecast for the {days_after} days after today, if nothing more "
                "is spent today: the same money without today among the days. Not "
                "the average with today in it (average_from_today), not what to "
                "spend today, and never added to available_now."
            ),
        )
    questions: List[str] = []
    shortfall = income_shortfall_out(user_ctx, forecast, cal.year, cal.month)
    if shortfall is not None:
        questions.append(shortfall.question)
    if held_ended > ZERO and windows is not None:
        names = ", ".join(
            category_label(line.line) for line in windows.lines if line.held > ZERO
        )
        questions.append(
            f"{money(held_ended)} {user_ctx.currency} is left from periods that "
            f"ended ({names}). Did you spend it without recording it? If not, MITA "
            "can move it into the current period."
        )
    if windows is not None and windows.carried > ZERO:
        names = ", ".join(
            category_label(line.line) for line in windows.lines if line.carried > ZERO
        )
        questions.append(
            f"{money(windows.carried)} {user_ctx.currency} of what is left was not "
            f"spent in the periods that ended ({names}). Did you spend any of it "
            "without recording it?"
        )
    earlier = earlier_spending_question(windows, category_label)
    if earlier is not None:
        questions.append(earlier)
    renewed = stale_acceptance_question(windows, category_label)
    if renewed is not None:
        questions.append(renewed)
    questions.extend(before_start_questions(cal, user_ctx.currency))
    question = " ".join(questions) or None
    notes: List[str] = []
    if not items:
        notes.append(
            "No period is open today and nothing is dated today. That is not 0 "
            "left: see no_dates and left_to_spend_this_month."
        )
    if include_average and average_from_today is None:
        notes.append(
            "There is no average a day to give: "
            + (
                "less than nothing is left to spend this month."
                if forecast.left_to_spend < ZERO
                else "today is the month's last day, and what is left is for today."
            )
        )
    if windows is not None and any(
        w.source == "mita_proposal" for w in windows.on(today)
    ):
        notes.append(
            "Periods with source mita_proposal are MITA's suggestion until the user "
            "accepts or changes them (set_spending_windows): say 'MITA suggests'."
        )
    return SpendingNowOut(
        date=today,
        currency=user_ctx.currency,
        plan_status="generated",
        plan_started_on=windows.start if windows is not None else None,
        available_now=money(available),
        items=items,
        no_dates=no_dates,
        held_from_ended_periods=money(held_ended),
        spent_today=money(spent_today),
        spent_this_month=money(spent_month),
        bills_held=optional_money(forecast.commitments_reserved),
        savings_held=optional_money(forecast.savings_set_aside),
        left_to_spend_this_month=optional_money(forecast.left_to_spend),
        income_shortfall=shortfall,
        bills_due_soon=[
            SpendingNowBillOut(
                name=bill.occurrence.merchant
                or category_label(bill.occurrence.category),
                outstanding=money(bill.outstanding),
                due_date=bill.occurrence.day,
                state=bill.state,  # type: ignore[arg-type]
            )
            for bill in cal.reminders
        ],
        average=average,
        average_from_today=average_from_today,
        balance_known=False,
        basis=(
            f"The saved budget for {cal.year:04d}-{cal.month:02d}: what is left in "
            "the periods open today and the purchases dated today, after unpaid "
            "bills and savings, never more than the monthly income leaves. MITA "
            "does not see a bank balance."
        ),
        question=question,
        notes=notes,
        say=today_sentences(cal, user_ctx.currency),
    )


def register(server: MCPServer, runtime: McpRuntime) -> None:
    @server.tool(
        name="get_spending_now",
        title="What can I spend now",
        description=NOW_DESCRIPTION,
        annotations=read_only_annotations("What can I spend now"),
        meta=tool_meta(
            FINANCE_READ, "Checking what you can spend…", "Checked what you can spend"
        ),
    )
    async def get_spending_now(
        ctx: Context,
        include_average: Annotated[
            bool,
            Field(
                description=(
                    "Only when the user explicitly asks for an average a day: "
                    "adds the safe average (a reference, never added to "
                    "available_now). Leave false otherwise."
                )
            ),
        ] = False,
    ) -> Annotated[CallToolResult, SpendingNowOut]:
        def body(session, user_ctx):
            cal = calendar_queries.calendar_month(
                session, user_ctx, user_ctx.today.year, user_ctx.today.month
            )
            out = _now_out(user_ctx, cal, include_average)
            cash = cal.cash
            if cash is not None:
                out.cash = cash
                out.balance_known = cash.balance_known
                out.question = cash.question or out.question
                out.basis = "Monthly amounts are budget limits. The optional cash figure uses the last reported total and subsequent recorded activity."
                if cash.available is not None:
                    out.say = today_sentences(cal, user_ctx.currency)
                    if out.available_now is not None:
                        out.available_now = money(
                            min(Decimal(out.available_now), Decimal(cash.available))
                        )
                elif cash.confirmed_at or cash.question:
                    out.say = [cash.question] if cash.question else []
                    out.available_now = None
            return out

        return await runtime.execute(
            "get_spending_now", FINANCE_READ, body, ctx=ctx, intent="spending_now"
        )

    @server.tool(
        name="set_spending_windows",
        title="Set a budget's spending periods",
        description=SET_DESCRIPTION,
        annotations=write_annotations(
            "Set a budget's spending periods", destructive=True, idempotent=True
        ),
        meta=tool_meta(FINANCE_WRITE, "Saving your periods…", "Saved your periods"),
    )
    async def set_spending_windows(
        ctx: Context,
        line: Annotated[
            str,
            Field(
                min_length=1,
                max_length=140,
                description="The budget line, as get_calendar_month.windows names it (its code or label).",
            ),
        ],
        decision: Annotated[
            Literal["accept", "change", "limit_only", "reject", "reset"],
            Field(description="What the user said: see the tool description."),
        ],
        windows: Annotated[
            Optional[List[WindowIn]],
            Field(
                max_length=MAX_WINDOWS,
                description="change only: the user's periods, in order.",
            ),
        ] = None,
        year: Year = None,
        month: Month = None,
    ) -> Annotated[CallToolResult, SpendingWindowsSetOut]:
        async def body(session, user_ctx, call):
            def write(s) -> SpendingWindowsSetOut:
                y, m = resolve_month(user_ctx, year, month)
                if (y, m) < (user_ctx.today.year, user_ctx.today.month):
                    raise ValidationError(
                        "That month has ended: its periods can no longer change."
                    )
                cal = calendar_queries.calendar_month(s, user_ctx, y, m)
                if not cal.plan_generated:
                    raise ValidationError(
                        "There is no saved budget for that month, so it has no "
                        "periods. Preview and save a budget first."
                    )
                found = _match_category(cal, line)
                if found is None or found.group != calendar_queries.GROUP_EVERYDAY:
                    raise ValidationError(
                        f"No everyday budget line called '{line.strip()[:64]}' in "
                        f"{y:04d}-{m:02d}. Use a line from get_calendar_month.windows."
                    )
                key = found.key
                if found.spending_type == "unplanned" and decision != "reset":
                    raise ValidationError(
                        f"The user's budget for {y:04d}-{m:02d} has no budget "
                        f"line for {category_label(key)}: what is on it is "
                        "spending already recorded, with nothing left to split "
                        "into periods. To budget for it, the user sets a monthly "
                        "amount (preview_monthly_budget budget_lines) and saves "
                        "the month again."
                    )
                if decision in ("change", "limit_only", "reject"):
                    # an answer MITA would not apply is refused, never kept and
                    # silently ignored (independent review 2026-12-21)
                    rhythm_line = next(
                        (
                            x
                            for x in (cal.suggestions.lines if cal.suggestions else ())
                            if x.line == key
                        ),
                        None,
                    )
                    if found.spending_type == "planned" or (
                        rhythm_line is not None
                        and rhythm_line.cadence.source in ("stated", "proposed")
                    ):
                        raise ValidationError(
                            f"{category_label(key)} has purchase dates the user "
                            f"gave ({found.pattern or 'their own days'}). To keep "
                            "it as a monthly limit or in periods instead, save its "
                            "pattern as flexible with save_spending_patterns, then "
                            "preview and save the month again."
                        )
                    if found.spending_type == "legacy":
                        raise ValidationError(
                            f"This month was laid out before MITA asked how the "
                            f"user spends: its plan keeps an amount on every date "
                            f"for {category_label(key)}. Preview and save the "
                            "month again before setting its periods."
                        )
                current = cal.windows
                proposed = (
                    {item.line for item in current.lines}
                    if current is not None
                    else set()
                )
                if decision == "change" and not windows:
                    raise ValidationError("change needs the user's periods (windows).")
                if decision != "change" and windows:
                    raise ValidationError("Periods are given only with change.")
                if decision == "accept" and key not in proposed:
                    raise ValidationError(
                        f"MITA proposes no periods for {category_label(key)} now "
                        "(it has days the user named, a habit in their records, or "
                        "is a reserve) — nothing to accept."
                    )
                specs = ()
                if decision == "accept":
                    # the periods exactly as the user accepted them: an
                    # acceptance holds only while MITA proposes the same dates
                    # and amounts (independent review 2026-12-21)
                    [accepted] = [item for item in current.lines if item.line == key]
                    specs = tuple(
                        WindowSpec(w.start, w.end, w.original_allocation)
                        for w in accepted.windows
                    )
                if decision == "change":
                    specs = tuple(
                        WindowSpec(
                            w.start, w.end, Decimal(w.amount).quantize(Decimal("0.01"))
                        )
                        for w in windows
                    )
                    problem = check_user_specs(specs, found.planned, y, m)
                    if problem:
                        raise ValidationError(
                            f"Those periods cannot hold {category_label(key)}: "
                            f"{problem}. The line holds {money(found.planned)} "
                            f"{user_ctx.currency} this month."
                        )
                existing = s.execute(
                    select(McpWindowDecision).where(
                        McpWindowDecision.user_id == user_ctx.user_id,
                        McpWindowDecision.month == _first(y, m),
                        McpWindowDecision.line == key,
                    )
                ).scalar_one_or_none()
                stored = [
                    {
                        "start": w.start.isoformat(),
                        "end": w.end.isoformat(),
                        "amount": str(w.amount),
                    }
                    for w in specs
                ]
                status = "saved"
                if decision == "reset":
                    if existing is None:
                        status = "unchanged"
                    else:
                        s.execute(
                            delete(McpWindowDecision).where(
                                McpWindowDecision.id == existing.id
                            )
                        )
                        status = "reset"
                elif existing is None:
                    s.add(
                        McpWindowDecision(
                            user_id=user_ctx.user_id,
                            month=_first(y, m),
                            line=key,
                            decision=DECISION_OF[decision],
                            windows=stored,
                            plan_revision=plan_revision(cal),
                            created_at=call.now,
                            updated_at=call.now,
                        )
                    )
                elif (
                    existing.decision == DECISION_OF[decision]
                    and (existing.windows or []) == stored
                ):
                    status = "unchanged"
                else:
                    existing.decision = DECISION_OF[decision]
                    existing.windows = stored
                    existing.plan_revision = plan_revision(cal)
                    existing.updated_at = call.now
                s.flush()
                after = calendar_queries.calendar_month(s, user_ctx, y, m)
                s.commit()
                if status != "unchanged":
                    analytics.emit("spending_windows_set", decision=decision)
                out = windows_out(user_ctx, after)
                items = [w for w in (out.items if out else []) if w.line == key]
                notes = []
                if decision in ("limit_only", "reject"):
                    notes.append(
                        f"{category_label(key)} keeps its monthly amount with no "
                        "periods this month; MITA will not propose periods for it "
                        "again this month (reset brings them back)."
                    )
                if decision == "change":
                    notes.append(
                        "These are the user's own periods; the line's money and the "
                        "saved plan are unchanged."
                    )
                return SpendingWindowsSetOut(
                    status=status,  # type: ignore[arg-type]
                    year=y,
                    month=m,
                    line=key,
                    line_label=category_label(key),
                    decision=decision,
                    windows=items,
                    notes=notes,
                )

            return await session.run_sync(write)

        return await runtime.execute_write(
            "set_spending_windows",
            FINANCE_WRITE,
            body,
            ctx=ctx,
            intent="spending_windows",
        )

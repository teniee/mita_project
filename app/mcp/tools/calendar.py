"""MITA's financial calendar: a data tool and the tool that shows it.

OpenAI's decoupled pattern (docs: "Separate data processing from UI
rendering"): ``get_calendar_month`` returns the month as data and carries no
template; ``show_financial_calendar`` is the only tool bound to the calendar
component. One deliberate difference from the pattern's example: the render
tool does not take the figures as arguments. It recomputes them from the
account, so nothing the model writes can change a number on screen — the
backend stays the source of every figure.
"""

from __future__ import annotations

import calendar as calendar_module
from datetime import date
from decimal import Decimal
from typing import Annotated, List, Optional

from mcp.server.mcpserver import Context, MCPServer
from mcp_types import CallToolResult
from pydantic import Field

from app.mcp.auth.scopes import FINANCE_READ
from app.mcp.categories import label as category_label
from app.mcp.errors import ValidationError
from app.mcp.queries import calendar as calendar_queries
from app.mcp.queries.outlook import RUNS_OUT, highlights
from app.mcp.queries.periods import UserContext, resolve_month
from app.mcp.runtime import McpRuntime, ToolOutput
from app.mcp.schemas import CalendarMonthOut, CalendarViewOut
from app.mcp.serializers import (
    calendar_month_out,
    calendar_view_out,
    calendar_widget_payload,
    money,
    obligation_refs,
)
from app.mcp.today_words import before_start, month_sentences, today_sentences
from app.mcp.tools.common import (
    READ_ONLY_DISCLAIMER,
    SHORTFALL_FIRST,
    read_only_annotations,
    tool_meta,
)
from app.mcp.ui import component_callable_meta, render_tool_meta

# Keys of the component-only ``_meta`` (namespaced; never shown to the model).
CALENDAR_META_KEY = "mita/calendar"
VIEW_META_KEY = "mita/view"

Year = Annotated[
    Optional[int],
    Field(
        description="Calendar year. Give with month; omit both for the current month.",
        ge=2000,
        le=2100,
    ),
]
Month = Annotated[
    Optional[int],
    Field(
        description="Calendar month 1-12. Give with year; omit both for the current month.",
        ge=1,
        le=12,
    ),
]

TERMS = (
    "One amount per budget: what can still be spent on it is available, on its "
    "line in categories — the amount to give, never remaining or limit. limit - "
    "spent + adjustment = available, and summary.used_elsewhere_say says once, in "
    "one sentence, why the budgets have less than their own amounts; say it at "
    "most once and give no other reason. "
    "A date holds only what belongs to it: recorded spending once it has begun, "
    "and what is scheduled for it — planned_scheduled: the planned purchases the "
    "user's stated pattern puts on it (purchases) and the saved bills due on it "
    "(bills). A purchase stays on the date it was planned for, whenever it was "
    "paid: its paid and paid_on say when and how much, and the date of the "
    "payment lists it in paid_here (planned for another date — never say it was "
    "planned for the day it was paid). A flexible budget is a monthly limit with "
    "no dates: it is on no "
    "date, its amount, spending and remainder are on its line in categories, and "
    "left_per_day / flexible_per_day are averages — what is left ÷ the days "
    "left — not personalized recommendations (an average weighs no day by the "
    "user's habits, income level, country or pay days) and never a "
    "purchase, a bill or a limit for a date; the calendar shows that average on "
    "today and each date ahead only when the user turns on its daily average "
    "(off by default), apart from what is scheduled, and it is never added to "
    "planned_scheduled. planned, "
    "planned_everyday, planned_flexible and moved_by_payments are what the "
    "stored plan rows hold on a date: "
    "bookkeeping, never to be presented as planned or due on that date. A day's "
    "state compares everyday spending with what is scheduled on the date (over, "
    "within, unplanned, quiet; future dates planned or free — never a forecast). "
    "The summary splits the plan into commitments (bills: rent, mortgage and "
    "utilities lines and the categories of the user's saved regular payments that "
    "belong to the month), money set aside (savings, goals, "
    "investments — never spendable) and everyday spending, which add up to the "
    "plan; income_say explains the plan beside the stated income: what is in no "
    "budget is not money MITA knows to be there. Two averages, never mixed up: "
    "average_from_today spreads left_to_spend over the days_left, today "
    "included — the one to give; average_per_day is get_budget_forecast's "
    "safe_daily_limit, the same money over the days after today: what each of "
    "them could cost if nothing more is spent today. bills "
    "are the dates the user's saved payments fall on this month: the plan holds "
    "each bill's full amount on its due date, and each bill has a state (paid, "
    "overdue = past due and not paid in MITA, due_today, upcoming = due within "
    "reminder_days, later) with what is paid on it — only expenses the user said "
    "paid that bill (recorded with its obligation_ref) count; spending in the "
    "same category never does. reminders lists the bills to mention now (due "
    "soon, today, or past due and not paid)."
)

GET_DESCRIPTION = (
    "The user's month in MITA as data: what each budget still has, what is coming, "
    "and date by date what is scheduled "
    "(planned purchases and bills due), its recorded spending and state, the "
    "month's budget lines with their group and kind (a flexible budget is a "
    "monthly limit, on no date), saved bills by date and a summary (plan, "
    "commitments, money set aside, everyday "
    "budget, spent, left, days left). Use it to answer questions "
    "about particular days ('which days was I over?', 'what is planned for "
    "Friday?') or before show_financial_calendar. highlights is what matters now, "
    "budget by budget, in the order to say it: what can be spent and why it is "
    "worth a look (dated today, going faster than planned, a period, left for "
    "the month); at most one of them has a question — ask it only when it helps "
    "the user now. ahead is what is coming: today, tomorrow, the rest of the "
    "week and the next bills, purchases and paydays; an empty day is a day with "
    "nothing planned, never something to fill in. suggestions (from today; 'when "
    "could I buy groceries this week, and how much?', 'what can I spend this "
    "weekend?'): "
    "how much of each everyday line's remaining money could go on which date, "
    "from how the user spends it — days they named, else their own habit (at "
    "least two purchase days in each of at least two fully recorded months); "
    "never more than is safe to spend. "
    "They are suggestions: never purchases, never saved, never part of a "
    "date's amount; they change as soon as an expense is recorded. A line with "
    "no such evidence has no date: its money is held and its cadence.question "
    "says what to ask — never invent a day. To answer 'how much can I spend "
    "this Saturday, and on what?': the suggestions on those dates (each "
    "line's label and amount), the periods open then (windows), "
    "summary.left_to_spend for the month and the bills due; for a line with no "
    "date or period, its available amount and its cadence.question. "
    "today_summary is what MITA says about today — the same sentences as "
    "show_financial_calendar and get_spending_now: a period's amount is what is "
    "left in it until its last date, said with the budget's monthly limit "
    "('MITA suggests <amount> for <budget> through <date>. Your monthly "
    "<budget> limit is <limit>.') — never an amount for today alone and never "
    "added to that limit. Never divide a line's money by days: the averages a "
    "day are null unless the user asks for an average (include_averages), and "
    "even then they are analytics, never what to spend on a date. "
    + SHORTFALL_FIRST
    + TERMS
    + " Months follow the user's timezone; default is the current month; a month "
    "MITA has no plan for has plan_status 'not_generated' and no plan figures. "
    + READ_ONLY_DISCLAIMER
)

SHOW_DESCRIPTION = (
    "Show the user's interactive MITA financial calendar for a month inside the "
    "chat — use it when the user asks to see, show or open their calendar, month "
    "or daily plan ('show my financial calendar for November'). MITA fills every "
    "figure from the signed-in user's own account; the arguments only choose the "
    "month, an optional date to open on and an optional category filter, so never "
    "pass amounts. It opens with what is left to spend, what each budget still "
    "has and what is coming; the user can pick dates, filter categories, move "
    "between months "
    "and save the month as an image; a date with MITA's suggestions is marked, and "
    "picking it lists how much of which budget could go on it and why ('show me "
    "when I could buy groceries this month'). Showing it saves nothing. "
    "Afterwards, add at most a short comment from today_summary — the calendar "
    "already shows every budget, so don't list them again. "
    + SHORTFALL_FIRST
    + "MITA cannot "
    "see whether the chat drew the calendar: if it does not appear, show it "
    "again or read get_calendar_month — never save again, and never draw a "
    "calendar or table of your own instead. For the data without the "
    "calendar, use get_calendar_month. " + READ_ONLY_DISCLAIMER
)


def _month_name(year: int, month: int) -> str:
    return f"{calendar_module.month_name[month]} {year}"


def _target_month(
    ctx: UserContext, year: Optional[int], month: Optional[int], focus: Optional[date]
):
    if focus is not None and year is None and month is None:
        return resolve_month(ctx, focus.year, focus.month)
    y, m = resolve_month(ctx, year, month)
    if focus is not None and (focus.year, focus.month) != (y, m):
        raise ValidationError(
            "focus_date must be a date inside the month that is shown."
        )
    return y, m


def _match_category(cal, wanted: Optional[str]):
    """The budget line a free-text category names: its stored code, one of its
    codes or its display label (case-insensitive). None when nothing matches."""
    if not wanted:
        return None
    needle = wanted.strip().casefold()
    for line in cal.lines:
        names = {line.key.casefold(), line.label.casefold()} | {
            c.casefold() for c in line.codes
        }
        if needle in names:
            return line
    return None


def _reminder_text(bill) -> str:
    """One reminder as the model reads it, e.g. 'Laptop loan 70.00 due
    2026-11-25 (in 3 days)'."""
    o = bill.occurrence
    name = o.merchant or bill.line
    when = o.day.isoformat()
    if bill.state == "overdue":
        status = f"was due {when}, not paid in MITA"
    elif bill.state == "due_today":
        status = "due today"
    elif bill.days_until == 1:
        status = f"due tomorrow ({when})"
    else:
        status = f"due {when} (in {bill.days_until} days)"
    part = (
        f", {money(bill.paid)} paid, {money(bill.outstanding)} not yet"
        if Decimal("0") < bill.paid < o.amount
        else ""
    )
    return f"{name} {money(o.amount)} {status}{part}"


def _shown_text(ctx: UserContext, cal, line) -> str:
    """The sentences the model reads (and a client without UI shows). They
    never claim the calendar is on screen — only the host knows — and what
    they say about today is ``today_words.today_sentences``, the same as
    get_calendar_month.today_summary and get_spending_now.say."""
    name = _month_name(cal.year, cal.month)
    parts: List[str] = [
        f"MITA sent its calendar for {name} ({ctx.currency}) to the chat. If it "
        "does not appear, show it again or read get_calendar_month; showing it "
        "never saves anything."
    ]
    if cal.plan_generated and cal.forecast is not None:
        left = cal.forecast.remaining_budget
        held = [
            f"{money(amount)} {what}"
            for amount, what in (
                (cal.forecast.savings_set_aside, "set aside for savings"),
                (cal.forecast.commitments_reserved, "held for bills not paid yet"),
                (cal.forecast.not_covered, "not covered by the monthly income"),
            )
            if amount > Decimal("0")
        ]
        parts.append(
            f"Plan {money(cal.total_planned)}, spent {money(cal.total_spent)}, "
            f"left {money(left)}" + (f" ({' and '.join(held)})" if held else "") + "."
        )
        if cal.position != "past" and cal.forecast.left_to_spend is not None:
            parts.append(
                f"Available to spend: {money(cal.forecast.left_to_spend)} "
                "(after savings"
                + (
                    ", bills not paid yet and what the income does not cover)."
                    if cal.forecast.not_covered > Decimal("0")
                    else " and bills not paid yet)."
                )
            )
        if cal.position == "current" and cal.total_spent == Decimal("0"):
            parts.append("Nothing is recorded this month yet.")
        parts.extend(
            today_sentences(cal, ctx.currency) or month_sentences(cal, ctx.currency)
        )
        remaining = sum(1 for d in cal.days if d.kind == "future")
        if cal.position == "current" and not remaining:
            parts.append(
                f"Today is the last day of the month: "
                f"{money(cal.forecast.left_to_spend)} left today."
            )
        if cal.position != "past" and remaining:
            if cal.scheduled_after_today > Decimal("0"):
                parts.append(
                    f"Scheduled on the dates ahead: "
                    f"{money(cal.scheduled_after_today)} of planned purchases and "
                    "bills."
                )
        over = sum(1 for d in cal.days if d.status == "over")
        if over:
            parts.append(
                f"{over} day{'s' if over != 1 else ''} went over the everyday plan."
            )
        if cal.position != "past" and cal.flexible_per_day is not None:
            periods = bool(cal.windows is not None and cal.windows.items)
            parts.append(
                f"Flexible budgets are monthly limits with no dates: "
                f"{money(cal.flexible_left)} left this month — never an amount a "
                "day. The calendar shows an average left per day only when the "
                "user turns on its daily average (off by default)."
                + (
                    " MITA's periods above say what is left until a date."
                    if periods
                    else ""
                )
            )
        matters = highlights(cal, ctx.currency)
        parts.extend(
            f"{category_label(h.line)}: {h.detail}"
            for h in matters
            if h.kind == RUNS_OUT
        )
        parts.extend(
            f"One question, only if it helps now: {h.question}"
            for h in matters
            # dates from before the plan began are asked about above, in full
            if h.question and not before_start(cal)
        )
        if cal.position != "past":
            parts.append(
                "Say what the user could spend only from these periods, dated "
                "purchases and what is left — never a budget divided by days."
            )
    else:
        parts.append(
            "MITA has no saved plan for this month, so the calendar shows recorded "
            f"spending only ({money(cal.total_spent)})."
        )
    reminders = [_reminder_text(bill) for bill in cal.reminders]
    if reminders:
        parts.append("Bills: " + "; ".join(reminders) + ".")
    else:
        upcoming = [
            b for b in cal.bills if b.occurrence.day > cal.today and b.state != "paid"
        ]
        if upcoming:
            first = upcoming[0].occurrence
            parts.append(
                f"Next saved bill: {money(first.amount)} on {first.day.isoformat()}."
            )
    if line is not None:
        parts.append(f"Filtered to {line.label}.")
    return " ".join(parts)


def register(server: MCPServer, runtime: McpRuntime) -> None:
    @server.tool(
        name="get_calendar_month",
        title="Get the month's calendar data",
        description=GET_DESCRIPTION,
        annotations=read_only_annotations("Get the month's calendar data"),
        meta=tool_meta(
            FINANCE_READ,
            "Reading your month…",
            "Read your month",
            **component_callable_meta(),
        ),
    )
    async def get_calendar_month(
        ctx: Context,
        year: Year = None,
        month: Month = None,
        include_averages: Annotated[
            bool,
            Field(
                description=(
                    "Only when the user explicitly asks for an average a day "
                    "('what is my average per day?'): adds the averages "
                    "(analytics, never what to spend on a date). Leave false "
                    "otherwise."
                )
            ),
        ] = False,
    ) -> Annotated[CallToolResult, CalendarMonthOut]:
        def body(session, user_ctx):
            y, m = resolve_month(user_ctx, year, month)
            cal = calendar_queries.calendar_month(session, user_ctx, y, m)
            refs = obligation_refs(runtime.data_keys, user_ctx, cal)
            return ToolOutput(
                model=calendar_month_out(
                    user_ctx, cal, refs, averages=include_averages
                ),
                component_meta={
                    CALENDAR_META_KEY: calendar_widget_payload(user_ctx, cal, refs)
                },
            )

        return await runtime.execute(
            "get_calendar_month",
            FINANCE_READ,
            body,
            ctx=ctx,
            intent="calendar_data",
        )

    @server.tool(
        name="show_financial_calendar",
        title="Show the financial calendar",
        description=SHOW_DESCRIPTION,
        annotations=read_only_annotations("Show the financial calendar"),
        meta=tool_meta(
            FINANCE_READ,
            "Opening your calendar…",
            "Opened your calendar",
            **render_tool_meta(),
        ),
    )
    async def show_financial_calendar(
        ctx: Context,
        year: Year = None,
        month: Month = None,
        focus_date: Annotated[
            Optional[date],
            Field(
                description=(
                    "Optional YYYY-MM-DD date to open the calendar on, inside the "
                    "month shown (alone, it also chooses the month)."
                )
            ),
        ] = None,
        category: Annotated[
            Optional[str],
            Field(
                max_length=64,
                description=(
                    "Optional budget line to filter the calendar to, as MITA names it "
                    "(category_label or code, e.g. 'Groceries')."
                ),
            ),
        ] = None,
    ) -> Annotated[CallToolResult, CalendarViewOut]:
        def body(session, user_ctx):
            y, m = _target_month(user_ctx, year, month, focus_date)
            cal = calendar_queries.calendar_month(session, user_ctx, y, m)
            line = _match_category(cal, category)
            notes = []
            if category and line is None:
                notes.append(
                    f"No budget line called '{category.strip()[:64]}' this month, so "
                    "the calendar shows every category."
                )
            view = {
                "focus_date": focus_date.isoformat() if focus_date else None,
                "category": line.key if line is not None else None,
            }
            refs = obligation_refs(runtime.data_keys, user_ctx, cal)
            return ToolOutput(
                model=calendar_view_out(
                    user_ctx,
                    cal,
                    focus_date=focus_date,
                    category=line.key if line is not None else None,
                    shown=_shown_text(user_ctx, cal, line),
                    notes=notes,
                    refs=refs,
                ),
                text=_shown_text(user_ctx, cal, line),
                component_meta={
                    CALENDAR_META_KEY: calendar_widget_payload(user_ctx, cal, refs),
                    VIEW_META_KEY: view,
                },
            )

        return await runtime.execute(
            "show_financial_calendar",
            FINANCE_READ,
            body,
            ctx=ctx,
            intent="calendar_view",
        )

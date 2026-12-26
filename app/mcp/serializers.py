"""Query-layer dataclasses → tool output models.

The only place amounts are formatted. Every field a tool returns is listed
here explicitly; nothing is copied from an ORM object wholesale.
"""

from __future__ import annotations

import hashlib
from decimal import ROUND_HALF_UP, Decimal
from typing import List, Mapping, Optional, Sequence

from app.mcp.categories import goal_label
from app.mcp.categories import label as category_label
from app.mcp.crypto import DataKeys
from app.mcp.queries.budget_lines import AskedCategory
from app.mcp.queries.calendar import REMINDER_DAYS, CalendarMonth
from app.mcp.queries.goals import GoalView
from app.mcp.queries.ledger import CategoryTotal, LedgerPage
from app.mcp.queries.outlook import ahead, highlights, paydays_in
from app.mcp.queries.periods import UserContext, days_elapsed, month_days
from app.mcp.queries.plan import BudgetStatus, MonthForecast
from app.mcp.queries.recurring import RecurringView
from app.mcp.schemas import (
    AheadEventOut,
    AheadOut,
    AheadWeekOut,
    BudgetStatusOut,
    CadenceOut,
    CalendarBillOut,
    CalendarDayOut,
    CalendarLineOut,
    CalendarMonthOut,
    CalendarPaymentOut,
    CalendarPurchaseOut,
    CalendarSuggestionsOut,
    CalendarSummaryOut,
    CalendarViewOut,
    CalendarWindowsOut,
    CategoryBudgetOut,
    CategoryRiskOut,
    CategorySpendOut,
    DayBudgetOut,
    DueThisMonthOut,
    FinancialSummaryOut,
    ForecastOut,
    GoalOut,
    GoalProjectionOut,
    GoalsOut,
    HighlightOut,
    IncomeShortfallOut,
    LessToSpendLineOut,
    LessToSpendOut,
    MarkedRecurringOut,
    PaidHereOut,
    ProfileOut,
    RecurringOut,
    ScheduledExpenseOut,
    SpendingBreakdownOut,
    SuggestionDayOut,
    SuggestionItemOut,
    SuggestionLineOut,
    TransactionOut,
    TransactionsOut,
    WindowLineOut,
    WindowOut,
)
from app.mcp.today_words import (
    income_sentence,
    is_rest_of_month,
    reason_sentence,
    say_day,
    say_money,
    say_month,
    shortfall_question,
    shortfall_sentence,
    today_sentences,
)
from app.services.core.engine import spending_rhythm as rhythm_engine
from app.services.core.engine.available_money import LineMoney, MonthMoney
from app.services.core.engine.budget_forecast_engine import ForecastResult

CENT = Decimal("0.01")
TENTH = Decimal("0.1")
ZERO = Decimal("0.00")
PROFILE_ID_NAMESPACE = "mita-profile-v1:"

NOTE_NO_CONVERSION = (
    "All totals are in {currency}. MITA does not convert currencies; "
    "transactions recorded in {others} are added at face value."
)
NOTE_PLAN_NOT_GENERATED = (
    "MITA has no saved budget plan for this month yet. One is created when the "
    "user reviews and saves a budget (preview_monthly_budget, then "
    "save_monthly_budget) or in the MITA app. No budget figures are estimated here."
)
NOTE_NOT_ONBOARDED = (
    "This account has not completed MITA onboarding, so it has no budget plan."
)


def money(value: Decimal) -> str:
    return str(Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP))


def optional_money(value: Optional[Decimal]) -> Optional[str]:
    return None if value is None else money(value)


def percent(part: Decimal, whole: Decimal) -> str:
    return str(
        (Decimal(part) / Decimal(whole) * 100).quantize(TENTH, rounding=ROUND_HALF_UP)
    )


def profile_id(user_id) -> str:
    """Stable, opaque, never reassigned: a one-way digest of the account uuid."""
    digest = hashlib.sha256(f"{PROFILE_ID_NAMESPACE}{user_id}".encode()).hexdigest()
    return f"prf_{digest[:16]}"


def mask_email(email: str) -> str:
    local, _, domain = (email or "").partition("@")
    if not domain:
        return "***"
    visible = local[:1] if len(local) <= 3 else local[:2]
    return f"{visible}***@{domain}"


def _currency_notes(ctx: UserContext, others: Sequence[str]) -> List[str]:
    if not others:
        return []
    return [NOTE_NO_CONVERSION.format(currency=ctx.currency, others=", ".join(others))]


def _plan_notes(ctx: UserContext, plan_generated: bool) -> List[str]:
    if plan_generated:
        return []
    return [NOTE_PLAN_NOT_GENERATED if ctx.has_onboarded else NOTE_NOT_ONBOARDED]


def income_shortfall_out(
    ctx: UserContext, forecast: Optional[ForecastResult], year: int, month: int
) -> Optional[IncomeShortfallOut]:
    """What the month lacks, the same in every answer that says what is left."""
    found = forecast.income_shortfall if forecast is not None else None
    if found is None:
        return None
    return IncomeShortfallOut(
        monthly_income=money(found.income),
        budget_asks_for=money(found.asked),
        missing=money(found.missing),
        bills=money(found.bills),
        savings=money(found.savings),
        user_budgets=money(found.own),
        mita_suggestions=money(found.suggested),
        covered_by_new_budget=money(found.covered_by_new_plan),
        for_user_to_decide=money(found.for_user_to_decide),
        say=shortfall_sentence(found, year, month, ctx.currency),
        question=shortfall_question(found, year, month),
    )


def less_to_spend(ctx: UserContext, found: Optional[MonthMoney]) -> dict:
    """Why the budgets have less to spend than their own amounts, the same in
    every answer that lists them: the figures, reason by reason, and the one
    sentence (``today_words.reason_sentence``)."""
    if found is None:
        return {}
    return dict(
        used_elsewhere=money(found.used_elsewhere),
        used_elsewhere_because=[
            LessToSpendOut(
                code=cause.code,  # type: ignore[arg-type]
                amount=money(cause.amount),
                lines=[
                    LessToSpendLineOut(
                        category=line,
                        category_label=category_label(line, found.names),
                        amount=money(amount),
                    )
                    for line, amount in cause.lines
                ],
            )
            for cause in found.causes
        ],
        used_elsewhere_say=reason_sentence(found, ctx.currency),
    )


def line_money(limit: Decimal, found: Optional[LineMoney]) -> dict:
    """A budget's own amount and what can still be spent on it."""
    return dict(
        limit=money(limit),
        available=optional_money(found.available if found is not None else None),
        adjustment=optional_money(found.adjustment if found is not None else None),
    )


def _lowered_notes(ctx: UserContext, month) -> List[str]:
    """What MITA lowered of its own when it opened the month (``income_fit``):
    said for as long as the month has it. ``month``: any view of one."""
    if not month.lowered:
        return []
    changed = ", ".join(
        f"{category_label(line)} {say_money(x.before, ctx.currency)} → "
        f"{say_money(x.after, ctx.currency)}"
        for line, x in sorted(
            month.lowered.items(), key=lambda item: category_label(item[0])
        )
    )
    return [
        f"MITA opened {say_month(month.year, month.month)} from the month before, "
        "whose budget the income did not cover, and lowered only what it had "
        f"suggested itself: {changed}. No payment, savings target or limit of the "
        "user's was changed."
    ]


def profile_out(ctx: UserContext) -> ProfileOut:
    return ProfileOut(
        id=profile_id(ctx.user_id),
        name=(ctx.name or "").strip() or None,
        nickname=mask_email(ctx.email),
    )


MERCHANT_FILTER_NOTE = (
    "Only this user's own recorded expenses were searched, by the merchant text "
    "they entered. MITA cannot see other people's accounts, so a person's name "
    "matches only expenses this user recorded with that name."
)

REDISTRIBUTION_NOTE = (
    "Planned amounts include {moved} that MITA's automatic redistribution moved "
    "between categories this month to cover spending above a day's plan; the plan "
    "total is unchanged."
)


def transaction_ref(keys: DataKeys, ctx: UserContext, transaction_id) -> str:
    return keys.transaction_ref(ctx.user_id, transaction_id)


def _named(names: Sequence[str]) -> str:
    return " and ".join([", ".join(names[:-1]), names[-1]] if names[1:] else names)


def asked_category_notes(asked: Optional[AskedCategory]) -> List[str]:
    """Which of the user's own lines a question by category counted, and
    which it could not."""
    if asked is None:
        return []
    notes = []
    if asked.own:
        lines = "lines" if asked.own[1:] else "line"
        notes.append(
            "Counts expenses recorded on the user's own budget "
            f"{lines} {_named([category_label(key) for key in asked.own])} as well."
        )
    for key, replaces in asked.wider:
        others = [category_label(code) for code in replaces if code not in asked.codes]
        notes.append(
            f"Expenses recorded on the user's own line {category_label(key)} are "
            f"not in these figures: it also covers {_named(others)}, and MITA "
            "cannot tell them apart. Without a category that line is listed by itself."
        )
    return notes


def transactions_out(
    ctx: UserContext,
    start,
    end,
    page: LedgerPage,
    *,
    keys: DataKeys,
    next_cursor: Optional[str] = None,
    merchant_filter: Optional[str] = None,
    category_filter: Optional[AskedCategory] = None,
) -> TransactionsOut:
    notes = _currency_notes(ctx, page.other_currencies)
    notes += asked_category_notes(category_filter)
    if page.matching_count == 0:
        notes.append("No expenses are recorded in MITA for this range and filter.")
    if merchant_filter:
        notes.append(MERCHANT_FILTER_NOTE)
    return TransactionsOut(
        start_date=start,
        end_date=end,
        currency=ctx.currency,
        transactions=[
            TransactionOut(
                ref=transaction_ref(keys, ctx, e.transaction_id),
                date=e.day,
                amount=money(e.amount),
                currency=e.currency,
                category=e.category,
                category_label=category_label(e.category),
                merchant=e.merchant,
                one_off=e.one_off,
                included_in_balance=e.included_in_balance,
            )
            for e in page.entries
        ],
        returned_count=len(page.entries),
        matching_count=page.matching_count,
        matching_total=money(page.matching_total),
        has_more=page.has_more,
        next_cursor=next_cursor if page.has_more else None,
        timezone=ctx.timezone,
        notes=notes,
    )


def _category_spend(
    items: Sequence[CategoryTotal], grand_total: Decimal
) -> List[CategorySpendOut]:
    return [
        CategorySpendOut(
            category=item.category,
            category_label=category_label(item.category),
            total=money(item.total),
            transaction_count=item.count,
            share_percent=(
                percent(item.total, grand_total) if grand_total > 0 else "0.0"
            ),
        )
        for item in items
    ]


def spending_breakdown_out(
    ctx: UserContext, start, end, totals: Sequence[CategoryTotal], others: Sequence[str]
) -> SpendingBreakdownOut:
    grand_total = sum((t.total for t in totals), ZERO)
    return SpendingBreakdownOut(
        start_date=start,
        end_date=end,
        currency=ctx.currency,
        total_spent=money(grand_total),
        transaction_count=sum(t.count for t in totals),
        categories=_category_spend(totals, grand_total),
        notes=_currency_notes(ctx, others),
    )


def financial_summary_out(
    ctx: UserContext, status: BudgetStatus, totals: Sequence[CategoryTotal]
) -> FinancialSummaryOut:
    _, last = month_days(status.year, status.month)
    elapsed = days_elapsed(ctx, status.year, status.month)
    spent = sum((t.total for t in totals), ZERO)
    planned = status.total_planned if status.plan_generated else None
    return FinancialSummaryOut(
        year=status.year,
        month=status.month,
        month_position=status.position,  # type: ignore[arg-type]
        currency=ctx.currency,
        stated_monthly_income=optional_money(ctx.stated_monthly_income),
        plan_status="generated" if status.plan_generated else "not_generated",
        planned_total=optional_money(planned),
        spent_total=money(spent),
        remaining_total=optional_money(
            planned - spent if planned is not None else None
        ),
        left_to_spend=_left(status.forecast),
        income_shortfall=income_shortfall_out(
            ctx, status.forecast, status.year, status.month
        ),
        transaction_count=sum(t.count for t in totals),
        top_categories=_category_spend(list(totals)[:3], spent),
        days_in_month=last.day,
        days_elapsed=elapsed,
        notes=_plan_notes(ctx, status.plan_generated)
        + _currency_notes(ctx, status.other_currencies),
    )


def _everyday_today(status: BudgetStatus) -> Decimal:
    """What today's rows leave for everyday spending, never more than the
    month has."""
    left = status.today.everyday_planned - status.today.everyday_spent
    if status.forecast is None:
        return left
    return min(left, max(Decimal("0.00"), status.forecast.left_to_spend))


def _left(forecast: Optional[ForecastResult]) -> Optional[str]:
    return money(forecast.left_to_spend) if forecast is not None else None


def _category_state(planned: Decimal, spent: Decimal, budgeted: bool = True) -> str:
    if planned > 0 and budgeted:
        return "over_budget" if spent > planned else "within_budget"
    return "unplanned_spending" if spent > 0 else "not_started"


def _money_of(month, line: str) -> Optional[LineMoney]:
    return month.money.lines.get(line) if month.money is not None else None


def budget_status_out(ctx: UserContext, status: BudgetStatus) -> BudgetStatusOut:
    # Without a saved plan MITA knows what was spent, never what is left of a
    # budget it does not have: no planned or remaining figure is a zero (the
    # brief of 2026-12-18, C5 — "-360.00" read like an overspend).
    has_plan = status.plan_generated

    def planned_money(value: Decimal) -> Optional[str]:
        return money(value) if has_plan else None

    today = None
    if status.today is not None:
        today = DayBudgetOut(
            date=status.today.day,
            planned=planned_money(status.today.planned),
            spent=money(status.today.spent),
            remaining=planned_money(status.today.planned - status.today.spent),
            everyday_planned=planned_money(status.today.everyday_planned),
            everyday_spent=money(status.today.everyday_spent),
            everyday_remaining=planned_money(_everyday_today(status)),
        )
    return BudgetStatusOut(
        year=status.year,
        month=status.month,
        month_position=status.position,  # type: ignore[arg-type]
        currency=ctx.currency,
        plan_status="generated" if has_plan else "not_generated",
        total_planned=planned_money(status.total_planned),
        total_spent=money(status.total_spent),
        total_remaining=planned_money(status.total_planned - status.total_spent),
        left_to_spend=_left(status.forecast),
        income_shortfall=income_shortfall_out(
            ctx, status.forecast, status.year, status.month
        ),
        **less_to_spend(ctx, status.money),
        categories=[
            CategoryBudgetOut(
                category=c.category,
                category_label=c.label or category_label(c.category),
                category_codes=list(c.codes) or [c.category],
                planned=planned_money(c.planned),
                spent=money(c.spent),
                remaining=planned_money(c.remaining),
                **(
                    line_money(c.limit, _money_of(status, c.category))
                    if has_plan
                    else {}
                ),
                percent_used=(
                    percent(c.spent, c.planned)
                    if c.planned > 0 and c.budgeted
                    else None
                ),
                state=_category_state(  # type: ignore[arg-type]
                    c.planned, c.spent, c.budgeted
                ),
                source=c.source,  # type: ignore[arg-type]
            )
            for c in status.categories
        ],
        today=today,
        notes=_plan_notes(ctx, status.plan_generated)
        + _lowered_notes(ctx, status)
        + _currency_notes(ctx, status.other_currencies)
        + (
            [REDISTRIBUTION_NOTE.format(moved=money(status.redistributed))]
            if status.redistributed > 0
            else []
        ),
    )


FORECAST_METHOD = (
    "Linear projection from MITA's forecast engine: spent so far divided by days "
    "elapsed (in the user's timezone), extended over the rest of the month, compared "
    "with the month's plan. Two figures a day come from what is left to spend and are "
    "never mixed: average_from_today spreads it over today and the days after it; "
    "safe_daily_limit is what each day AFTER today may cost if nothing more is spent "
    "today. Neither counts as spendable the money "
    "the plan sets aside for savings, goals or investments (savings_set_aside) or the "
    "money the month's bills still need (commitments_reserved: each commitment line's "
    "reviewed plan, or its saved regular payments due this month when more, minus what "
    "the expenses linked to that saved payment paid). A saved payment is paid only by "
    "an expense linked to it (obligation_ref): spending in the same category never "
    "pays it. A rent, mortgage or utilities line with no saved payment behind it is "
    "settled by what is recorded on it. Nothing the plan holds beyond the monthly "
    "income on file (not_covered_by_income) counts as money to spend, and a plan "
    "that asks for more than the income (income_shortfall) is never on_track."
)


def _projection_notes(ctx, forecast):
    result = forecast.result
    p = result.projection
    if not p:
        return _bills_in_pace_notes(ctx, forecast) + _begun_notes(ctx, forecast)
    notes = [
        f"{p.observed_days} calendar days observed, including today so far. Bills already paid and one-off expenses are counted once. Remaining dated purchases cost {say_money(p.scheduled,ctx.currency)}."
    ]
    if "short_observation" in p.causes:
        notes.append(
            "The plan has at most three days of history. Wait before judging its pace."
        )
    if "confirm_repeat" in p.causes:
        notes.append(
            f"Should any of the {say_money(p.uncertain,ctx.currency)} in unclassified purchases repeat? If they all repeat at this pace the closing budget would be {say_money(p.scenario_balance,ctx.currency)}."
        )
    elif "no_routine_history" in p.causes:
        notes.append("No confirmed recurring spending history yet.")
    if p.insufficient:
        notes.append(
            "This is a scenario based on known costs. A known funding gap still applies."
        )
    return notes


def forecast_out(
    ctx: UserContext, forecast: MonthForecast, others: Sequence[str]
) -> ForecastOut:
    _, last = month_days(forecast.year, forecast.month)
    result = forecast.result
    common = dict(
        year=forecast.year,
        month=forecast.month,
        month_position=forecast.position,
        currency=ctx.currency,
        method=(
            "Confirmed daily pace since plan start plus remaining scheduled costs. The closing balance protects bills and savings."
            if result and result.projection
            else FORECAST_METHOD
        ),
        days_in_month=last.day,
    )
    if result is None:
        elapsed = days_elapsed(ctx, forecast.year, forecast.month)
        return ForecastOut(
            **common,
            plan_status="not_generated",
            status=None,
            # what was spent is a fact with or without a plan (C5)
            total_spent=optional_money(forecast.spent_total),
            days_elapsed=elapsed,
            # Same convention as compute_forecast: today counts as elapsed.
            days_remaining=last.day - elapsed,
            categories_at_risk=[],
            notes=_plan_notes(ctx, False) + _currency_notes(ctx, others),
        )
    return ForecastOut(
        **common,
        plan_status="generated",
        status=result.status,
        income_shortfall=income_shortfall_out(
            ctx, result, forecast.year, forecast.month
        ),
        days_elapsed=result.days_elapsed,
        days_remaining=result.days_remaining,
        total_planned=money(result.total_planned),
        total_spent=money(result.total_spent),
        remaining_budget=money(result.remaining_budget),
        savings_set_aside=money(result.savings_set_aside),
        commitments_reserved=money(result.commitments_reserved),
        current_daily_pace=money(result.current_daily_pace),
        safe_daily_limit=optional_money(result.safe_daily_limit),
        days_left=result.days_left,
        average_from_today=optional_money(result.average_from_today),
        not_covered_by_income=money(result.not_covered),
        left_to_spend=money(result.left_to_spend),
        projected_month_end_spend=money(result.projected_month_end_spend),
        projected_month_end_balance=money(result.projected_month_end_balance),
        categories_at_risk=[
            CategoryRiskOut(
                category=c.category,
                category_label=category_label(c.category),
                monthly_planned=money(c.monthly_planned),
                monthly_spent=money(c.monthly_spent),
                daily_pace=money(c.daily_pace),
                planned_per_day=money(c.planned_per_day),
                pace_ratio=money(c.overspend_ratio),
                days_until_exhausted=c.days_until_exhausted,
            )
            for c in forecast.at_risk
        ],
        notes=_projection_notes(ctx, forecast)
        + _lowered_notes(ctx, forecast)
        + _currency_notes(ctx, others),
    )


def _bills_in_pace_notes(ctx: UserContext, forecast: MonthForecast) -> List[str]:
    """A warning that comes from bills already paid (``plan.EverydayPace``):
    what is true instead. A month the income does not cover has a reason of its
    own to warn."""
    result, pace = forecast.result, forecast.everyday
    if (
        pace is None
        or pace.bills <= 0
        or result.status not in ("warning", "danger")
        or result.income_shortfall is not None
    ):
        return []
    said = (
        "status, current_daily_pace and the projection count the "
        f"{say_money(pace.bills, ctx.currency)} of bills paid so far as if they were "
        "paid again on every day ahead: do not quote them. "
    )
    if result.left_to_spend <= 0:
        return [said + "What counts is that nothing is left to spend this month."]
    left = say_money(result.left_to_spend, ctx.currency)
    until = (
        "to the end of the month"
        if pace.lasts_through is None
        else f"through {say_day(pace.lasts_through)}"
    )
    if pace.a_day <= 0:
        return [
            f"{said}Nothing but bills is recorded so far, and {left} is left to spend "
            "to the end of the month: tell the user that."
        ]
    return [
        f"{said}Everyday spending is {say_money(pace.a_day, ctx.currency)} a day so "
        f"far, and at that pace the {left} left to spend lasts {until}: tell the "
        "user that."
    ]


def _begun_notes(ctx: UserContext, forecast: MonthForecast) -> List[str]:
    """A plan begun mid-month with nothing recorded before it: the projection
    counts the days before it as days without spending. Nothing to say before
    anything is recorded."""
    if forecast.begun is None or not forecast.pace_since_begun:
        return []
    began = say_day(forecast.begun)
    return [
        f"This plan began on {began} and MITA knows no spending before it, while "
        "current_daily_pace and the projection count the days from the 1st, so they "
        f"read low. Since {began} the spending is "
        f"{say_money(forecast.pace_since_begun, ctx.currency)} a day: use that when "
        "the user asks how fast they spend."
    ]


def _goal_projection(goal: GoalView) -> Optional[GoalProjectionOut]:
    f = goal.forecast
    if f is None:
        return None
    if f.remaining <= 0:
        basis = "funded"
        on_track: Optional[bool] = True
    elif f.target_date is None:
        # The engine reports on_track=False here; with no deadline there is
        # nothing to be on or off track against.
        basis = "no_target_date"
        on_track = None
    elif f.months_remaining is not None and f.months_remaining <= 0:
        basis = "target_date_passed"
        on_track = False
    else:
        basis = "monthly_contribution"
        on_track = f.on_track
    return GoalProjectionOut(
        basis=basis,  # type: ignore[arg-type]
        on_track=on_track,
        months_remaining=(
            None if f.months_remaining is None else money(f.months_remaining)
        ),
        required_monthly_contribution=optional_money(f.required_monthly_contribution),
        projected_saved_by_target_date=optional_money(f.projected_saved),
        shortfall=optional_money(f.shortfall) if basis != "no_target_date" else None,
    )


def goals_out(ctx: UserContext, goals: Sequence[GoalView]) -> GoalsOut:
    items = []
    for g in goals:
        remaining = max(g.target_amount - g.saved_amount, ZERO)
        progress = (
            min(Decimal(g.saved_amount) / g.target_amount * 100, Decimal(100))
            if g.target_amount > 0
            else Decimal(0)
        )
        items.append(
            GoalOut(
                title=g.title,
                category=g.category,
                category_label=goal_label(g.category),
                status=g.status,  # type: ignore[arg-type]
                priority=g.priority,
                target_amount=money(g.target_amount),
                saved_amount=money(g.saved_amount),
                remaining_amount=money(remaining),
                progress_percent=str(progress.quantize(TENTH, rounding=ROUND_HALF_UP)),
                monthly_contribution=optional_money(g.monthly_contribution),
                target_date=g.target_date,
                projection=_goal_projection(g),
            )
        )
    notes = []
    if any(
        g.status == "active" and g.monthly_contribution is None and g.target_date
        for g in goals
    ):
        notes.append(
            "Goals without a monthly contribution are projected with a contribution of 0."
        )
    return GoalsOut(currency=ctx.currency, goals=items, notes=notes)


def recurring_out(ctx: UserContext, view: RecurringView, keys) -> RecurringOut:
    def scheduled(item) -> ScheduledExpenseOut:
        return ScheduledExpenseOut(
            obligation_ref=keys.obligation_ref(ctx.user_id, item.obligation_id),
            category=item.category,
            category_label=category_label(item.category),
            amount=money(item.amount),
            merchant=item.merchant,
            due_date=item.next_date,
            recurrence=item.recurrence,
            due_this_month=[
                DueThisMonthOut(
                    due_date=due.day,
                    amount=money(due.amount),
                    paid=money(due.paid),
                    outstanding=money(max(ZERO, due.amount - due.paid)),
                )
                for due in item.due_this_month
            ],
            reliability=item.reliability,
            saved_in={"app": "mita_app", "chatgpt": "chatgpt"}.get(
                item.origin or "", "unknown"
            ),
            ends_on=item.ends_on,
        )

    return RecurringOut(
        currency=ctx.currency,
        scheduled_recurring=[scheduled(i) for i in view.scheduled_recurring],
        upcoming_one_time=[scheduled(i) for i in view.upcoming_one_time],
        marked_recurring=[
            MarkedRecurringOut(
                label=(
                    category_label(m.category) if m.label == m.category else m.label
                ),
                category=m.category,
                category_label=category_label(m.category),
                last_amount=money(m.last_amount),
                last_date=m.last_date,
                occurrences_in_lookback=m.occurrences,
            )
            for m in view.marked_recurring
        ],
        lookback_start_date=view.lookback_start,
        inferred=[],
        notes=[
            "Only expenses the user scheduled or marked as recurring are listed. "
            "MITA does not detect subscriptions automatically.",
            "A saved payment counts as paid only through expenses recorded with "
            "its obligation_ref; MITA never matches it by category or amount.",
            "A payment marked unconfirmed was saved before MITA kept who "
            "confirmed what (or from an unknown source): ask once whether it is "
            "still current — review_recurring_expense (confirm, correct, "
            "change_from, not_mine, stop_from).",
        ],
    )


# --- the financial calendar ---------------------------------------------------

CALENDAR_METHOD = (
    "A date holds four different things, never merged: expenses recorded on it "
    "(in the user's timezone), saved bills due on it, planned purchases the "
    "user's stated pattern puts on it — bills and planned purchases are what is "
    "scheduled for the date (planned_scheduled) — and nothing else. A flexible "
    "budget is a monthly limit with no dates: its amount, spending, remainder and "
    "average left per day are on its line in categories, and the share of it the "
    "plan rows keep on a date (planned_flexible) is bookkeeping, never a plan, a "
    "purchase or a limit for that date. When the user turns on the calendar's "
    "daily average (off by default), it shows the flexible budgets' average left "
    "per day (summary.flexible_per_day; a flexible line's left_per_day when "
    "filtered to it) on today and each date ahead as a "
    "separate, labeled layer: an arithmetic average of what is left, not a "
    "personalized recommendation, never added to planned_scheduled or "
    "scheduled_after_today and never taken from left_to_spend. Plan lines are "
    "grouped as in the "
    "summary: bills (rent, mortgage and utilities lines, and the categories of "
    "saved regular payments that belong to the month), money set aside (savings, "
    "goals, investments — never spendable) and everyday spending. A day's state "
    "compares everyday spending with what is scheduled on that date; spending "
    "from a flexible budget inside its monthly limit is never over. Future dates "
    "show what is scheduled, never a forecast. left_to_spend leaves out money set "
    "aside, what bills not yet recorded still need (commitments_reserved) and what "
    "the monthly income does not cover (not_covered_by_income). A budget has ONE "
    "amount to spend, available: limit minus spent plus adjustment, where the "
    "adjustment is what other spending, the bills or the income took from it (or "
    "other budgets cover for it); the reason is said once, used_elsewhere_say. "
    "Two averages are never mixed: average_from_today spreads what is left over "
    "today and the days after it; average_per_day is the forecast engine's figure "
    "for each day after today if nothing more is spent today. Neither is a budget "
    "for a particular date."
)
NOTE_COMMITMENTS_RESERVED = (
    "{amount} {currency} is held for bills not paid in MITA yet; it is not part of "
    "left_to_spend or of any average a day. Only an expense recorded as paying a bill "
    "(obligation_ref) releases it — other spending in the same category does not."
)
NOTE_BILLS_OUTSIDE_PLAN = (
    "{count} saved payment(s) this month fall on a category with no money in this "
    "month's plan, so the plan does not cover them."
)
NOTE_MONTH_ENDED = "The month has ended, so there is no daily average for it."

# The component-only month payload (``_meta["mita/calendar"]``). Version 2
# (MCP 2.10.0, component v4): ``day_lines`` carry what is scheduled on a date,
# never a flexible budget's stored share. A component written for another
# version refuses the payload instead of drawing it with the wrong meaning.
# Version 3 (2.11 economic personalization, component v6): the month carries
# ``suggestions`` — drawn as a mark on a date and a list in its detail, never
# as a date's amount.
WIDGET_PAYLOAD_VERSION = 3


def calendar_summary_out(
    ctx: UserContext, cal: CalendarMonth, averages: bool = False
) -> CalendarSummaryOut:
    """The month's summary. ``averages``: the averages a day
    (``average_from_today``, ``average_per_day``, ``flexible_per_day``) only when
    the user asked for
    an average, or for the component (its "Daily average" switch, off by
    default); otherwise null — never a budget divided by days by default
    (owner brief 2026-12-20, §1)."""
    planned = cal.plan_generated
    flexible_day = cal.flexible_per_day if planned and averages else None
    forecast = cal.forecast
    month_open = cal.position != "past"
    own = cal.money.lines if cal.money is not None else None
    return CalendarSummaryOut(
        stated_monthly_income=optional_money(cal.stated_income),
        total_planned=money(cal.total_planned) if planned else None,
        commitments_planned=money(cal.commitments_planned) if planned else None,
        set_aside_planned=money(cal.set_aside_planned) if planned else None,
        everyday_planned=money(cal.everyday_planned) if planned else None,
        total_spent=money(cal.total_spent),
        commitments_spent=money(cal.commitments_spent),
        everyday_spent=money(cal.everyday_spent),
        total_remaining=(
            money(cal.total_planned - cal.total_spent) if planned else None
        ),
        savings_set_aside=(
            money(forecast.savings_set_aside) if forecast is not None else None
        ),
        not_covered_by_income=(
            money(forecast.not_covered) if forecast is not None else None
        ),
        left_to_spend=_left(forecast),
        average_per_day=(
            optional_money(forecast.safe_daily_limit)
            if forecast is not None and month_open and averages
            else None
        ),
        average_from_today=(
            optional_money(forecast.average_from_today)
            if forecast is not None and month_open and averages
            else None
        ),
        days_elapsed=sum(1 for d in cal.days if d.kind != "future"),
        days_remaining=sum(1 for d in cal.days if d.kind == "future"),
        days_left=cal.days_left,
        budgets_own_left=(
            money(sum((max(ZERO, x.limit - x.spent) for x in own.values()), ZERO))
            if own is not None
            else None
        ),
        **less_to_spend(ctx, cal.money),
        income_not_in_plan=optional_money(cal.income_not_in_plan),
        income_say=income_sentence(cal, ctx.currency),
        commitments_reserved=(
            money(forecast.commitments_reserved)
            if planned and forecast is not None
            else None
        ),
        planned_after_today=(
            money(cal.planned_after_today) if planned and month_open else None
        ),
        scheduled_after_today=(
            money(cal.scheduled_after_today) if planned and month_open else None
        ),
        bills_due_after_today=money(cal.bills_due_after_today),
        flexible_left=(
            money(cal.flexible_left) if planned and cal.flexible_lines else None
        ),
        flexible_per_day=optional_money(flexible_day),
        flexible_per_day_rounded=(
            str(flexible_day.quantize(Decimal("1"), ROUND_HALF_UP))
            if flexible_day is not None
            else None
        ),
        flexible_per_day_capped=(
            cal.flexible_per_day_capped if planned and averages else None
        ),
    )


def _calendar_notes(ctx: UserContext, cal: CalendarMonth) -> List[str]:
    notes = _plan_notes(ctx, cal.plan_generated)
    if cal.plan_generated and cal.position != "past":
        reserved = cal.forecast.commitments_reserved if cal.forecast else ZERO
        if reserved > ZERO:
            notes.append(
                NOTE_COMMITMENTS_RESERVED.format(
                    amount=money(reserved), currency=ctx.currency
                )
            )
        outside = sum(1 for b in cal.bills if not b.in_plan)
        if outside:
            notes.append(NOTE_BILLS_OUTSIDE_PLAN.format(count=outside))
    if cal.plan_generated and cal.position == "past":
        notes.append(NOTE_MONTH_ENDED)
    notes.extend(_lowered_notes(ctx, cal))
    return notes + _currency_notes(ctx, cal.other_currencies)


def _purchase_out(p) -> CalendarPurchaseOut:
    return CalendarPurchaseOut(
        category=p.line,
        date=p.day,
        planned=money(p.planned),
        spent=money(p.spent),
        paid=money(p.paid),
        paid_on=[
            CalendarPaymentOut(date=day, amount=money(amount))
            for day, amount in p.paid_on
        ],
        proposed=p.proposed,
    )


def _day_out(cal: CalendarMonth, day) -> CalendarDayOut:
    begun = day.kind != "future"
    return CalendarDayOut(
        date=day.day,
        day_kind=day.kind,  # type: ignore[arg-type]
        state=day.status,  # type: ignore[arg-type]
        planned=money(day.planned),
        planned_everyday=money(day.planned_everyday),
        set_aside=money(day.set_aside),
        spent=money(day.spent) if begun else None,
        spent_everyday=money(day.spent_everyday) if begun else None,
        everyday_left=optional_money(day.everyday_left),
        planned_scheduled=money(day.planned_scheduled),
        still_to_come=optional_money(cal.still_to_come(day)),
        planned_scheduled_everyday=money(day.scheduled_everyday),
        planned_flexible=money(day.planned_flexible),
        moved_by_payments=money(day.moved_by_payments),
        purchases=[_purchase_out(p) for p in day.purchases],
        paid_here=[
            PaidHereOut(
                category=x.purchase.line,
                category_label=category_label(x.purchase.line),
                planned_for=x.purchase.day,
                planned=money(x.purchase.planned),
                amount=money(x.amount),
            )
            for x in day.paid_here
        ],
    )


def _line_out(cal: CalendarMonth, line, averages: bool = False) -> CalendarLineOut:
    per_day, per_week = line.guidance() if averages else (None, None)
    flexible = line.spending_type == "flexible"
    analytics = flexible and averages
    return CalendarLineOut(
        category=line.key,
        category_label=line.label,
        category_codes=list(line.codes),
        group=line.group,  # type: ignore[arg-type]
        planned=money(line.planned),
        spent=money(line.spent),
        remaining=money(line.remaining),
        **(line_money(line.limit, line.money) if cal.plan_generated else {}),
        source=line.source,  # type: ignore[arg-type]
        replaces=list(line.replaces),
        also_counts=list(line.also_counts),
        spending_type=line.spending_type,  # type: ignore[arg-type]
        pattern=line.pattern,
        purchases=[_purchase_out(p) for p in line.purchases],
        next_purchase=(
            _purchase_out(line.next_purchase) if line.next_purchase else None
        ),
        left_per_day=optional_money(per_day),
        left_per_day_rounded=(
            str(per_day.quantize(Decimal("1"), ROUND_HALF_UP))
            if per_day is not None
            else None
        ),
        left_per_week=optional_money(per_week),
        purchase_dates_stated=(
            line.purchase_dates_stated if line.spending_type == "planned" else None
        ),
        pace_per_day=optional_money(line.pace_per_day if analytics else None),
        planned_per_day=optional_money(line.planned_per_day if analytics else None),
        pace_status=line.pace_status,  # type: ignore[arg-type]
        days_until_exhausted=line.days_until_exhausted if flexible else None,
    )


def _bill_out(bill, refs: Optional[Mapping] = None) -> CalendarBillOut:
    occurrence = bill.occurrence
    return CalendarBillOut(
        date=occurrence.day,
        name=occurrence.merchant,
        obligation_ref=(refs or {}).get(occurrence.obligation_id),
        category=occurrence.category,
        category_label=category_label(occurrence.category),
        amount=money(occurrence.amount),
        recurrence=occurrence.recurrence,  # type: ignore[arg-type]
        in_plan=bill.in_plan,
        state=bill.state,  # type: ignore[arg-type]
        days_until=bill.days_until,
        paid=money(bill.paid),
        outstanding=money(bill.outstanding),
        paid_dates=list(bill.paid_on),
        reminder_from=bill.reminder_from,
    )


def obligation_refs(keys, ctx: UserContext, cal: CalendarMonth) -> dict:
    """``{saved payment id: its ob_ ref}`` for every bill the month shows."""
    return {
        bill.occurrence.obligation_id: keys.obligation_ref(
            ctx.user_id, bill.occurrence.obligation_id
        )
        for bill in list(cal.bills) + list(cal.reminders)
        if bill.occurrence.obligation_id is not None
    }


WEEKDAY_NAMES = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
# What MITA asks when it does not know how a line is spent (2.11).
CADENCE_QUESTIONS = {
    rhythm_engine.ROUTINE: (
        "How often do you usually spend on {label} (every Saturday, twice a "
        "week…), and on which days?"
    ),
    rhythm_engine.OCCASIONAL: (
        "How many times a month do you usually spend on {label}, and on which "
        "days (weekends, Fridays…)?"
    ),
    rhythm_engine.UNKNOWN: "How often do you usually spend on {label}?",
}
SUGGESTIONS_NOTE = (
    "Suggestions, not purchases or limits: each line's remaining money split "
    "over the occasions still ahead — the days the user named or MITA proposed "
    "from a frequency they stated, else their own habit (at least two purchase "
    "days in each of at least two fully recorded months). A line with no such "
    "evidence has no date: "
    "its money is held and MITA asks how the user spends it. Never more than "
    "is safe to spend (unpaid bills and savings first). Recalculated on every "
    "read; an income class or a statistic never sets a day."
)


def cadence_of(cadence, line: str, rhythm: str) -> CadenceOut:
    """A line's cadence as the tools say it, from the scheduler's."""
    label = category_label(line).lower()
    if cadence.source in (rhythm_engine.STATED, rhythm_engine.PROPOSED):
        count = cadence.occasions_per_month
        if not count:
            # the user's pattern gives no date this month (every two weeks
            # from a date after it): held, never dated by MITA
            return CadenceOut(
                rhythm=rhythm,
                source=cadence.source,
                occasions_per_month=0,
                weekdays=[WEEKDAY_NAMES[w] for w in cadence.weekdays],
                detail=(
                    "no purchase date this month: the next one the user gave is "
                    "after it, so the money is held with no date"
                ),
            )
        purchases = f"{count} purchase{'' if count == 1 else 's'} this month"
        return CadenceOut(
            rhythm=rhythm,
            source=cadence.source,
            occasions_per_month=count,
            weekdays=[WEEKDAY_NAMES[w] for w in cadence.weekdays],
            detail=(
                f"{purchases} on the days the user named"
                if cadence.source == rhythm_engine.STATED
                else f"{purchases} on dates MITA proposed from the frequency the "
                "user gave (say they are proposed)"
            ),
        )
    if cadence.source == rhythm_engine.HISTORY:
        counts = cadence.weekday_counts
        top = sorted(range(7), key=lambda w: (-counts[w], w))[:2]
        top = [w for w in top if counts[w] > 0]
        # "mostly" only when those weekdays hold most of the purchase days
        where = (
            "mostly " + " and ".join(WEEKDAY_NAMES[w] + "s" for w in top)
            if 2 * sum(counts[w] for w in top) > sum(counts)
            else "spread over the week"
        )
        return CadenceOut(
            rhythm=rhythm,
            source="history",
            occasions_per_month=cadence.occasions_per_month,
            weekdays=[WEEKDAY_NAMES[w] for w in cadence.weekdays],
            detail=(
                f"about {cadence.occasions_per_month} times a month in the user's "
                f"own records ({cadence.months_used} fully recorded months), "
                f"{where}"
            ),
        )
    if rhythm == rhythm_engine.RESERVE:
        return CadenceOut(
            rhythm=rhythm,
            source="none",
            detail=(
                "irregular spending: MITA holds the money for when it is needed, "
                "never on a date or as a daily amount"
            ),
        )
    return CadenceOut(
        rhythm=rhythm,
        source="none",
        detail=(
            "MITA does not know how often the user spends this: it holds the "
            "money with no date and suggests none"
        ),
        question=CADENCE_QUESTIONS.get(
            rhythm, CADENCE_QUESTIONS[rhythm_engine.UNKNOWN]
        ).format(label=label),
    )


def suggestions_out(cal: CalendarMonth) -> Optional[CalendarSuggestionsOut]:
    found = cal.suggestions
    if found is None:
        return None
    return CalendarSuggestionsOut(
        total=money(found.total),
        held=money(found.held),
        safe_to_spend=optional_money(found.limit),
        capped=found.capped,
        days=[
            SuggestionDayOut(
                date=day,
                items=[
                    SuggestionItemOut(
                        category=o.line,
                        category_label=category_label(o.line),
                        amount=money(o.amount),
                        source=o.source,  # type: ignore[arg-type]
                    )
                    for o in items
                ],
                total=money(sum((o.amount for o in items), ZERO)),
            )
            for day, items in found.days.items()
        ],
        lines=[
            SuggestionLineOut(
                category=line.line,
                category_label=category_label(line.line),
                remaining=money(line.remaining),
                cadence=cadence_of(line.cadence, line.line, line.rhythm),
                occasions_left=line.occasions_left,
                per_occasion=optional_money(line.per_occasion),
                suggested=money(sum((o.amount for o in line.opportunities), ZERO)),
                held=money(line.held),
                held_not_used=money(line.not_used),
                held_reason=line.held_reason,  # type: ignore[arg-type]
                began_on=(
                    cal.line_started(line.line)
                    if line.held_reason == "before_plan_start"
                    else None
                ),
                withheld=money(line.withheld),
            )
            for line in found.lines
        ],
        note=SUGGESTIONS_NOTE,
    )


WINDOWS_NOTE = (
    "Periods split a budget line's money in time; they are never a second "
    "amount, a purchase or a payment. 'MITA suggests' for source "
    "mita_proposal: a design choice by the kind of spending, which the user "
    "can accept, change (number of periods, dates, amounts), keep as a limit "
    "with no dates, or reject — set_spending_windows. A single period to the "
    "month's end is no split and needs no answer: it is what is left of the "
    "budget. Money left from a period that ended is held, not assumed still on "
    "hand."
)

WINDOW_QUESTIONS = {
    "weekly_staple": (
        "MITA suggests splitting {label} into {count} weekly periods ({amounts}). "
        "Keep them, change them, keep only a monthly limit, or reject?"
    ),
    "flexible_until_month_end": (
        "MITA suggests one period for {label} until {end} ({amounts}). Keep it, "
        "split it, keep only a monthly limit, or reject?"
    ),
    "occasional_one_period": (
        "MITA suggests one period for {label} until {end} ({amounts}). Keep it, "
        "change it, keep only a monthly limit, or reject?"
    ),
    "user_windows": "Your own periods for {label}: {amounts}. Keep them or change them?",
    "until_next_payday": (
        "MITA suggests one period for {label} per paycheck ({amounts}), each "
        "lasting until your next payday. Keep them, change them, keep only a "
        "monthly limit, or reject?"
    ),
}


def us_day(day) -> str:
    """en-US (owner override 2026-12-19): "Dec 18", never "18 Dec"."""
    return f"{day:%b} {day.day}"


# A plan begun after the 1st: MITA neither locks the earlier part of the
# month away nor assumes it was unspent — it asks (owner brief 2026-12-19,
# §3: the minimum missing cash-flow fact).
EARLIER_SPENDING_QUESTION = (
    "This month's plan began on {start}. If you already spent on {labels} "
    "this month before that without recording it, tell me roughly how much "
    "and I'll record it, so the periods hold only what is left."
)


def earlier_spending_question(windows, labels_of) -> Optional[str]:
    """The cash-flow question for a plan begun mid-month, or None: only for
    lines still on MITA's proposal with nothing recorded before the start."""
    if windows is None or windows.start is None:
        return None
    names = [
        labels_of(line.line)
        for line in windows.lines
        if line.spent_before == ZERO
        and line.decision not in ("accepted", "changed")
        and not line.stale_decision
    ]
    if not names:
        return None
    return EARLIER_SPENDING_QUESTION.format(
        start=us_day(windows.start), labels=", ".join(names)
    )


def stale_acceptance_question(windows, labels_of) -> Optional[str]:
    """For periods the user accepted that MITA's proposal no longer matches
    (new paydays, a new amount for the line): ask again, never keep calling
    them accepted (independent review 2026-12-21)."""
    if windows is None:
        return None
    names = [
        labels_of(line.line)
        for line in windows.lines
        if line.stale_decision and line.decision == "accepted"
    ]
    if not names:
        return None
    return (
        f"MITA's periods for {', '.join(names)} changed since the user accepted "
        "them (the plan or the paydays changed): they are MITA's proposal again "
        "— show the new ones and ask whether to keep them."
    )


def plan_revision(cal: CalendarMonth) -> str:
    raw = "|".join(
        f"{line.key}={line.planned}"
        for line in sorted(cal.lines, key=lambda item: item.key)
    )
    return "rev_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def _stale_prefix(line, label: str) -> str:
    """Why MITA proposes again for a line the user had answered for."""
    if not line.stale_decision:
        return ""
    if line.decision == "accepted":
        return (
            f"The periods the user accepted for {label} changed (the plan or the "
            "paydays changed), so they are MITA's proposal again: ask before "
            "treating them as accepted. "
        )
    return (
        f"The user's own periods for {label} no longer add up to the line (the "
        "plan changed), so MITA proposes again. "
    )


def windows_out(ctx: UserContext, cal: CalendarMonth) -> Optional[CalendarWindowsOut]:
    found = getattr(cal, "windows", None)
    if found is None:
        return None
    today = cal.today
    items = []
    lines = []
    for line in found.lines:
        label = category_label(line.line)
        for w in line.windows:
            items.append(
                WindowOut(
                    window_id=w.window_id,
                    line=w.line,
                    line_label=label,
                    local_start=w.start,
                    local_end=w.end,
                    currency=ctx.currency,
                    original_allocation=money(w.original_allocation),
                    spent_in_window=money(w.spent),
                    remaining=money(w.available),
                    over=money(w.over),
                    status=w.status,  # type: ignore[arg-type]
                    source=w.source,  # type: ignore[arg-type]
                    confidence="user_set" if w.source == "user_changed" else "low",
                    rationale_code=w.rationale_code,  # type: ignore[arg-type]
                    limiting_factor=w.limiting_factor,  # type: ignore[arg-type]
                    active_today=w.contains(today),
                )
            )
        amounts = ", ".join(
            f"{us_day(w.start)}–{us_day(w.end)} {money(w.original_allocation)}"
            for w in line.windows
        )
        open_windows = [w for w in line.windows if w.status != "closed"]
        nothing_to_ask = not line.stale_decision and (
            line.available <= ZERO
            or any(is_rest_of_month(w, line) for w in open_windows)
        )
        lines.append(
            WindowLineOut(
                line=line.line,
                line_label=label,
                planned=money(line.planned),
                spent=money(line.spent),
                remaining=money(line.remaining),
                available_in_windows=money(line.available),
                held=money(line.held),
                from_ended_periods=money(line.carried),
                withheld=money(line.withheld),
                over_by=money(line.over_by),
                spent_before_start=money(line.spent_before),
                # a stale answer is no longer applied: MITA proposes again
                decision=(  # type: ignore[arg-type]
                    None
                    if line.stale_decision
                    or line.decision not in ("accepted", "changed")
                    else line.decision
                ),
                stale_decision=line.stale_decision,
                rationale_code=line.rationale_code,  # type: ignore[arg-type]
                question=(
                    ""
                    if nothing_to_ask
                    else _stale_prefix(line, label)
                    + WINDOW_QUESTIONS[line.rationale_code].format(
                        label=label,
                        count=len(line.windows),
                        amounts=amounts + f" {ctx.currency}",
                        end=(us_day(line.windows[-1].end) if line.windows else ""),
                    )
                ),
            )
        )
    return CalendarWindowsOut(
        generated_as_of=today,
        plan_revision=plan_revision(cal),
        available_today=money(sum((w.available for w in found.on(today)), ZERO)),
        items=items,
        lines=lines,
        limit_only=list(found.limit_only),
        rejected=list(found.rejected),
        plan_started_on=found.start,
        earlier_spending_question=earlier_spending_question(found, category_label),
        note=WINDOWS_NOTE,
    )


def highlights_out(ctx: UserContext, cal: CalendarMonth) -> List[HighlightOut]:
    labels = {line.key: line.label for line in cal.lines}
    return [
        HighlightOut(
            kind=h.kind,  # type: ignore[arg-type]
            category=h.line,
            category_label=labels.get(h.line, h.line),
            amount=money(h.amount),
            when=h.when,
            limit=money(h.limit),
            spent=money(h.spent),
            over=money(h.over),
            date=h.day,
            until=h.until,
            detail=h.detail,
            pace=h.pace,
            question=h.question,
        )
        for h in highlights(cal, ctx.currency)
    ]


def ahead_out(cal: CalendarMonth, averages: bool = False) -> Optional[AheadOut]:
    found = ahead(cal)
    if found is None:
        return None

    def events(items) -> List[AheadEventOut]:
        return [
            AheadEventOut(
                date=e.day,
                kind=e.kind,  # type: ignore[arg-type]
                name=e.name,
                amount=optional_money(e.amount),
                category=e.line,
                state=e.state,
                more=e.more,
            )
            for e in items
        ]

    return AheadOut(
        today=events(found.today),
        tomorrow=events(found.tomorrow),
        later=events(found.later),
        week=AheadWeekOut(
            to_date=found.week_ends,
            days=found.week_days,
            bills=money(found.week_bills),
            purchases=money(found.week_purchases),
            even_share=optional_money(found.week_even_share if averages else None),
        ),
        spent_today=money(found.spent_today),
        left_before_today=optional_money(found.left_before_today),
    )


def calendar_month_out(
    ctx: UserContext,
    cal: CalendarMonth,
    refs: Optional[Mapping] = None,
    *,
    averages: bool = False,
) -> CalendarMonthOut:
    summary = today_sentences(cal, ctx.currency)
    return CalendarMonthOut(
        cash=cal.cash,
        year=cal.year,
        month=cal.month,
        month_position=cal.position,  # type: ignore[arg-type]
        currency=ctx.currency,
        timezone=ctx.timezone,
        today=cal.today,
        plan_status="generated" if cal.plan_generated else "not_generated",
        method=CALENDAR_METHOD,
        paydays=paydays_in(cal),
        summary=calendar_summary_out(ctx, cal, averages),
        highlights=highlights_out(ctx, cal),
        ahead=ahead_out(cal, averages),
        averages="included" if averages else "omitted",
        today_summary=(
            summary if cal.plan_generated and cal.position == "current" else None
        ),
        categories=[_line_out(cal, line, averages) for line in cal.lines],
        days=[_day_out(cal, day) for day in cal.days],
        bills=[_bill_out(bill, refs) for bill in cal.bills],
        reminders=[_bill_out(bill, refs) for bill in cal.reminders],
        reminder_days=REMINDER_DAYS,
        income_shortfall=income_shortfall_out(ctx, cal.forecast, cal.year, cal.month),
        notes=_calendar_notes(ctx, cal),
        suggestions=suggestions_out(cal),
        windows=windows_out(ctx, cal),
    )


def calendar_widget_payload(
    ctx: UserContext, cal: CalendarMonth, refs: Optional[Mapping] = None
) -> dict:
    """Everything the calendar component draws, for the tool result's
    ``_meta`` (delivered to the component only, never to the model): the
    month as ``get_calendar_month`` returns it plus each date's lines.

    ``day_lines`` (version 2): per date, ``[line, scheduled, spent]`` for the
    lines with something scheduled on the date (a bill due, a planned
    purchase, a legacy line's layout, money set aside) or spent on it. A
    flexible budget has no dates, so its ``scheduled`` is always "0.00" and
    it is listed on a date only when something was spent from it there: the
    component is never handed a daily share it could draw as a purchase.
    Version 1 carried each line's stored plan row instead, flexible budgets
    included — which the category filter drew as €3.33 on every date."""
    day_lines = {}
    for day in cal.days:
        shown = [
            [line.line, money(line.scheduled), money(line.spent)]
            for line in day.lines
            if line.scheduled != ZERO or line.spent != ZERO
        ]
        if shown:
            day_lines[day.day.isoformat()] = shown
    return {
        "version": WIDGET_PAYLOAD_VERSION,
        # Version 3: the month as get_calendar_month returns it, suggestions
        # included (component v6 draws them once the model passed review).
        # the component's own copy keeps the averages for its "Daily
        # average" switch (off by default); the model's copy leaves them out
        "month": calendar_month_out(ctx, cal, refs, averages=True).model_dump(
            mode="json"
        ),
        "day_lines": day_lines,
        "bill_lines": [bill.line for bill in cal.bills],
    }


def calendar_view_out(
    ctx: UserContext,
    cal: CalendarMonth,
    *,
    focus_date,
    category: Optional[str],
    shown: str,
    notes: Sequence[str] = (),
    refs: Optional[Mapping] = None,
) -> CalendarViewOut:
    return CalendarViewOut(
        cash=cal.cash,
        year=cal.year,
        month=cal.month,
        month_position=cal.position,  # type: ignore[arg-type]
        currency=ctx.currency,
        plan_status="generated" if cal.plan_generated else "not_generated",
        focus_date=focus_date,
        category=category,
        summary=calendar_summary_out(ctx, cal),
        income_shortfall=income_shortfall_out(ctx, cal.forecast, cal.year, cal.month),
        today_summary=(
            today_sentences(cal, ctx.currency)
            if cal.plan_generated and cal.position == "current"
            else None
        ),
        reminders=[_bill_out(bill, refs) for bill in cal.reminders],
        shown=shown,
        notes=list(notes) + _calendar_notes(ctx, cal),
    )

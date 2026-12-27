"""Tool output models — published to ChatGPT as each tool's ``outputSchema``.

Money is a decimal string with exactly two fractional digits (``"1234.50"``),
never a float. Every response carries the currency the amounts are in. No
model contains an internal id, a timestamp of when the response was produced,
an email address or a free-text description the user typed.
"""

from __future__ import annotations

import datetime as dt
from typing import List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, model_serializer

Money = str  # validated by MONEY_PATTERN in tests_mcp; kept a plain alias for schema clarity
MONEY_PATTERN = r"^-?\d+\.\d{2}$"

PlanStatus = Literal["generated", "not_generated"]
MonthPosition = Literal["past", "current", "future"]
# Who decides a budget line's amount (app/mcp/categories.source_of).
LineSource = Literal["set_by_you", "calculated_by_mita", "fixed_payment", "savings"]
SOURCE_DESCRIPTION = (
    "Who decides this line's amount: set_by_you (a budget line the user named "
    "and set; its category starts with 'my:'; MITA keeps the amount exactly), "
    "calculated_by_mita (MITA's allocation rules), fixed_payment (a bill or "
    "other stated payment) or savings. Never call a calculated_by_mita line the "
    "user's choice."
)


NO_LINE_NULL = " Null when the month's budget has no line for it."


class _Out(BaseModel):
    model_config = ConfigDict(extra="forbid")


def money_field(description: str) -> object:
    return Field(description=description, pattern=MONEY_PATTERN)


NO_PLAN_NULL = (
    " Null when the month has no saved plan (plan_status not_generated): MITA "
    "then knows what was spent, never what is left of a budget it does not have."
)


class IncomeShortfallOut(_Out):
    """The month's budget asks for more than the monthly income on file. Its
    lines keep the amounts the user set, but the money for all of them is not
    there: left_to_spend says what is."""

    monthly_income: Money = money_field("The monthly income on file.")
    budget_asks_for: Money = money_field(
        "What the month asks for: bills + savings + user_budgets + " "mita_suggestions."
    )
    missing: Money = money_field("budget_asks_for minus monthly_income.")
    bills: Money = money_field(
        "The month's payments: what they ask now, or what the saved budget "
        "still holds for them when more."
    )
    savings: Money = money_field("The savings set aside, savings goals included.")
    user_budgets: Money = money_field(
        "Every other amount the user set. MITA never lowers one by itself."
    )
    mita_suggestions: Money = money_field(
        "The lines MITA suggested itself: the only ones MITA lowers."
    )
    covered_by_new_budget: Money = money_field(
        "The part of missing a new preview finds by itself, by lowering what "
        "MITA suggested."
    )
    for_user_to_decide: Money = money_field(
        "The rest of missing: only the user can find it, in a limit, a payment, "
        "the savings or the income."
    )
    say: str = Field(description="What MITA says about it. Say it as it is, first.")
    question: str = Field(
        description="What to ask next, in English: ask in the user's language."
    )


INCOME_SHORTFALL_DESCRIPTION = (
    "Not null when this month's budget asks for more than the monthly income on "
    "file (the income fell, a payment grew, a goal was added): say it first with "
    "the missing amount and offer to review the budget — never present such a "
    "budget as one that works. Null when the income covers it or is not known, "
    "for a month that has ended and without a saved budget."
)


def shortfall_field() -> object:
    return Field(default=None, description=INCOME_SHORTFALL_DESCRIPTION)


CATEGORY_LABEL_DESCRIPTION = (
    "MITA's display name for this category (app/mcp/categories.py). Show it "
    "exactly as given, translated consistently if you answer in another "
    "language; never rename or merge categories yourself. `category` is the "
    "stored code."
)


def category_label_field() -> object:
    return Field(description=CATEGORY_LABEL_DESCRIPTION)


# --- get_profile -----------------------------------------------------------


def _standard_profile_schema(schema: dict) -> None:
    """Publish exactly OpenAI's profile response schema: ``name`` is a string
    when present (absent, never null) and only ``id`` is required."""
    schema["properties"]["name"] = {
        "type": "string",
        "description": schema["properties"]["name"]["description"],
    }
    schema["required"] = ["id"]


class ProfileOut(_Out):
    """The ``openai/profile`` tool's result. OpenAI validates it against its
    standard profile schema (``id`` plus optional ``name``, ``email``,
    ``nickname``; nothing else) and an invalid response can prevent account
    connection (developers.openai.com/plugins/build/auth, "Support multiple
    accounts"). Currency and timezone are in get_setup_status and every result
    that needs them, not here."""

    model_config = ConfigDict(
        extra="forbid", json_schema_extra=_standard_profile_schema
    )

    id: str = Field(
        min_length=1,
        pattern=r"\S",
        description=(
            "Opaque MITA profile id: unique, unchanged across token refresh, "
            "reconnection and name changes, never reassigned; not the account's "
            "database id."
        ),
    )
    name: Optional[str] = Field(
        default=None,
        description="Display name the user set in MITA; omitted when none is set.",
    )
    nickname: str = Field(description="Masked e-mail address, to tell accounts apart.")

    @model_serializer(mode="wrap")
    def _omit_absent(self, handler):
        # An unset name is left out: the standard schema has no null.
        return {k: v for k, v in handler(self).items() if v is not None}


# --- list_transactions -----------------------------------------------------


REF_DESCRIPTION = (
    "Opaque reference to this expense, only for update_transaction or "
    "delete_transaction. Not meaningful to the user; do not show it."
)


class TransactionOut(_Out):
    one_off: Optional[bool] = None
    included_in_balance: Optional[bool] = None
    ref: str = Field(description=REF_DESCRIPTION)
    date: dt.date = Field(
        description="Local calendar day of the expense in the user's timezone."
    )
    amount: Money = money_field("Expense amount (positive).")
    currency: str = Field(description="Currency recorded on the transaction.")
    category: str
    category_label: str = category_label_field()
    merchant: Optional[str] = Field(description="Merchant, if the user recorded one.")


class TransactionsOut(_Out):
    start_date: dt.date
    end_date: dt.date
    currency: str = Field(
        description="The user's MITA currency; matching_total is in it."
    )
    transactions: List[TransactionOut] = Field(description="Newest first.")
    returned_count: int
    matching_count: int = Field(
        description="All transactions matching the filters in the range."
    )
    matching_total: Money = money_field(
        "Sum of every matching transaction, not only the returned page."
    )
    has_more: bool = Field(
        description="True when more matching transactions exist than were returned."
    )
    next_cursor: Optional[str] = Field(
        description=(
            "When has_more is true: pass this as `cursor` (with the same dates and "
            "filters) to get the next page. Null on the last page."
        )
    )
    timezone: str = Field(description="IANA timezone the dates are in.")
    notes: List[str]


# --- get_spending_breakdown ------------------------------------------------


class CategorySpendOut(_Out):
    category: str = Field(
        description=(
            "MITA's stored category code, as recorded (for example 'subscriptions'). "
            "Do not rename it or merge it with other categories."
        )
    )
    category_label: str = category_label_field()
    total: Money = money_field("Total spent in this category in the range.")
    transaction_count: int
    share_percent: str = Field(
        description="This category's share of total spending, one decimal place.",
        pattern=r"^\d+\.\d$",
    )


class SpendingBreakdownOut(_Out):
    start_date: dt.date
    end_date: dt.date
    currency: str
    total_spent: Money = money_field("Sum of all expenses in the range.")
    transaction_count: int
    categories: List[CategorySpendOut] = Field(description="Largest first.")
    notes: List[str]


# --- get_financial_summary -------------------------------------------------


class FinancialSummaryOut(_Out):
    year: int
    month: int
    month_position: MonthPosition
    currency: str
    stated_monthly_income: Optional[Money] = Field(
        description=(
            "Monthly income the user entered in MITA. It is self-reported, not "
            "measured from deposits. 0.00 when they said they have none now; null "
            "when they have not entered one."
        ),
        pattern=MONEY_PATTERN,
    )
    plan_status: PlanStatus
    planned_total: Optional[Money] = Field(
        description="Total budget allocated for the month. Null when no plan exists.",
        pattern=MONEY_PATTERN,
    )
    spent_total: Money = money_field("Total recorded expenses in the month.")
    remaining_total: Optional[Money] = Field(
        description="planned_total minus spent_total, savings and bills included: never what is free to spend (left_to_spend). Negative means over budget. Null without a plan.",
        pattern=MONEY_PATTERN,
    )
    left_to_spend: Optional[Money] = Field(
        default=None,
        description="get_budget_forecast left_to_spend: what is left to spend this month after savings and unpaid bills, never more than the income leaves. Null without a plan.",
        pattern=MONEY_PATTERN,
    )
    income_shortfall: Optional[IncomeShortfallOut] = shortfall_field()
    transaction_count: int
    top_categories: List[CategorySpendOut] = Field(
        description=(
            "Up to three largest spending categories, by MITA category name. Not a "
            "full breakdown: spending in any other category is not itemized here "
            "(get_spending_breakdown lists every category)."
        )
    )
    days_in_month: int
    days_elapsed: int = Field(
        description="Days of the month passed, counting today, in the user's timezone."
    )
    notes: List[str]


# --- get_budget_status -----------------------------------------------------


LIMIT_TEXT = (
    "What the budget said for this line, as the user saved it (before MITA moved "
    "anything between its own lines)."
)
AVAILABLE_TEXT = (
    "What can still be spent on this budget this month: THE amount to give when the "
    "user asks what is left on it. The budgets' available amounts add up to what "
    "the month has, so they can be added. limit - spent + adjustment = available. "
    "Null for a bill, money set aside, a month that has ended or without a plan."
)
ADJUSTMENT_TEXT = (
    "Why available is not simply limit - spent: below 0, what other spending, the "
    "bills or the income took from this budget; above 0, what the other budgets "
    "cover of its overspending. The reason is said once for the month "
    "(used_elsewhere_say), never repeated for each budget. Null with available."
)


class LessToSpendLineOut(_Out):
    category: str
    category_label: str
    amount: Money = money_field("Its part.")


class LessToSpendOut(_Out):
    """One reason the budgets have less to spend than their own amounts."""

    code: Literal["over_budget", "no_budget", "bills", "moved", "savings", "income"] = (
        Field(
            description=(
                "over_budget: a budget was overspent; no_budget: spending the budget "
                "has no line for; bills: a payment needs more than the plan holds for "
                "it; moved: MITA moved it to a line that also holds a payment (older "
                "months); savings: more went into savings than planned; income: the "
                "plan holds money the income does not cover."
            )
        )
    )
    amount: Money = money_field(
        "How much. Below 0: payments or savings that needed less than planned, "
        "which covers a part of the other reasons."
    )
    lines: List[LessToSpendLineOut] = Field(
        description="The budgets, or the spending in no budget, behind it."
    )


LESS_BECAUSE_TEXT = (
    "Why the budgets have less to spend than their own amounts, reason by reason. "
    "Empty when nothing was taken from any budget."
)
LESS_SAY_TEXT = (
    "The reason in one sentence, e.g. 'Easel went €3.00 over, so your other "
    "budgets have €3.00 less to spend.' Say it once, never for every budget, and "
    "never give another reason. Null when nothing was taken from any budget."
)


def less_field():
    return Field(
        default=None,
        description=(
            "How much less the everyday budgets can spend than limit - spent of "
            "each adds up to, because the money went elsewhere. 0.00 when each "
            "still has its own amount. Null without a plan and for a month that "
            "has ended."
        ),
        pattern=MONEY_PATTERN,
    )


class CategoryBudgetOut(_Out):
    category: str = Field(
        description=(
            "Stored code of this budget line: the plan category when the line "
            "combines a plan category with the expenses recorded for it."
        )
    )
    category_label: str = category_label_field()
    category_codes: List[str] = Field(
        description=(
            "Every stored category this line adds up — e.g. plan 'transport gas' "
            "and expenses recorded as 'gas' are one line, 'Fuel'."
        )
    )
    planned: Optional[Money] = Field(
        description=(
            "Budget allocated to this category for the month; for "
            "unplanned_spending, only what MITA moved there from other budgets "
            "to cover it." + NO_PLAN_NULL
        ),
        pattern=MONEY_PATTERN,
    )
    spent: Money = money_field("Recorded spending in this category this month.")
    remaining: Optional[Money] = Field(
        description=(
            "planned minus spent; negative means over budget. The rest of this "
            "budget's own amount, not what can still be spent: that is available."
            + NO_PLAN_NULL
        ),
        pattern=MONEY_PATTERN,
    )
    limit: Optional[Money] = Field(
        default=None, description=LIMIT_TEXT + NO_PLAN_NULL, pattern=MONEY_PATTERN
    )
    available: Optional[Money] = Field(
        default=None, description=AVAILABLE_TEXT, pattern=MONEY_PATTERN
    )
    adjustment: Optional[Money] = Field(
        default=None, description=ADJUSTMENT_TEXT, pattern=MONEY_PATTERN
    )
    percent_used: Optional[str] = Field(
        description=(
            "spent / planned × 100, one decimal place. Null when the budget has "
            "no line for it."
        ),
        pattern=r"^\d+\.\d$",
    )
    state: Literal[
        "within_budget", "over_budget", "unplanned_spending", "not_started"
    ] = Field(
        description=(
            "unplanned_spending: the user spent on something the month's budget "
            "has no line for. MITA covers it from other budgets where it can; it "
            "is not a line that is used up."
        )
    )
    source: Optional[LineSource] = Field(description=SOURCE_DESCRIPTION + NO_LINE_NULL)


class DayBudgetOut(_Out):
    date: dt.date
    planned: Optional[Money] = money_field(
        "Sum of today's spending allocations. Money set aside for savings, goals "
        "or investments is not included: it is not for spending. Bills planned "
        "for today (rent, mortgage, utilities, saved regular payments) are "
        "included and are not free to spend: see everyday_remaining. In a month "
        "with flexible budgets it also holds the share of their monthly money "
        "the plan rows keep on today: bookkeeping, not a purchase planned for "
        "today and not a limit for today (a flexible budget has no dates). A "
        "purchase planned for another date and paid today is in it too: what "
        "was planned for today is get_calendar_month days[].planned_scheduled."
    )
    spent: Money = money_field("Recorded spending today.")
    remaining: Optional[Money] = money_field(
        "planned minus spent for today." + NO_PLAN_NULL
    )
    everyday_planned: Optional[Money] = money_field(
        "Today's plan without bills and money set aside: the everyday part, as "
        "get_calendar_month has it for today (planned_everyday) — the flexible "
        "budgets' share kept on today included, which is not a limit for today."
    )
    everyday_spent: Money = money_field("Recorded spending today outside bills.")
    everyday_remaining: Optional[Money] = money_field(
        "everyday_planned minus everyday_spent: what today's plan leaves for "
        "everyday spending, never more than the month has (left_to_spend). The "
        "average a day for the rest of the month is "
        "get_budget_forecast.average_from_today."
    )


class BudgetStatusOut(_Out):
    year: int
    month: int
    month_position: MonthPosition
    currency: str
    plan_status: PlanStatus
    total_planned: Optional[Money] = Field(
        description="Total allocation for the month." + NO_PLAN_NULL,
        pattern=MONEY_PATTERN,
    )
    total_spent: Money = money_field(
        "Total recorded spending in the month (a fact, with or without a plan)."
    )
    total_remaining: Optional[Money] = Field(
        description="total_planned minus total_spent, savings and bills included: never what is free to spend (left_to_spend)."
        + NO_PLAN_NULL,
        pattern=MONEY_PATTERN,
    )
    left_to_spend: Optional[Money] = Field(
        default=None,
        description="get_budget_forecast left_to_spend: what is left to spend this month after savings and unpaid bills, never more than the income leaves — the lines' remaining can add up to more."
        + NO_PLAN_NULL,
        pattern=MONEY_PATTERN,
    )
    income_shortfall: Optional[IncomeShortfallOut] = shortfall_field()
    used_elsewhere: Optional[Money] = less_field()
    used_elsewhere_because: List[LessToSpendOut] = Field(
        default_factory=list, description=LESS_BECAUSE_TEXT
    )
    used_elsewhere_say: Optional[str] = Field(default=None, description=LESS_SAY_TEXT)
    categories: List[CategoryBudgetOut]
    today: Optional[DayBudgetOut] = Field(description="Only for the current month.")
    notes: List[str]


# --- get_budget_forecast ---------------------------------------------------


class CategoryRiskOut(_Out):
    category: str = Field(
        description="Stored code of the budget line (see get_budget_status)."
    )
    category_label: str = category_label_field()
    monthly_planned: Money = money_field(
        "Category allocation for the month; for spending with no budget line, "
        "what MITA moved there from other budgets to cover it."
    )
    monthly_spent: Money = money_field("Category spending so far.")
    daily_pace: Money = money_field(
        "Average spent per elapsed day of the days the plan covers."
    )
    planned_per_day: Money = money_field(
        "Allocation divided by the days the plan covers: the days of the month, or "
        "those from the day a plan begun mid-month was saved."
    )
    pace_ratio: str = Field(
        description="daily_pace / planned_per_day (capped at 9.99).",
        pattern=r"^\d+\.\d{2}$",
    )
    days_until_exhausted: Optional[int] = Field(
        description="Days until the category allocation runs out at the current pace; 0 if already exhausted; null if nothing is being spent."
    )


class ForecastOut(_Out):
    year: int
    month: int
    month_position: MonthPosition
    currency: str
    plan_status: PlanStatus
    status: Optional[Literal["on_track", "warning", "danger", "no_data"]] = Field(
        description="on_track: projected balance ≥ 0; warning: projected overspend under 10% of plan; danger: 10% or more; no_data: month not started or nothing planned. A plan that asks for more than the income (income_shortfall) is never on_track: warning when under 10% of it is missing, danger from 10%, also before the month starts. Null without a plan. Read method and notes. no_data also means insufficient observations to judge the pace."
    )
    income_shortfall: Optional[IncomeShortfallOut] = shortfall_field()
    method: str
    days_in_month: int
    days_elapsed: int
    days_remaining: int
    total_planned: Optional[Money] = Field(default=None, pattern=MONEY_PATTERN)
    total_spent: Optional[Money] = Field(default=None, pattern=MONEY_PATTERN)
    remaining_budget: Optional[Money] = Field(
        default=None,
        description="total_planned minus total_spent: what is left of the whole plan, including money set aside.",
        pattern=MONEY_PATTERN,
    )
    savings_set_aside: Optional[Money] = Field(
        default=None,
        description="Part of remaining_budget that the plan sets aside for savings, savings goals or investments and that is not yet used. It is not spendable, so safe_daily_limit leaves it out.",
        pattern=MONEY_PATTERN,
    )
    current_daily_pace: Optional[Money] = Field(
        default=None,
        description="Daily pace as defined in method.",
        pattern=MONEY_PATTERN,
    )
    commitments_reserved: Optional[Money] = Field(
        default=None,
        description="Part of remaining_budget that the month's bills still need. Bills are the rent, mortgage and utilities lines and the categories of saved regular payments due this month; each needs its reviewed plan — or the saved payments due on it when more — minus what is recorded under that category, never below zero. Not spendable, so safe_daily_limit leaves it out. Other plan lines, including medical insurance, are everyday money: no expense is recorded under them, so MITA cannot see them paid.",
        pattern=MONEY_PATTERN,
    )
    not_covered_by_income: Optional[Money] = Field(
        default=None,
        description="Part of the plan the monthly income on file does not cover: planned, but not money the user has, so left_to_spend leaves it out. 0.00 when the income covers the plan or is not known, and for a month that has ended.",
        pattern=MONEY_PATTERN,
    )
    left_to_spend: Optional[Money] = Field(
        default=None,
        description="remaining_budget minus not_covered_by_income minus savings_set_aside minus commitments_reserved: what is left to spend this month; on the month's last day, what is left today. Negative when the bills and savings alone need more than there is.",
        pattern=MONEY_PATTERN,
    )
    safe_daily_limit: Optional[Money] = Field(
        default=None,
        description="A forecast for the days AFTER today: left_to_spend / days_remaining, how much each of them may cost if nothing more is spent today, with the money set aside and the money the bills still need untouched. It is not the average with today in it: that is average_from_today. Null when no day is left after today (the month's last day, or a month that has ended): no future-day average exists, and left_to_spend is what remains. Negative when there is less than that left.",
        pattern=MONEY_PATTERN,
    )
    days_left: Optional[int] = Field(
        default=None,
        description="Days still to live on, today included (days_remaining + 1). Null without a plan.",
    )
    average_from_today: Optional[Money] = Field(
        default=None,
        description="left_to_spend / days_left: what is left, spread evenly over today and the days after it. THE average to give when the user asks for one, with 'today included'. Arithmetic, not advice. Null when less than nothing is left, on the month's last day, for a month that has ended or without a plan.",
        pattern=MONEY_PATTERN,
    )
    projected_month_end_spend: Optional[Money] = Field(
        default=None,
        description="Recorded spending plus the projection described in method.",
        pattern=MONEY_PATTERN,
    )
    projected_month_end_balance: Optional[Money] = Field(
        default=None,
        description="Projected remaining budget under method. Read notes for uncertain scenarios.",
        pattern=MONEY_PATTERN,
    )
    categories_at_risk: List[CategoryRiskOut] = Field(
        description=(
            "Categories spending at 1.2× or more of their planned daily rate, "
            "worst first. Spending the budget has no line for is here only while "
            "other budgets have not covered all of it. In the first two days of a plan "
            "only a category over its limit is here: it is too early to tell a pace."
        )
    )
    notes: List[str]


# --- get_goals -------------------------------------------------------------


class GoalProjectionOut(_Out):
    basis: Literal[
        "funded", "no_target_date", "target_date_passed", "monthly_contribution"
    ]
    on_track: Optional[bool] = Field(
        description="Whether saved + monthly_contribution × months left reaches the target by the target date. Null when there is no target date."
    )
    months_remaining: Optional[str] = Field(default=None, pattern=r"^\d+\.\d{2}$")
    required_monthly_contribution: Optional[Money] = Field(
        default=None, pattern=MONEY_PATTERN
    )
    projected_saved_by_target_date: Optional[Money] = Field(
        default=None, pattern=MONEY_PATTERN
    )
    shortfall: Optional[Money] = Field(default=None, pattern=MONEY_PATTERN)


class GoalOut(_Out):
    title: str
    category: Optional[str]
    category_label: str = category_label_field()
    status: Literal["active", "paused", "completed", "cancelled"]
    priority: Optional[str]
    target_amount: Money = money_field("Goal target.")
    saved_amount: Money = money_field("Saved so far.")
    remaining_amount: Money = money_field("Target minus saved, never below zero.")
    progress_percent: str = Field(pattern=r"^\d+\.\d$")
    monthly_contribution: Optional[Money] = Field(pattern=MONEY_PATTERN)
    target_date: Optional[dt.date]
    projection: Optional[GoalProjectionOut] = Field(
        description="Only for active goals."
    )


class GoalsOut(_Out):
    currency: str
    goals: List[GoalOut]
    notes: List[str]


# --- get_recurring_expenses ------------------------------------------------


class DueThisMonthOut(_Out):
    due_date: dt.date
    amount: Money = money_field("Amount due on this date.")
    paid: Money = money_field(
        "Paid by the expenses the user linked to this due date (obligation_ref). "
        "Spending in the same category never counts."
    )
    outstanding: Money = money_field("amount minus paid, never below 0.")


Reliability = Literal[
    "unconfirmed", "user_stated", "user_confirmed", "rejected", "ended"
]
RELIABILITY_DESCRIPTION = (
    "What the user confirmed about this saved payment (apart from where it was "
    "saved): user_stated — saved from the user's own words in ChatGPT; "
    "user_confirmed — confirmed or corrected in a review; unconfirmed — saved "
    "before MITA kept who confirmed what, or from an unknown source: ask once "
    "whether it is still current (review_recurring_expense); rejected — the "
    "user said it is not theirs; ended — they stopped paying it."
)


class ScheduledExpenseOut(_Out):
    obligation_ref: str = Field(
        description=(
            "Opaque reference of this saved payment: pass it as obligation_ref "
            "when the user records (or corrects) the expense that paid it."
        )
    )
    category: str
    category_label: str = category_label_field()
    amount: Money = money_field("Scheduled amount.")
    merchant: Optional[str]
    due_date: dt.date = Field(
        description=(
            "Its next due date on or after today: the first date it was saved "
            "for while that is still ahead, then each later date from its own "
            "rule and requested day (a one-time expense: its date)."
        )
    )
    recurrence: Optional[str] = Field(
        description="Repeat rule the user set, e.g. 'monthly'; null for one-time."
    )
    due_this_month: List[DueThisMonthOut] = Field(
        description="Its due dates in the user's current month and what is paid on each."
    )
    reliability: Reliability = Field(description=RELIABILITY_DESCRIPTION)
    saved_in: Literal["mita_app", "chatgpt", "unknown"] = Field(
        description=(
            "Where the row was saved (the MITA app, ChatGPT, or no record of it). "
            "Where it was saved says nothing about whether it is right: see "
            "reliability."
        )
    )
    ends_on: Optional[dt.date] = Field(
        default=None,
        description="The user stopped paying it from this date (nothing due from then).",
    )


class MarkedRecurringOut(_Out):
    label: str = Field(
        description="Merchant if recorded, otherwise the category label."
    )
    category: str
    category_label: str = category_label_field()
    last_amount: Money = money_field("Amount of the most recent marked transaction.")
    last_date: dt.date
    occurrences_in_lookback: int


class RecurringOut(_Out):
    currency: str
    scheduled_recurring: List[ScheduledExpenseOut] = Field(
        description=(
            "Repeating payments saved in MITA that are still running; each says "
            "how reliable it is (reliability)."
        )
    )
    upcoming_one_time: List[ScheduledExpenseOut] = Field(
        description=(
            "One-time payments saved in MITA for the next 60 days; each says how "
            "reliable it is (reliability)."
        )
    )
    marked_recurring: List[MarkedRecurringOut] = Field(
        description="Transactions the user marked as recurring when recording them, grouped by merchant/category (confirmed by the user, not detected)."
    )
    lookback_start_date: dt.date
    inferred: List[MarkedRecurringOut] = Field(
        description="Always empty: MITA does not infer subscriptions from merchant names."
    )
    notes: List[str]


# --- errors ----------------------------------------------------------------


class ErrorOut(_Out):
    category: Literal[
        "auth", "forbidden", "validation", "rate_limited", "unavailable", "internal"
    ]
    message: str


# --- get_setup_status / update_financial_profile ---------------------------

ProfileField = Literal[
    "monthly_net_income",
    "currency",
    "timezone",
    "household_size",
    "monthly_savings_target",
]
# Everything update_financial_profile can change (the five fields above are
# the basic profile; the rest are optional, 2.8).
UpdatedField = Literal[
    "next_income_date",
    "monthly_net_income",
    "currency",
    "timezone",
    "household_size",
    "monthly_savings_target",
    "country",
    "income_regularity",
    "pay_frequency",
    "pay_days",
    "minimum_monthly_income",
    "regional_comparisons",
    "setup_answers",
    "children_under_14",
    "us_state",
    "household_gross_annual_income",
]
IncomeRegularity = Literal["regular", "variable"]
PayFrequency = Literal[
    "monthly", "twice_monthly", "every_two_weeks", "weekly", "irregular"
]


class KnownProfileOut(_Out):
    next_income_date: Optional[dt.date] = None
    monthly_net_income: Optional[Money] = Field(
        description="Monthly net income the user stated. Null when not stated.",
        pattern=MONEY_PATTERN,
    )
    currency: Optional[str] = Field(
        description="ISO 4217 code of the user's MITA currency. Null when not stated."
    )
    timezone: Optional[str] = Field(
        description="IANA timezone MITA uses for 'today'. Null when not stated."
    )
    household_size: Optional[int] = Field(
        description="People whose spending this budget covers. Null when not stated."
    )
    children_under_14: Optional[int] = Field(
        default=None,
        description=(
            "How many of household_size are children under 14, as the user said "
            "(official surveys count a child as 0.3 of an adult, anyone else "
            "after the first adult as 0.5). Null when not stated."
        ),
    )
    monthly_savings_target: Optional[Money] = Field(
        description="Amount the user wants to save each month. Null when not stated.",
        pattern=MONEY_PATTERN,
    )
    country: Optional[str] = Field(
        default=None,
        description=(
            "ISO 3166-1 alpha-2 code of the country where the user said they "
            "usually live and spend money. Null until the user confirms one."
        ),
    )
    income_regularity: Optional[IncomeRegularity] = Field(
        default=None,
        description="regular: about the same every month; variable: it changes. Null when not stated.",
    )
    pay_frequency: Optional[PayFrequency] = Field(
        default=None, description="How often income arrives. Null when not stated."
    )
    pay_days: List[int] = Field(
        default_factory=list,
        description="Days of the month income usually arrives on, as stated (31 = last day).",
    )
    minimum_monthly_income: Optional[Money] = Field(
        default=None,
        description=(
            "For variable income: the least the user said they receive in a "
            "month. Null when not stated."
        ),
        pattern=MONEY_PATTERN,
    )
    us_state: Optional[str] = Field(
        default=None, description="US: the state the user named (US-XX)."
    )
    household_gross_annual_income: Optional[Money] = Field(
        default=None,
        pattern=MONEY_PATTERN,
        description="US: the household's gross annual income in USD as stated (a range's lower end).",
    )
    household_gross_annual_income_to: Optional[Money] = Field(
        default=None, pattern=MONEY_PATTERN, description="US: a range's upper end."
    )


NextStep = Literal[
    "complete_profile",
    "review_obligations",
    "ask_about_obligations",
    "describe_spending",
    "build_budget",
    "refine_plan",
    "review_budget",
    "record_expenses",
    "ready",
]
NEXT_STEP_DESCRIPTION = (
    "complete_profile: ask for missing_fields. ask_about_obligations: before a "
    "first budget, ask once whether the user has regular payments such as rent, "
    "utilities, loans or subscriptions and save them with add_recurring_expense; "
    "a budget previewed without them assumes there are none. describe_spending: "
    "before a first budget, ask in one short message what they spend on each month "
    "(their own amounts) and how often they buy (groceries every Wednesday, coffee "
    "whenever); save it with save_spending_patterns — optional, never mandatory. "
    "build_budget: offer preview_monthly_budget. review_obligations: a saved "
    "regular payment nobody confirmed is listed in state.conflicts — ask whether it "
    "is still current before budgeting (review_recurring_expense). refine_plan: "
    "this month's plan was built on MITA's suggestions with questions never asked — "
    "offer to refine it, asking only state.questions; never mandatory. "
    "review_budget: this month's budget asks for more than the monthly income — "
    "say income_shortfall.say first and ask its question. "
    "record_expenses / ready: nothing to set up."
)


OnboardingStage = Literal[
    "not_started",
    "in_progress",
    "basic_profile_completed",
    "spending_partially_known",
    "ready_for_preliminary_budget",
    "ready_for_personalized_budget",
    "optional_questions_skipped",
    "established",
]
BudgetReadiness = Literal["not_ready", "preliminary", "personalized"]
SetupTopic = Literal[
    "profile",
    "region",
    "income_schedule",
    "regular_payments",
    "everyday_spending",
    "irregular_expenses",
]
TopicState = Literal[
    "answered", "none", "described", "partially_known", "skipped", "unknown"
]
STAGE_DESCRIPTION = (
    "Where setup stands, derived from what is saved (so it survives "
    "reconnecting): not_started; in_progress (basic profile incomplete); "
    "basic_profile_completed (regular payments not asked yet); "
    "spending_partially_known; ready_for_preliminary_budget; "
    "ready_for_personalized_budget; optional_questions_skipped (the user chose "
    "to skip — a budget is preliminary); established (a returning user with a "
    "saved plan: never make them repeat setup)."
)
READINESS_DESCRIPTION = (
    "not_ready: income, currency or timezone missing. preliminary: a budget "
    "can be previewed, but MITA does not know the user's regular payments or "
    "everyday spending, so it suggests its default lines — say so. "
    "personalized: the user answered both; MITA budgets only the lines they "
    "confirmed."
)
TOPIC_STATE_DESCRIPTION = (
    "answered (saved facts, e.g. payments saved or a country confirmed), none "
    "(the user said they have none), described, partially_known, skipped (the "
    "user chose not to answer — do not ask again unless they bring it up), "
    "unknown (never asked — not the same as none)."
)


class SetupTopicOut(_Out):
    topic: SetupTopic
    state: TopicState = Field(description=TOPIC_STATE_DESCRIPTION)
    needed_for_personalized_budget: bool = Field(
        description="True for regular_payments and everyday_spending."
    )


class OnboardingOut(_Out):
    stage: OnboardingStage = Field(description=STAGE_DESCRIPTION)
    budget_readiness: BudgetReadiness = Field(description=READINESS_DESCRIPTION)
    topics: List[SetupTopicOut]
    next_questions: List[SetupTopic] = Field(
        description=(
            "Topics to ask about now, in this order, combined into as few short "
            "messages as possible. Empty for a returning user."
        )
    )
    optional_questions: List[SetupTopic] = Field(
        description=(
            "For a returning user: topics never answered. Ask only if the user "
            "wants to update how MITA plans; never block anything on them."
        )
    )


class CountrySuggestionOut(_Out):
    country: str = Field(description="ISO 3166-1 alpha-2 code.")
    country_name: str
    source: Literal["chatgpt_approximate_location"] = Field(
        description=(
            "The country of ChatGPT's approximate location for this "
            "conversation — where the user is now, not necessarily where they "
            "live. A suggestion to ask about, never a fact."
        )
    )


class RegionOut(_Out):
    country: Optional[str] = Field(
        description="The country the user confirmed (ISO 3166-1 alpha-2); null until then."
    )
    country_name: Optional[str]
    source: Optional[Literal["stated", "chatgpt_location_confirmed"]] = Field(
        description=(
            "stated: the user named it; chatgpt_location_confirmed: the user "
            "confirmed the country of ChatGPT's approximate location."
        )
    )
    regional_context: bool = Field(
        description="The user's switch for regional statistics (true unless they turned it off)."
    )
    suggestion: Optional[CountrySuggestionOut] = Field(
        description=(
            "Only while no country is confirmed: ask, e.g. 'Do you normally "
            "live and spend money in Bulgaria, or should MITA use another "
            "country?' Save only the user's answer."
        )
    )


LineStatus = Literal["user_confirmed", "mita_suggested"]
LINE_STATUS_DESCRIPTION = (
    "user_confirmed: the user named this line or said they have this spending "
    "(a stated pattern); mita_suggested: one of MITA's default lines the user "
    "has not confirmed — say it is MITA's suggestion and ask whether it applies."
)


class SpendingLineOut(_Out):
    category: str = Field(
        description="The line's code ('my:<label>' for the user's own lines)."
    )
    category_label: str = category_label_field()
    source: Literal["set_by_you", "calculated_by_mita"] = Field(
        description="set_by_you: the user's own line; calculated_by_mita: MITA's suggestion."
    )
    line_status: LineStatus = Field(
        default="mita_suggested", description=LINE_STATUS_DESCRIPTION
    )
    monthly_amount: Optional[Money] = Field(
        description="In the current month's saved plan; null when the month has no plan.",
        pattern=MONEY_PATTERN,
    )
    pattern_stated: bool = Field(
        description="True when the user said how they buy for this line."
    )
    spending_type: Literal["planned", "flexible"] = Field(
        description="planned: on known days; flexible: no purchase dates (also when not stated)."
    )
    pattern: str = Field(description="How the user buys for it, in plain words.")
    only_this_month: bool = Field(
        default=False, description="The user said it is for this month only."
    )


class SpendingProfileOut(_Out):
    lines: List[SpendingLineOut] = Field(
        description=(
            "The current month's spending lines (not bills, not savings) and any "
            "line the user described. One purchase is one line: a MITA line the "
            "user's own line takes the place of is not listed."
        )
    )
    lines_without_pattern: List[str] = Field(
        description=(
            "Lines whose purchase pattern is not known: MITA plans them as flexible "
            "budgets with no purchase dates. Ask about them only if the user wants "
            "a day-by-day plan; never guess."
        )
    )
    not_applicable: List[str] = Field(
        description="MITA's lines the user said they do not have (left out of the plan)."
    )


class SetupQuestionOut(_Out):
    topic: SetupTopic
    question: str = Field(
        description=(
            "A short question for this topic, in English: ask it in the user's "
            "language, combined with the others into one message."
        )
    )


class SetupConflictOut(_Out):
    kind: Literal["unconfirmed_obligation"] = Field(
        description=(
            "unconfirmed_obligation: a saved regular payment the user never "
            "confirmed in a review (saved before MITA kept who confirmed what, "
            "or with an unknown source). Ask whether it is still current."
        )
    )
    obligation_ref: str = Field(description="Its obligation_ref.")
    name: str
    category_label: str = category_label_field()
    amount: Money = money_field("Amount due each time, as saved.")
    currency: str
    question: str = Field(
        description=(
            "In English, to ask in the user's language with three answers: yes "
            "(still current), change it, not mine — e.g. 'MITA has a saved rent "
            "payment of 700.00 EUR. Is it still current?' Never say it is owed."
        )
    )


class SetupStateOut(_Out):
    """One server-side answer to "where is this user's setup", re-derived on
    every call (owner brief 2026-12-18, §5)."""

    plan: Literal["none", "past_only", "current"] = Field(
        description=(
            "current: this month has a saved plan; past_only: only an earlier "
            "month has one (an old plan is no finished setup); none: no plan yet."
        )
    )
    profile: Literal["incomplete", "complete"] = Field(
        description="complete when income, currency and timezone are known."
    )
    readiness: BudgetReadiness = Field(description=READINESS_DESCRIPTION)
    answered_topics: List[SetupTopic] = Field(
        description="Topics the user answered, described or chose to skip."
    )
    unknown_topics: List[SetupTopic] = Field(
        description="Topics nobody answered: unknown, never none or zero."
    )
    conflicts: List[SetupConflictOut] = Field(
        description="Saved facts to confirm before relying on them."
    )
    next_action: NextStep = Field(description=NEXT_STEP_DESCRIPTION)
    questions: List[SetupQuestionOut] = Field(
        max_length=3,
        description=(
            "At most three short questions for now, in order; empty when nothing "
            "is to be asked. Never ask what answered_topics or 'known' hold."
        ),
    )
    stop_reason: Optional[
        Literal["profile_incomplete", "obligations_to_confirm", "needs_answers"]
    ] = Field(
        description=(
            "Why MITA would not build a full budget now: profile_incomplete "
            "(income, currency or timezone missing), obligations_to_confirm "
            "(see conflicts), needs_answers (regular payments and everyday "
            "spending both unknown — a preview then says needs_input unless the "
            "user chooses a preliminary plan). Null when nothing stops it."
        )
    )


class SetupStatusOut(_Out):
    profile_complete: bool = Field(
        description="True when income, currency and timezone are known — enough to build a budget."
    )
    income_set: bool
    currency_set: bool
    timezone_set: bool
    household_size_set: bool
    savings_preference_set: bool
    monthly_plan_exists: bool = Field(
        description="True when MITA has a saved budget plan for the current month."
    )
    current_month: str = Field(
        description="The user's current month, YYYY-MM.", pattern=r"^\d{4}-\d{2}$"
    )
    transaction_count: int = Field(description="Recorded expenses, all time.")
    recurring_expense_count: int
    savings_goal_count: int = Field(description="Active savings goals.")
    months_of_history: int = Field(
        description="Calendar months that contain at least one recorded expense."
    )
    missing_fields: List[ProfileField] = Field(
        description="Profile fields MITA does not know yet. Ask only for these."
    )
    suggested_next_step: NextStep = Field(description=NEXT_STEP_DESCRIPTION)
    known: KnownProfileOut = Field(
        description="Values MITA already has. Do not ask the user for these again."
    )
    spending: SpendingProfileOut = Field(
        description=(
            "How the user spends, line by line, as far as they told MITA. Never "
            "re-ask what is stated here."
        )
    )
    onboarding: OnboardingOut
    state: SetupStateOut = Field(
        description=(
            "The one setup answer: plan, profile, readiness, what is answered, "
            "conflicts, the next action and at most three questions."
        )
    )
    income_shortfall: Optional[IncomeShortfallOut] = shortfall_field()
    region: RegionOut
    notes: List[str]


class SpendingPatternSavedOut(_Out):
    category: str
    category_label: str = category_label_field()
    kind: Literal["planned", "flexible", "not_applicable"]
    pattern: str = Field(description="What MITA saved, in plain words.")
    next_purchases: List[dt.date] = Field(
        description="For planned lines: the next purchase dates from today (up to 4)."
    )
    purchase_dates_stated: Optional[bool] = Field(
        description="False when MITA spaced a number of purchases a month evenly (say so)."
    )
    typical_amount: Optional[Money] = Field(pattern=MONEY_PATTERN)


class SpendingPatternsOut(_Out):
    status: Literal["saved", "unchanged"]
    saved: List[SpendingPatternSavedOut]
    plans_to_review: List[str] = Field(
        description=(
            "Saved monthly plans (YYYY-MM) that still use the earlier way of "
            "spending or have no budget for a line described here: they change "
            "only when the user previews that month (preview_monthly_budget) and "
            "saves it."
        )
    )
    notes: List[str]


class ProfileUpdateOut(_Out):
    status: Literal["updated", "unchanged"]
    updated_fields: List[UpdatedField]
    profile: KnownProfileOut
    profile_complete: bool
    missing_fields: List[ProfileField]
    suggested_next_step: NextStep = Field(description=NEXT_STEP_DESCRIPTION)
    onboarding: OnboardingOut
    state: SetupStateOut = Field(
        description=(
            "The one setup answer: plan, profile, readiness, what is answered, "
            "conflicts, the next action and at most three questions."
        )
    )
    income_shortfall: Optional[IncomeShortfallOut] = shortfall_field()
    region: RegionOut
    notes: List[str]


# --- add_transaction(s) / update_transaction / delete_transaction ----------


class PaidObligationOut(_Out):
    obligation_ref: str = Field(
        description="The saved regular payment this expense paid (its obligation_ref)."
    )
    name: str = Field(description="Name the user saved for the payment.")
    due_date: dt.date = Field(description="The due date this expense paid.")


class RecordedTransactionOut(_Out):
    one_off: Optional[bool] = None
    included_in_balance: Optional[bool] = None
    ref: str = Field(description=REF_DESCRIPTION)
    date: dt.date = Field(description="Local calendar day of the expense.")
    amount: Money = money_field("Amount recorded.")
    currency: str
    category: str
    category_label: str = category_label_field()
    merchant: Optional[str] = Field(description="Merchant exactly as recorded.")
    paid_obligation: Optional[PaidObligationOut] = Field(
        default=None,
        description=(
            "The saved regular payment and due date the user said this expense "
            "paid; null for every other expense (spending in a bill's category "
            "does not pay the bill)."
        ),
    )
    counts_on: Optional[str] = Field(
        default=None,
        description=(
            "The user's own budget line this expense counts on when it was "
            "recorded in one of MITA's categories: 'my:Fuel' for one recorded as "
            "gas. When its name is another than the category's, name the budget "
            "as you confirm the expense. Null when it counts on none of their "
            "lines, or was recorded on the line itself."
        ),
    )
    counts_on_label: Optional[str] = Field(
        default=None, description="counts_on in the words to show the user."
    )


class TransactionsRecordedOut(_Out):
    status: Literal["recorded", "already_recorded"] = Field(
        description=(
            "'already_recorded': this exact request (same idempotency_key) was "
            "recorded before; nothing new was written."
        )
    )
    currency: str
    transactions: List[RecordedTransactionOut]
    count: int
    total: Money = money_field("Sum of the expenses in this response.")
    month_to_date_spent: Money = money_field(
        "All recorded spending this month so far, after this write."
    )
    notes: List[str]


TransactionField = Literal[
    "one_off",
    "included_in_balance",
    "amount",
    "category",
    "date",
    "merchant",
    "paid_obligation",
]


class TransactionChangeOut(_Out):
    status: Literal["updated", "unchanged", "deleted", "already_deleted"]
    changed_fields: List[TransactionField]
    transaction: RecordedTransactionOut = Field(
        description="The expense after the change (for a deletion: as it was)."
    )
    month_to_date_spent: Money = money_field(
        "All recorded spending this month so far, after this change."
    )
    notes: List[str]


# --- add_recurring_expense / create_savings_goal ---------------------------


class RecurringCreatedOut(_Out):
    status: Literal["created", "already_created"] = Field(
        description="'already_created': this exact request (same idempotency_key) was saved before."
    )
    name: str = Field(description="The name exactly as the user gave it.")
    category: str
    category_label: str = category_label_field()
    amount: Money = money_field("Amount each time it is due.")
    currency: str
    recurrence: Literal["monthly", "weekly"]
    next_due_date: dt.date = Field(
        description="The next due date MITA computed from what the user said."
    )
    income_shortfall: Optional[IncomeShortfallOut] = shortfall_field()
    notes: List[str]


# --- review_recurring_expense / apply_recurring_expense_review (0047) --------

ReviewAction = Literal[
    "confirm", "correct", "change_from", "not_mine", "stop_from", "undo"
]


class ObligationTermsOut(_Out):
    name: Optional[str]
    category: str
    category_label: str = category_label_field()
    amount: Money = money_field("Amount due each time.")
    recurrence: Optional[str] = Field(
        description="monthly, weekly, or null (one-time)."
    )
    first_date: dt.date = Field(description="Its first due date.")
    day_of_month: Optional[int] = Field(description="For monthly: the day asked for.")
    ends_on: Optional[dt.date] = Field(
        description="Nothing is due on or after this date; null = it runs on."
    )
    active: bool = Field(description="False once cancelled (not the user's).")


class ReviewMonthEffectOut(_Out):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    due_dates_before: List[dt.date]
    due_dates_after: List[dt.date] = Field(
        description="Its due dates this month after the change (a successor's included)."
    )
    amount_before: Money = money_field("What it asks of this month now.")
    amount_after: Money = money_field(
        "What it would ask of this month after the change."
    )
    saved_plan_holds: Optional[Money] = Field(
        pattern=MONEY_PATTERN,
        description=(
            "Money this month's SAVED plan sets aside on this payment's own line; "
            "null without a saved plan (or in an older plan without such lines)."
        ),
    )
    kept_until_corrected_plan: bool = Field(
        description=(
            "True when, after the change, nothing is due this month but the "
            "saved plan still holds saved_plan_holds for it: that money stays "
            "held (not free to spend) until the user saves a corrected plan "
            "(preview_monthly_budget, then save_monthly_budget). Say so."
        )
    )


class LinkedPaymentsOut(_Out):
    count: int = Field(
        description="Expenses linked to this payment (never deleted by a review)."
    )
    total: Money = money_field("Their total.")


class ObligationReviewOut(_Out):
    status: Literal["review"] = Field(
        description="Nothing has changed yet. Show the effect and ask the user."
    )
    action: ReviewAction
    obligation_ref: str
    currency: str
    reliability: Reliability = Field(description=RELIABILITY_DESCRIPTION)
    before: ObligationTermsOut
    after: ObligationTermsOut = Field(
        description="The payment after the change (for change_from: the old terms ending)."
    )
    successor: Optional[ObligationTermsOut] = Field(
        description="change_from only: the payment that starts on effective_from's first due date."
    )
    effective_from: Optional[dt.date]
    this_month: ReviewMonthEffectOut
    linked_payments: LinkedPaymentsOut
    question: str = Field(
        description=(
            "The confirmation to ask, in English: ask it in the user's language. "
            "Apply only after a clear yes to THIS question."
        )
    )
    review_token: str = Field(
        description=(
            "Pass unchanged to apply_recurring_expense_review after the user's yes. "
            "It applies exactly this review, for this user, and expires."
        )
    )
    expires_at: dt.datetime
    notes: List[str]


class ObligationReviewAppliedOut(_Out):
    status: Literal["applied", "already_applied"] = Field(
        description="'already_applied': this exact request (same idempotency_key) was applied before."
    )
    action: ReviewAction
    obligation_ref: str
    successor_ref: Optional[str] = Field(
        description="change_from: the obligation_ref of the payment that starts then."
    )
    reliability: Reliability = Field(description=RELIABILITY_DESCRIPTION)
    after: ObligationTermsOut
    this_month: ReviewMonthEffectOut
    can_undo: bool = Field(
        description="review_recurring_expense with action 'undo' reverses it."
    )
    income_shortfall: Optional[IncomeShortfallOut] = shortfall_field()
    notes: List[str]


class GoalCreatedOut(_Out):
    status: Literal["created", "already_created"]
    title: str = Field(description="The title exactly as the user gave it.")
    category: str
    category_label: str = category_label_field()
    currency: str
    target_amount: Money = money_field("Goal target.")
    saved_amount: Money = money_field("Already saved, as the user stated.")
    progress_percent: str = Field(pattern=r"^\d+\.\d$")
    target_date: Optional[dt.date]
    required_monthly_contribution: Optional[Money] = Field(
        description=(
            "Arithmetic only: (target − saved) ÷ months until the target date "
            "(30.44-day months, at least one). Null without a target date."
        ),
        pattern=MONEY_PATTERN,
    )
    reserved_in_budget_plan: bool = Field(
        description=(
            "True when MITA set aside the daily amounts for this goal in the "
            "current month's plan. Always false for a goal without a target date: "
            "only a target date makes MITA reserve a monthly amount, and a goal "
            "cannot be given one (or a contribution) after it is created."
        )
    )
    income_shortfall: Optional[IncomeShortfallOut] = shortfall_field()
    notes: List[str]


# --- preview_monthly_budget / save_monthly_budget -------------------------


class ObligationOut(_Out):
    name: Optional[str] = Field(description="Name the user gave the obligation.")
    line: str = Field(
        description=(
            "The plan line holding this payment's money (its own line, 'bill:…'; "
            "the same code in get_budget_status and the calendar)."
        )
    )
    category: str
    category_label: str = category_label_field()
    amount: Money = money_field("Amount counted in this month.")
    basis: str = Field(
        description="How it was counted, e.g. 'monthly', 'weekly × 4 Mondays', 'one-time on 2026-10-20'."
    )
    due_dates: List[dt.date] = Field(
        description=(
            "The dates it is due on this month. The plan holds its full amount on "
            "each of these dates and nowhere else."
        )
    )


class PlannedPurchaseOut(_Out):
    date: dt.date = Field(
        description="A real date of the month the purchase is planned on."
    )
    amount: Money = money_field(
        "Money planned for that purchase (an allocation, not a transaction)."
    )
    proposed: bool = Field(
        description="True when MITA proposed the date (the user named no day): say so."
    )


SpendingType = Literal["planned", "flexible"]
PatternSource = Literal["user_confirmed", "mita_default"]


class RegionalComparisonOut(_Out):
    """An official national figure next to a budget line — for comparison
    only: it never set or changes the line's amount (2.8 M4)."""

    category: str = Field(
        description="The statistic's category: food, transport, restaurants…"
    )
    category_label: str = Field(description="The category as the provider names it.")
    display: str = Field(
        description="The figure with its unit, e.g. '6.0 % over 12 months'."
    )
    period: str
    stale: bool = Field(
        description="True when too old to call current: give its period."
    )
    estimated: bool = Field(
        description="True when the provider marks it estimated or provisional."
    )
    geographic_scope: str = Field(
        description="Always a whole country, never a city or shop."
    )
    source: str = Field(description="Attribution to show with it.")
    limitation: str = Field(description="What the figure is not.")


ReferenceCategory = Literal[
    "food", "clothing", "household_energy", "fuel", "restaurants"
]
ReferenceReason = Literal[
    "no_country",
    "turned_off",
    "no_currency",
    "not_covered",
    "currency_mismatch",
    "no_survey",
    "survey_too_old",
    "share_missing",
    "low_reliability",
    "price_index_missing",
    "prices_too_old",
    "prices_changed_too_much",
    "buyers_missing",
    "too_few_buyers",
    "no_class",
    "quintile_missing",
    # 2.12, US (app/regional/us_spending.py)
    "no_us_state",
    "no_gross_income",
    "range_spans_groups",
    "no_verified_figure",
    "prices_not_carried_forward",
]
LineReferenceReason = Literal[
    "participation_varies",
    "category_mismatch",
    "personal_circumstances",
    "no_statistic_for_line",
]
RecommendationBasis = Literal[
    "user_amount",
    "history",
    "planned_pattern",
    "verified_local_price",
    "regional_statistics",
    "mita_default",
]


class ReferenceInputsOut(_Out):
    """The official inputs of a reference, so it can be checked by hand."""

    yearly_per_adult: str = Field(
        description=(
            "Average consumption spending per adult equivalent in the survey year "
            "(Eurostat hbs_exp_t111), in the reference's currency."
        )
    )
    share_per_mille: str = Field(
        description="This spending's share of it, per mille (hbs_str_t211)."
    )
    price_factor: str = Field(
        description=(
            "How its consumer prices changed from the survey year to price_year "
            "(prc_hicp_aind, the same COICOP code): 1.554705 = +55.5 %."
        )
    )
    buying_percent: Optional[str] = Field(
        default=None,
        description=(
            "For fuel: the % of households that bought any in the survey "
            "(hbs_exp_t123b); the reference is for those households only."
        ),
    )


class UsReferenceInputsOut(_Out):
    """The inputs of a US reference (2.12, BLS + BEA + Census), so it can be
    checked by hand: monthly_exact = annual_mean_per_consumer_unit ×
    household_scale × price_factor ÷ 12."""

    annual_mean_per_consumer_unit: str = Field(
        description=(
            "BLS Consumer Expenditure Surveys annual mean per consumer unit of "
            "the income group (households that spent nothing included), USD."
        )
    )
    persons_per_consumer_unit: str = Field(
        description="That group's mean persons per consumer unit."
    )
    household_scale: str = Field(
        description=(
            "sqrt(household size ÷ persons per consumer unit), the OECD "
            "square-root scale."
        )
    )
    regional_price_parity: str = Field(
        description="The state's BEA regional price parity (national = 100)."
    )
    price_parity_line: Literal["goods", "other"] = Field(
        description="Which BEA parity: goods, or other services (dining out)."
    )
    price_factor: str = Field(
        description="regional_price_parity ÷ 100, applied once (1.046190 = +4.6 %)."
    )
    monthly_exact: str = Field(
        description="The month before rounding to whole dollars."
    )
    series: List[str] = Field(
        description=(
            "Where the BLS inputs come from: FRED series ids "
            "(fred.stlouisfed.org), or the row and column of BLS's Table 1101 "
            "for an item FRED does not carry (fuel)."
        )
    )


class SpendingReferenceOut(_Out):
    """What households in the user's country (or the user's income fifth)
    spent a month on one kind of spending, on average — official statistics
    carried to recent prices by a stated method. Beside a line it is context;
    as a line's ``amount_basis.reference`` (basis regional_statistics) it set
    that line's DEFAULT amount (2.11) — a national average, never the user's
    cost; the user's own amount replaces it."""

    category: ReferenceCategory
    category_label: str = Field(
        description="The statistical agency's name for the spending."
    )
    status: Literal["available", "insufficient_data"] = Field(
        description=(
            "insufficient_data: MITA has no trustworthy figure (see reason). Say "
            "so; never estimate one."
        )
    )
    reason: Optional[ReferenceReason] = None
    reason_text: Optional[str] = None
    currency: Optional[str] = Field(
        default=None, description="The user's currency; never converted."
    )
    per_adult_monthly: Optional[Money] = Field(
        default=None,
        description="A month for one adult, rounded to whole units.",
        pattern=MONEY_PATTERN,
    )
    household_size: Optional[int] = Field(
        default=None, description="The household size the user stated; null if not."
    )
    household_monthly_low: Optional[Money] = Field(
        default=None,
        description=(
            "For the stated household: the low end (the others counted as children "
            "under 14, 0.3 each on the survey's scale)."
        ),
        pattern=MONEY_PATTERN,
    )
    household_monthly_high: Optional[Money] = Field(
        default=None,
        description="The high end (the others counted as aged 14 or over, 0.5 each).",
        pattern=MONEY_PATTERN,
    )
    households: Optional[
        Literal["all_households", "households_that_buy_it", "income_fifth"]
    ] = Field(
        default=None,
        description=(
            "Whose average it is: every household, (fuel in Europe) only "
            "households that bought any, or the households of the user's income "
            "fifth (income_fifth; in the US BLS's income group)."
        ),
    )
    income_fifth: Optional[int] = Field(
        default=None,
        ge=1,
        le=5,
        description=(
            "For households=income_fifth: which fifth of the country's income "
            "distribution (1 the bottom, 5 the top)."
        ),
    )
    household_monthly: Optional[Money] = Field(
        default=None,
        description=(
            "For the user's household as MITA counts it (income_position."
            "adult_equivalents): a month, whole units."
        ),
        pattern=MONEY_PATTERN,
    )
    survey_year: Optional[int] = Field(
        default=None, description="The household budget survey wave (e.g. 2020)."
    )
    price_year: Optional[int] = Field(
        default=None, description="The year whose average prices it is at (e.g. 2025)."
    )
    inputs: Optional[Union[ReferenceInputsOut, UsReferenceInputsOut]] = None
    confidence: Optional[Literal["low"]] = Field(
        default=None, description="Always low: a national average of every household."
    )
    quality_flags: List[str] = Field(
        default_factory=list,
        description="The provider's flags on the inputs (estimated, definition_differs…).",
    )
    geographic_scope: Literal["country", "country_at_state_prices"] = Field(
        default="country",
        description=(
            "A whole country, never a city. country_at_state_prices (US): a "
            "national figure at the price level of the user's state."
        ),
    )
    source: str
    method: str
    limitation: str


class LineRecommendationOut(_Out):
    """The evidence behind the line, by a fixed order: the user's own amount,
    a stated purchase pattern with its usual amount, their recorded history,
    a verified local price (none exists), official statistics, then MITA's
    own rules. Since 2.11 (economic personalization) a MITA line's amount IS
    the first of these (fitted to the money left); a line the user set keeps
    their amount. Nothing is saved before the user confirms the preview."""

    basis: RecommendationBasis = Field(
        description=(
            "user_amount: the user set this line; history: their recorded average; "
            "planned_pattern: purchases they described × their usual amount; "
            "verified_local_price: never at present (MITA has none); "
            "regional_statistics: the national reference below; mita_default: "
            "MITA's own share of the income (not a local cost estimate)."
        )
    )
    amount: Optional[Money] = Field(
        default=None,
        description="The suggested monthly amount on that basis; null for a range.",
        pattern=MONEY_PATTERN,
    )
    low: Optional[Money] = Field(
        default=None,
        description="With regional_statistics for a household: the range's low end.",
        pattern=MONEY_PATTERN,
    )
    high: Optional[Money] = Field(default=None, pattern=MONEY_PATTERN)
    confirmed_by_user: bool = Field(
        description="True only when the amount is the user's own statement."
    )
    differs_from_plan: bool = Field(
        description=(
            "True when the line's planned amount is not the evidence's amount: "
            "scaled down to fit the money left, or a line the user set."
        )
    )
    regional_reference: Optional[SpendingReferenceOut] = Field(
        default=None,
        description=(
            "The official reference this line is compared with, available or "
            "insufficient_data; null when no statistic matches the line (see "
            "regional_reason)."
        ),
    )
    regional_reason: Optional[LineReferenceReason] = Field(
        default=None,
        description="Why no statistic matches this line, when none does.",
    )


class RecommendationSummaryOut(_Out):
    precedence: List[str] = Field(
        description=(
            "The order MITA trusts evidence in, first wins: saved obligations, "
            "the user's own amounts, stated purchase patterns with their usual "
            "amount, their recorded history, verified local prices (none), "
            "official statistics, MITA's rules."
        )
    )
    country: Optional[str]
    currency: str
    household_size: Optional[int]
    regional_status: Literal["available", "no_country", "turned_off", "unavailable"]
    verified_local_prices: Literal["none"] = Field(
        description="MITA has no verified shop prices: never claim one."
    )
    verified_local_prices_note: str
    method: str
    note: str


class RegionalSummaryOut(_Out):
    country: str
    country_name: str
    statistics_shown: int = Field(
        description="How many lines carry a regional_comparison."
    )
    note: str


# What MITA's daily figures (the preview's per_day, the calendar's
# left_per_day and flexible_per_day) are — and are not
# (docs/chatgpt-app/calendar-guidance-layer.md §3).
NO_MODEL = (
    "An arithmetic average, not a personalized recommendation: an average "
    "weighs no day by the user's habits, income level, country or pay days "
    "(the calendar's suggestions follow the user's own habits)."
)


IncomeTierName = Literal["low", "lower_middle", "middle", "upper_middle", "high"]


class IncomeReasonOut(_Out):
    code: str
    text: str


class IncomePositionOut(_Out):
    """Where the household's income places it in its own country: the class
    MITA's suggested amounts use (docs/chatgpt-app/economic-personalization.md).
    A statistical position, never a judgment of the user."""

    status: Literal["classified", "provisional", "not_classified"] = Field(
        description=(
            "classified: from official statistics (Europe: the country's "
            "EU-SILC distribution; US: the state's Census ACS household income "
            "fifths, by the gross annual income the user stated); provisional: "
            "the same with an assumption (see reasons); not_classified: MITA has "
            "no evidence for a class — never say the user has a class. The "
            "position itself sets no amount."
        )
    )
    tier: Optional[IncomeTierName] = Field(
        default=None,
        description=(
            "basis official_statistics: low … high = the bottom … top fifth of "
            "the country's income distribution (per adult equivalent). basis "
            "mita_profile: MITA's own annual household-income thresholds (not "
            "fifths, not equivalised), a label only. Null when not classified."
        ),
    )
    income_fifth: Optional[int] = Field(
        default=None,
        ge=1,
        le=5,
        description="1 the bottom fifth … 5 the top fifth; null without official data.",
    )
    income_fifth_to: Optional[int] = Field(
        default=None,
        ge=1,
        le=5,
        description="US: the top fifth a stated income range reaches, when higher.",
    )
    basis: Literal["official_statistics", "mita_profile", "none"] = Field(
        description=(
            "official_statistics: Eurostat (EU), or the Census Bureau's ACS for a "
            "US state. mita_profile is no longer produced (2.12: the US is placed "
            "only by gross household income in its state)."
        )
    )
    us_state: Optional[str] = Field(default=None, description="US: the state (US-XX).")
    us_state_name: Optional[str] = None
    gross_annual_income: Optional[Money] = Field(
        default=None,
        pattern=MONEY_PATTERN,
        description="US: the household's gross annual income in USD as stated (a range's lower end).",
    )
    gross_annual_income_to: Optional[Money] = Field(
        default=None, pattern=MONEY_PATTERN, description="US: a range's upper end."
    )
    annual_fifth_upper_limits: List[Money] = Field(
        default_factory=list,
        description="US: the state's P20, P40, P60, P80 household incomes (inclusive), USD a year.",
    )
    reasons: List[IncomeReasonOut] = Field(
        description="Why it is provisional or not classified, in plain words."
    )
    country: Optional[str]
    currency: Optional[str]
    household_size: Optional[int]
    children_under_14: Optional[int]
    adult_equivalents: Optional[str] = Field(
        default=None,
        description=(
            "The household on the modified OECD scale (1 first adult, 0.5 each "
            "other person aged 14+, 0.3 each child under 14), e.g. '2.1'."
        ),
    )
    adult_equivalents_basis: Optional[str] = Field(
        default=None,
        description=(
            "stated, one_person, others_counted_as_aged_14_plus (children not "
            "stated) or one_adult_assumed (household size not stated)."
        ),
    )
    per_adult_equivalent: Optional[Money] = Field(
        default=None,
        description="Monthly net income ÷ adult_equivalents.",
        pattern=MONEY_PATTERN,
    )
    in_income_year_money: Optional[Money] = Field(
        default=None,
        description=(
            "per_adult_equivalent at the prices of income_year (national all-items "
            "HICP), the figure compared with the fifths' limits."
        ),
        pattern=MONEY_PATTERN,
    )
    fifth_upper_limits: List[Money] = Field(
        default_factory=list,
        description=(
            "The top of the first four fifths, a month per adult equivalent, in "
            "the user's currency, money of income_year."
        ),
    )
    survey_year: Optional[int] = None
    income_year: Optional[int] = Field(
        default=None, description="The year whose incomes the survey measured."
    )
    price_year: Optional[int] = None
    price_factor: Optional[str] = None
    distribution_growth: Optional[str] = Field(
        default=None,
        description=(
            "How much the distribution's cut-offs rose in its latest year "
            "(median of the four, %): with price_growth, why a position against "
            "older incomes can read one fifth too high."
        ),
    )
    price_growth: Optional[str] = Field(
        default=None,
        description="Consumer prices over the same incomes' year (%).",
    )
    source: Optional[str] = None
    method: str
    limitation: str


class AmountBasisOut(_Out):
    """What a line's amount rests on (2.11). For MITA's own lines the
    strongest evidence wins; the user's own lines are their amount, or the
    purchases they had MITA count (2.13.2)."""

    basis: Literal[
        "user_amount",
        "planned_pattern",
        "history",
        "regional_statistics",
        "mita_default",
    ] = Field(
        description=(
            "user_amount: the user set the line; planned_pattern: the purchases "
            "they described × their usual amount; history: their own monthly "
            "average on the line (at least two purchase days in each of at least "
            "two fully recorded months); "
            "regional_statistics: official figures for their income fifth or "
            "their country's households (reference); mita_default: MITA's "
            "generic share of the income (the same for every class; for a "
            "region with its own profile file, such as a US state, that file's "
            "default table) — not evidence about them."
        )
    )
    requested: Optional[Money] = Field(
        default=None,
        description="What the evidence asked for before fitting the money left.",
        pattern=MONEY_PATTERN,
    )
    scaled_to_fit: bool = Field(
        description=(
            "True when the line got less than requested because the money left "
            "after bills, savings and the user's lines did not cover every line: "
            "MITA's own shares give way first, then statistics, then history."
        )
    )
    months: Optional[int] = Field(
        default=None, description="For history: the complete months read."
    )
    detail: str = Field(description="The basis in plain words, to tell the user.")
    reference: Optional[SpendingReferenceOut] = Field(
        default=None, description="For regional_statistics: the statistic used."
    )


class CadenceOut(_Out):
    """How often the line's money is usually spent, and where MITA knows it
    from. A class or a statistic never sets a day: only the user's words or
    their own history do."""

    rhythm: Literal["routine", "occasional", "reserve", "unknown"] = Field(
        description=(
            "routine: bought again and again (groceries, fuel, transport); "
            "occasional: a few occasions a month (eating out, outings, clothes); "
            "reserve: irregular (medical, travel) — held, not spread over days; "
            "unknown: a line of the user's own MITA cannot place."
        )
    )
    source: Literal["stated", "proposed", "history", "none"] = Field(
        description=(
            "stated: days the user named; proposed: a frequency they stated, on "
            "dates MITA proposed; history: their own recorded spending (at least "
            "two purchase days in each of at least two fully recorded months); "
            "none: MITA does not know — ask (question)."
        )
    )
    occasions_per_month: Optional[int] = None
    weekdays: List[str] = Field(
        default_factory=list,
        description=(
            "stated/proposed: the weekdays of the line's purchase dates; "
            "history: every weekday the user's recorded purchases fell on."
        ),
    )
    detail: str
    question: Optional[str] = Field(
        default=None,
        description=(
            "When MITA does not know how the user spends this line: one short "
            "question to ask (never assume the answer)."
        ),
    )


class AllocationOut(_Out):
    category: str = Field(
        description=(
            "Line code: MITA's plan category as the engine names it, or "
            "'my:<label>' for a budget line the user set (its stable id: pass it "
            "as budget_line when recording an expense for it)."
        )
    )
    category_label: str = category_label_field()
    amount: Money = money_field("Monthly allocation.")
    amount_is: Optional[Literal["monthly_limit", "purchases", "not_said"]] = Field(
        default=None,
        description=(
            "purchases: this month's own purchases × the price the user gave, "
            "counted again for every new month; monthly_limit: the user said it "
            "is one amount for every month; not_said: it can be either — the "
            "amount stays, and warnings has the question to ask once. Null: a "
            "monthly amount with nothing in doubt."
        ),
    )
    source: LineSource = Field(description=SOURCE_DESCRIPTION)
    counts: Optional[List[str]] = Field(
        default=None,
        description="Purchase categories that actually count on this line automatically.",
    )
    replaces: List[str] = Field(
        description=(
            "For a line the user set: MITA's own lines it takes the place of "
            "(those are not in the plan). Empty otherwise."
        )
    )
    spending_type: SpendingType = Field(
        description=(
            "planned: the monthly amount is split exactly over the purchase dates in "
            "purchases; flexible: a monthly limit with no purchase dates (per_day is "
            "an even split of the month, not a purchase or a recommendation)."
        )
    )
    pattern: str = Field(
        description="How the user buys for this line, in plain words (e.g. 'every Wednesday')."
    )
    only_this_month: bool = Field(
        default=False,
        description=(
            "The user said the line is for this month only (a one-time cost): the "
            "next month does not continue it."
        ),
    )
    pattern_source: PatternSource = Field(
        description=(
            "user_confirmed: the user stated the pattern; mita_default: nothing was "
            "stated, so the line is flexible and MITA invented no purchase dates."
        )
    )
    purchases: List[PlannedPurchaseOut] = Field(
        description="Planned purchases on their real dates; empty for a flexible line."
    )
    purchase_dates_stated: Optional[bool] = Field(
        description=(
            "For planned lines: true when the user named the days, false when they "
            "gave only a number of purchases a month and MITA spaced them evenly "
            "(say so to the user). Null for flexible lines."
        )
    )
    per_day: Optional[Money] = Field(
        description=(
            "Null unless the user asked for an average (include_averages). "
            "For flexible lines: the monthly amount ÷ the days of the month, exact — "
            "an arithmetic even split, not a purchase, a plan for a date or a "
            "personalized recommendation. Never present it as what the user can "
            "spend on a day ('$200 of fuel is $6.45 a day' is wrong): say it only "
            "when the user asks for a daily average, as an average; what to spend "
            "on which day comes from get_calendar_month's suggestions, or from "
            "asking how often they spend on the line."
        ),
        pattern=MONEY_PATTERN,
    )
    per_day_rounded: Optional[str] = Field(
        description="per_day in whole currency units — the same average, with the same rule: only when the user asks for a daily average, never as what to spend on a day.",
        pattern=r"^\d+$",
    )
    typical_amount: Optional[Money] = Field(
        description="What one purchase usually costs, as the user said; null when not said.",
        pattern=MONEY_PATTERN,
    )
    line_status: LineStatus = Field(
        default="mita_suggested", description=LINE_STATUS_DESCRIPTION
    )
    recorded_average: Optional[Money] = Field(
        default=None,
        description=(
            "What the user's recorded expenses on this line averaged per month "
            "over history.months_used complete months; null without history. "
            "Since 2.11 it is the amount of a MITA line when the habit repeats "
            "(at least two purchase days in each of at least two fully recorded "
            "months, amount_basis history); "
            "a line the user set keeps their amount."
        ),
        pattern=MONEY_PATTERN,
    )
    regional_comparison: Optional[RegionalComparisonOut] = Field(
        default=None,
        description=(
            "The official national price change for this kind of spending in the "
            "user's confirmed country, from MITA's copy of official statistics. "
            "Comparison only: say so, give source and period; never use it to "
            "change an amount."
        ),
    )
    recommendation: Optional[LineRecommendationOut] = Field(
        default=None,
        description=(
            "The evidence behind this line, in the 2.9 form (see "
            "recommendations.precedence). Since 2.11 MITA's own lines take "
            "their amount from it (amount_basis); the user's lines never."
        ),
    )
    amount_basis: Optional[AmountBasisOut] = Field(
        default=None,
        description="What this line's amount rests on, and whether it was scaled to fit.",
    )
    cadence: Optional[CadenceOut] = Field(
        default=None,
        description=(
            "How the line's money is usually spent (stated, from history, or "
            "unknown with a question). The calendar's suggestions follow it."
        ),
    )


class NotIncludedLineOut(_Out):
    category: str
    category_label: str = category_label_field()
    would_suggest: Money = money_field(
        "What MITA's rules would give this line if the user says they have this "
        "spending (MITA's suggestion, not the user's amount)."
    )


class UnfundedLineOut(_Out):
    """One of MITA's own lines the money left could not fund at all."""

    category: str
    category_label: str = category_label_field()
    requested: Money = money_field(
        "What MITA asked for the line before fitting the money left."
    )
    basis: Literal[
        "planned_pattern", "history", "regional_statistics", "mita_default"
    ] = Field(description="What that request rested on (see amount_basis).")


class DescribedLineOut(_Out):
    """What the user described and the previewed budget has no money for."""

    category: str = Field(
        description="The line's code ('my:<label>' for a line of the user's own)."
    )
    category_label: str = category_label_field()
    pattern: str = Field(description="How the user said they buy it, in plain words.")
    purchases: int = Field(
        description="How many purchases that gives in the month (0 without days)."
    )
    typical_amount: Optional[Money] = Field(
        description="The price of one purchase, when the user gave it.",
        pattern=MONEY_PATTERN,
    )
    proposed_amount: Optional[Money] = Field(
        description=(
            "purchases x typical_amount: the month's amount to ask the user "
            "about. MITA never adds it by itself."
        ),
        pattern=MONEY_PATTERN,
    )
    reason: Literal[
        "no_amount", "own_line_without_amount", "no_purchase_this_month"
    ] = Field(
        description=(
            "no_amount: one of MITA's lines it has no figure of its own for, and "
            "the user gave no price; own_line_without_amount: a line of the "
            "user's own needs its monthly amount from them; "
            "no_purchase_this_month: the next purchase they gave is later."
        )
    )
    question: str = Field(description="What to say and ask, once (also in warnings).")


class PersonalizationOut(_Out):
    level: Literal["preliminary", "personalized"] = Field(
        description=(
            "personalized: the user answered the regular-payments question and "
            "described their everyday spending, so only lines they confirmed are "
            "budgeted. preliminary: something is still unknown — present the "
            "plan as a first draft with MITA's suggestions."
        )
    )
    regular_payments: TopicState = Field(description=TOPIC_STATE_DESCRIPTION)
    everyday_spending: TopicState = Field(description=TOPIC_STATE_DESCRIPTION)
    open_topics: List[str] = Field(
        default_factory=list,
        description=(
            "The topics a personalized budget needs that are still unknown or "
            "only partly known — the same rule as get_setup_status. Ask them; "
            "unknown is never zero or none."
        ),
    )
    save_needs_choice: bool = Field(
        default=False,
        description=(
            "true: saving this draft makes a preliminary plan, so "
            "save_monthly_budget refuses it unless the user chose to keep it as "
            "a first draft (preliminary_confirmed=true). A skipped topic is "
            "already the user's choice."
        ),
    )


class VariableIncomeOut(_Out):
    planned_on: Money = money_field(
        "The monthly net income the plan uses: the figure the user stated."
    )
    minimum_monthly_income: Optional[Money] = Field(
        description="The least the user said they receive in a month; null when not stated.",
        pattern=MONEY_PATTERN,
    )
    committed: Money = money_field(
        "Bills and fixed payments, savings and the user's own lines: what the "
        "plan cannot lower by itself."
    )
    shortfall_at_minimum: Optional[Money] = Field(
        description=(
            "How much the whole plan (plan_total) exceeds a month at the minimum "
            "income (0.00 when it fits); null without a minimum."
        ),
        pattern=MONEY_PATTERN,
    )
    committed_exceeds_minimum: Optional[bool] = Field(
        description=(
            "True when even the committed part is more than a minimum month; "
            "null without a minimum."
        )
    )


class ExcludedLineOut(_Out):
    category: str
    category_label: str = category_label_field()
    amount_freed: Optional[Money] = Field(
        default=None,
        description="What MITA's rules would have given this line if it applied.",
        pattern=MONEY_PATTERN,
    )


class FreedLineOut(_Out):
    category: str
    category_label: str = category_label_field()
    amount: Money = money_field("What this line gained from the freed money.")


class FreedMoneyOut(_Out):
    total: Money = money_field(
        "What the lines the user said do not apply would have had."
    )
    to_other_lines: List[FreedLineOut] = Field(
        description=(
            "Where MITA's usual shares put it: its other lines, before the user "
            "chooses. To give it to particular lines instead (more for groceries), "
            "set those lines' amounts in budget_lines — kept exactly."
        )
    )
    unallocated: Money = money_field("What stayed unassigned to any line.")


class UnconfirmedMoneyOut(_Out):
    total: Money = money_field("What MITA would have suggested for not_included.")
    to_other_lines: List[FreedLineOut] = Field(
        description=(
            "What lines of this plan gained instead, by MITA's usual shares "
            "(only when they had been scaled down)."
        )
    )
    unallocated: Money = money_field(
        "Unassigned income outside the calendar. This does not establish a cash balance."
    )


class PlanChangeOut(_Out):
    category: str
    category_label: str = category_label_field()
    before: Optional[Money] = Field(
        description="Monthly amount in the saved plan; null for a new line.",
        pattern=MONEY_PATTERN,
    )
    after: Optional[Money] = Field(
        description="Monthly amount after saving; null for a line that leaves the plan.",
        pattern=MONEY_PATTERN,
    )
    source: LineSource = Field(description=SOURCE_DESCRIPTION)


class ScheduleOut(_Out):
    spending_type: Literal["planned", "flexible", "bill"] = Field(
        description="planned: on dates; flexible: a limit with no dates; bill: on due dates."
    )
    how: str = Field(description="In plain words.")
    dates: List[dt.date] = Field(
        description="Purchase or due dates in the month; empty for a limit."
    )


class ScheduleChangeOut(_Out):
    category: str
    category_label: str = category_label_field()
    changed: List[Literal["line_type", "frequency", "dates", "bill_dates"]] = Field(
        description=(
            "What differs: line_type (a limit with no dates ↔ purchases on "
            "dates), frequency (how often), dates (when), bill_dates (a saved "
            "payment's due dates)."
        )
    )
    amount: Money = money_field("The line's monthly amount in this preview.")
    amount_unchanged: bool = Field(
        description="True when the saved plan has the same amount (then not in changes)."
    )
    before: ScheduleOut
    after: ScheduleOut
    summary: str = Field(description="One sentence for the user (also in warnings).")


class CarriedLineOut(_Out):
    category: str
    category_label: str = category_label_field()
    amount: Money = money_field(
        "This month's amount: the same as in from_month (never scaled), or what "
        "this month's own purchases cost."
    )
    amount_before: Optional[Money] = Field(
        default=None,
        description="For reading purchases: what the line had in from_month.",
        pattern=MONEY_PATTERN,
    )
    how: str = Field(description="How the user buys for it, in plain words.")
    reading: Literal["monthly_limit", "purchases", "unclear"] = Field(
        description=(
            "monthly_limit: the user's limit for a whole month; purchases: the "
            "price of one × this month's own purchases, as the user wanted; "
            "unclear: MITA does not know what the amount was for (see question)."
        )
    )


class LeftOutLineOut(_Out):
    category: str
    category_label: str = category_label_field()
    amount: Money = money_field("What it had in from_month.")


class CarriedOverOut(_Out):
    from_month: str = Field(pattern=r"^\d{4}-\d{2}$")
    plan_began: Optional[dt.date] = Field(
        description=(
            "The day that month's plan was first saved, when after its first week: "
            "its amounts may have been meant for the rest of that month."
        )
    )
    lines: List[CarriedLineOut] = Field(
        description="The user's own lines this month continues, largest first."
    )
    left_out: List[LeftOutLineOut] = Field(
        description="Lines the user said were for that month only: not continued."
    )
    question: Optional[str] = Field(
        description="The one question about the unclear lines, asked before saving."
    )


class DataSourceOut(_Out):
    input: str
    source: str


class HistoryUsedOut(_Out):
    months_used: int = Field(
        description="Complete months of recorded expenses compared (0-3)."
    )
    period_start: Optional[dt.date]
    period_end: Optional[dt.date]
    average_monthly_spending: Optional[Money] = Field(pattern=MONEY_PATTERN)


class BudgetPreviewOut(_Out):
    status: Literal["preview"] = Field(
        description="Nothing is saved yet. Show the user this plan; save it only with save_monthly_budget after they confirm."
    )
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    currency: str
    existing_plan: bool = Field(
        description="True when the month already has a saved plan; saving this one replaces it."
    )
    stated_monthly_income: Money = money_field("Monthly net income the user stated.")
    fixed_obligations: List[ObligationOut]
    fixed_obligations_total: Money = money_field("Sum of fixed_obligations.")
    savings_allocation: Money = money_field(
        "Set aside for savings this month: the user's target, exactly. A plan "
        "it does not fit is refused, never saved with a lower target."
    )
    goal_reservations: Optional[Money] = Field(
        default=None,
        description=(
            "What the user's savings goals already reserve in this month, beside "
            "plan_total: the same income pays for both, so nothing here is "
            "planned with it. Null when they reserve nothing."
        ),
        pattern=MONEY_PATTERN,
    )
    category_allocations: List[AllocationOut] = Field(
        description=(
            "Spending lines: the user's own budget lines first (source "
            "set_by_you, exactly as they set them), then MITA's suggested "
            "allocation of the money left (calculated_by_mita), largest first."
        )
    )
    not_applicable_lines: List[ExcludedLineOut] = Field(
        description=(
            "MITA's lines the user said they do not have (spending pattern "
            "not_applicable): left out of the plan."
        )
    )
    freed_money: Optional[FreedMoneyOut] = Field(
        default=None,
        description=(
            "Where the money of not_applicable_lines went (compared with the same "
            "plan keeping them). Show it to the user; nothing moves without a save."
        ),
    )
    not_included: List[NotIncludedLineOut] = Field(
        default_factory=list,
        description=(
            "MITA's lines the user never mentioned, left out because they said "
            "the spending they described is what they regularly spend on. Not "
            "budgeted, not zero: ask once whether any applies; if one does, "
            "save its pattern (save_spending_patterns) or their amount "
            "(budget_lines) and preview again."
        ),
    )
    unfunded_lines: List[UnfundedLineOut] = Field(
        default_factory=list,
        description=(
            "MITA's own lines that got nothing: after bills, savings and the "
            "user's lines, the money left went to lines with stronger evidence "
            "first (the user's purchases, their history, official figures). Not "
            "in category_allocations; tell the user and ask what matters to them."
        ),
    )
    described_not_budgeted: List[DescribedLineOut] = Field(
        default_factory=list,
        description=(
            "What the user described that this budget has no money for, each with "
            "the question that would add it: say it before they confirm — a "
            "budget that leaves it out is not complete. If they do not want it "
            "budgeted: not_applicable for one of MITA's lines "
            "(spending_patterns), remove_lines for a line of their own."
        ),
    )
    not_included_money: Optional[UnconfirmedMoneyOut] = Field(
        default=None,
        description="Where the money of not_included went (compared with keeping them).",
    )
    personalization: PersonalizationOut
    variable_income: Optional[VariableIncomeOut] = Field(
        default=None,
        description=(
            "Only when the user said their income varies: what the plan means "
            "in a month at their minimum. MITA still plans on the stated "
            "monthly figure; never pick another basis yourself."
        ),
    )
    regional: Optional[RegionalSummaryOut] = Field(
        default=None,
        description=(
            "When the user confirmed a country and kept regional statistics on: "
            "which lines carry an official comparison. None otherwise."
        ),
    )
    recommendations: Optional[RecommendationSummaryOut] = Field(
        default=None,
        description=(
            "How each line's recommendation was chosen: the evidence order, the "
            "household and country it assumes, and that MITA has no verified "
            "local prices."
        ),
    )
    income_position: Optional[IncomePositionOut] = Field(
        default=None,
        description=(
            "Where the household's income places it in its country, from "
            "official statistics — the class MITA's own suggested amounts use. "
            "Describe it as a statistical position (e.g. 'the second fifth of "
            "California's households'), never as a judgment."
        ),
    )
    user_set_total: Money = money_field(
        "Sum of the user's own budget lines (source set_by_you)."
    )
    unallocated: Money = money_field(
        "Income outside all plan lines. Never infer available cash from this amount."
    )
    flexible_total: Money = money_field(
        "MITA's funded spending lines. Legacy percentage budgets also include "
        "unallocated income here. Use plan_total for the calendar."
    )
    plan_total: Money = money_field(
        "Everything the saved plan lays out over the month's days."
    )
    daily_flexible_average: Money = money_field(
        "flexible_total plus user_set_total, divided by the days in the month: "
        "arithmetic, never what to spend on a day."
    )
    changes: List[PlanChangeOut] = Field(
        description=(
            "When a plan for the month is already saved: every line whose amount "
            "differs, before and after. Empty otherwise. Money only: a line "
            "whose dates differ is in schedule_changes."
        )
    )
    schedule_changes: List[ScheduleChangeOut] = Field(
        default_factory=list,
        description=(
            "When a plan for the month is already saved: every line whose schedule "
            "differs from it — also when no amount does. Tell the user each "
            "summary; give no other reason for it."
        ),
    )
    carried_over: Optional[CarriedOverOut] = Field(
        default=None,
        description=(
            "For a month with no saved plan: the user's own lines continued from "
            "an earlier month. Show them as one short list before saving and ask "
            "only its question."
        ),
    )
    days_in_month: int
    days_remaining: Optional[int] = Field(
        description="For the current month: days left including today."
    )
    recurring_included: bool = Field(
        description="True when saved repeating obligations are part of this plan."
    )
    history: HistoryUsedOut
    assumptions: List[str]
    warnings: List[str]
    data_sources: List[DataSourceOut]
    draft_token: str = Field(
        description=(
            "Pass exactly this to save_monthly_budget after the user confirms. It "
            "only saves this exact plan, expires after 2 hours, and stops working "
            "if the user's income, savings target or obligations change."
        )
    )
    expires_at: dt.datetime


class AmountSetOut(_Out):
    category: str = Field(description="The line's stable id ('my:<label>').")
    category_label: str = category_label_field()
    amount: Money = money_field("The monthly amount the user set, saved exactly.")


class BudgetSavedOut(_Out):
    status: Literal["saved", "replaced", "already_saved"] = Field(
        description="'replaced': an earlier plan for this month was replaced. 'already_saved': this exact plan was already in place."
    )
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    currency: str
    plan_total: Money = money_field("Total laid out over the month.")
    category_count: int
    set_by_you: List[AmountSetOut] = Field(
        description=(
            "The user's own budget lines, saved exactly as set. Only these may be "
            "described as kept from what the user said."
        )
    )
    notes: List[str]


# --- get_spending_history / get_financial_climate ---------------------------

MonthStatus = Literal["before_tracking", "recorded", "in_progress"]


class CategoryAmountOut(_Out):
    category: str = Field(description="MITA category code, as recorded.")
    category_label: str = category_label_field()
    total: Money = money_field("Recorded spending in this category.")
    transaction_count: int


class HistoryMonthOut(_Out):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    status: MonthStatus = Field(
        description=(
            "before_tracking: before the user's first recorded expense — MITA has "
            "no data, which is NOT zero spending. recorded: a complete month "
            "(0 transactions = nothing was recorded, not necessarily nothing spent). "
            "in_progress: the current month so far."
        )
    )
    transaction_count: int
    total_spent: Money = money_field("Recorded spending in the month.")
    categories: List[CategoryAmountOut] = Field(description="Largest first.")


class TrendOut(_Out):
    status: Literal["ok", "insufficient_data"] = Field(
        description="insufficient_data when fewer than 3 complete months are recorded."
    )
    latest_month: Optional[str] = None
    latest_total: Optional[Money] = Field(default=None, pattern=MONEY_PATTERN)
    earlier_average: Optional[Money] = Field(
        default=None,
        pattern=MONEY_PATTERN,
        description="Average of the earlier complete months in the window.",
    )
    change_percent: Optional[str] = Field(
        default=None, description="(latest − earlier_average) ÷ earlier_average × 100."
    )
    direction: Optional[Literal["up", "down", "unchanged"]] = None


class CategoryTrendOut(_Out):
    category: str
    category_label: str = category_label_field()
    trend: TrendOut


class SpendingHistoryOut(_Out):
    period_start: dt.date
    period_end: dt.date
    currency: str
    timezone: str
    category: Optional[str] = Field(description="The category filter, if any.")
    category_label: Optional[str] = Field(
        description="Display name of the category filter, if any."
    )
    months_requested: int
    months_with_data: int = Field(
        description="Months with at least one recorded expense."
    )
    complete_months: int = Field(
        description="Complete months since tracking began (used for averages)."
    )
    months: List[HistoryMonthOut] = Field(description="Oldest first.")
    average_monthly_spending: Optional[Money] = Field(
        description="Mean over complete months. Null when there are none.",
        pattern=MONEY_PATTERN,
    )
    median_monthly_spending: Optional[Money] = Field(pattern=MONEY_PATTERN)
    current_month_to_date: Optional[Money] = Field(pattern=MONEY_PATTERN)
    largest_category: Optional[CategoryAmountOut] = Field(
        description="Largest category over the whole window."
    )
    trend: TrendOut = Field(
        description="Latest complete month vs the average of the earlier complete months."
    )
    category_trends: List[CategoryTrendOut] = Field(
        description="Same rule per category, for the largest categories (empty with a category filter)."
    )
    notes: List[str]


class PaceOut(_Out):
    day_of_month: int
    spent_to_date: Money = money_field("Recorded this month up to today.")
    prior_average_to_same_day: Optional[Money] = Field(
        description="Average spent by the same day in the complete months of the window.",
        pattern=MONEY_PATTERN,
    )
    months_compared: int


class AdherenceOut(_Out):
    months_with_plan: int = Field(
        description="Complete months that had a saved budget plan."
    )
    months_within_plan: int = Field(
        description="Recorded spending ≤ the month's plan total."
    )
    months_over_plan: int


class ClimateGoalsOut(_Out):
    active_count: int
    total_target: Money = money_field("Sum of active goal targets.")
    total_saved: Money = money_field("Sum saved towards them.")


class ClimateObligationsOut(_Out):
    count: int = Field(description="Saved obligations that fall in the current month.")
    current_month_total: Money = money_field("What they add up to this month.")


class CompletenessOut(_Out):
    complete_months: int
    months_before_tracking: int
    in_progress_month: bool


class FinancialClimateOut(_Out):
    period_start: dt.date
    period_end: dt.date
    currency: str
    months_with_data: int
    total_transactions: int
    average_monthly_spending: Optional[Money] = Field(pattern=MONEY_PATTERN)
    median_monthly_spending: Optional[Money] = Field(pattern=MONEY_PATTERN)
    category_averages: List[CategoryAmountOut] = Field(
        description="Average per complete month for the largest categories (transaction_count = total in those months)."
    )
    current_month_pace: Optional[PaceOut]
    plan_adherence: AdherenceOut
    late_month_spending_share: Optional[str] = Field(
        description=(
            "Average share (%) of each complete month's spending recorded in its "
            "last 7 days. Null with fewer than 3 complete months that have spending."
        )
    )
    recurring_obligations: ClimateObligationsOut
    savings_goals: ClimateGoalsOut
    data_completeness: CompletenessOut
    notes: List[str]


# --- submit_feedback / set_usage_analytics ----------------------------------


class FeedbackSentOut(_Out):
    status: Literal["sent", "already_sent"]
    type: Literal["feature_request", "bug_report", "confusing", "praise", "other"]
    feature_area: Literal[
        "transactions", "budget", "history", "goals", "recurring", "setup", "other"
    ]
    rating: Optional[int]
    notes: List[str]


class UsageAnalyticsOut(_Out):
    usage_analytics_enabled: bool
    linked_data_deleted: bool = Field(
        description="True when turning it off deleted the usage records already linked to the user."
    )
    what_is_recorded: str


# --- get_calendar_month / show_financial_calendar ----------------------------

CalendarGroup = Literal["commitment", "set_aside", "everyday"]
DayKind = Literal["past", "today", "future"]
DayState = Literal["over", "within", "unplanned", "quiet", "planned", "free"]
BillState = Literal["paid", "overdue", "due_today", "upcoming", "later"]


class CalendarSummaryOut(_Out):
    stated_monthly_income: Optional[Money] = Field(
        description="Monthly income the user entered (self-reported; 0.00 when they said they have none now); null when not stated.",
        pattern=MONEY_PATTERN,
    )
    total_planned: Optional[Money] = Field(
        description="The month's whole plan (get_budget_status total_planned). Null when MITA has no plan for the month.",
        pattern=MONEY_PATTERN,
    )
    commitments_planned: Optional[Money] = Field(
        description="Planned on bill lines: rent, mortgage and utilities, and the categories of the user's saved regular payments that belong to the month (counted as the reviewed budget counts obligations) — the lines whose unpaid part commitments_reserved holds.",
        pattern=MONEY_PATTERN,
    )
    set_aside_planned: Optional[Money] = Field(
        description="Planned for savings, savings goals and investments: never spendable.",
        pattern=MONEY_PATTERN,
    )
    everyday_planned: Optional[Money] = Field(
        description="Planned for everyday spending: total_planned minus commitments_planned minus set_aside_planned.",
        pattern=MONEY_PATTERN,
    )
    total_spent: Money = money_field("All recorded spending in the month.")
    commitments_spent: Money = money_field("Recorded spending on commitment lines.")
    everyday_spent: Money = money_field(
        "Recorded spending on every other line, including spending with no plan behind it."
    )
    total_remaining: Optional[Money] = Field(
        description="total_planned minus total_spent (the whole plan, money set aside included).",
        pattern=MONEY_PATTERN,
    )
    savings_set_aside: Optional[Money] = Field(
        description="get_budget_forecast savings_set_aside: money the plan still sets aside; not spendable.",
        pattern=MONEY_PATTERN,
    )
    not_covered_by_income: Optional[Money] = Field(
        default=None,
        description="get_budget_forecast not_covered_by_income: the part of total_planned the monthly income does not cover; not money to spend.",
        pattern=MONEY_PATTERN,
    )
    left_to_spend: Optional[Money] = Field(
        description="get_budget_forecast left_to_spend: total_remaining minus not_covered_by_income minus savings_set_aside minus commitments_reserved.",
        pattern=MONEY_PATTERN,
    )
    average_per_day: Optional[Money] = Field(
        description=(
            "get_budget_forecast safe_daily_limit: left_to_spend divided by days_remaining — a "
            "forecast for each day AFTER today if nothing more is spent today, not a budget for "
            "any particular date (what is scheduled on a date is in days[].planned_scheduled) "
            "and not the average with today in it (average_from_today). Null — not applicable, "
            "never 0.00 — when no day is left after today (the month's last day: then "
            "left_to_spend is what is left today), for a past month or without a plan."
            " Null unless the user asked for an average (get_calendar_month include_averages) — analytics only."
        ),
        pattern=MONEY_PATTERN,
    )
    average_from_today: Optional[Money] = Field(
        default=None,
        description=(
            "left_to_spend divided by days_left: what is left, spread evenly over today and "
            "the days after it. THE average to give when the user asks for one ('about X a "
            "day, today included'). Arithmetic, never advice or a limit for a date. Null when "
            "less than nothing is left, on the month's last day, for a past month or without a "
            "plan, and null unless the user asked for an average (get_calendar_month "
            "include_averages)."
        ),
        pattern=MONEY_PATTERN,
    )
    days_elapsed: int = Field(description="Days of the month begun (today counts).")
    days_remaining: int = Field(description="Days of the month after today.")
    days_left: Optional[int] = Field(
        default=None,
        description="Days still to live on, today included; 0 for a month that has ended.",
    )
    budgets_own_left: Optional[Money] = Field(
        default=None,
        description=(
            "What the everyday budgets would still have if each kept its own amount: "
            "limit - spent of each, never below 0, added up. used_elsewhere less than "
            "that can really be spent on them. Null without a plan or for a past month."
        ),
        pattern=MONEY_PATTERN,
    )
    used_elsewhere: Optional[Money] = less_field()
    used_elsewhere_because: List[LessToSpendOut] = Field(
        default_factory=list, description=LESS_BECAUSE_TEXT
    )
    used_elsewhere_say: Optional[str] = Field(default=None, description=LESS_SAY_TEXT)
    income_not_in_plan: Optional[Money] = Field(
        default=None,
        description=(
            "stated_monthly_income minus total_planned: the part of the income the user "
            "told MITA that no budget, bill or savings target of this month holds. Never "
            "money to spend and never to be spread over the budgets by yourself: MITA does "
            "not know whether it was received, spent or is still there. Null when the income "
            "is not known, when the plan asks for more than it, or for a past month."
        ),
        pattern=MONEY_PATTERN,
    )
    income_say: Optional[str] = Field(
        default=None,
        description=(
            "Where the stated income is in this plan, in words, for the question why the "
            "budget is smaller than the income. Null with income_not_in_plan."
        ),
    )
    commitments_reserved: Optional[Money] = Field(
        description=(
            "get_budget_forecast commitments_reserved: what the month's bills still need (each "
            "saved payment's due dates this month minus what the expenses linked to them paid; "
            "a rent / utilities line without a saved payment minus what is recorded on it). "
            "Kept out of left_to_spend and average_per_day until the bills are paid."
        ),
        pattern=MONEY_PATTERN,
    )
    planned_after_today: Optional[Money] = Field(
        description=(
            "What the stored plan rows hold on the dates after today (every line except money "
            "set aside), as MITA's automatic rebalancing left it: scheduled_after_today plus the "
            "share of the flexible budgets' money the rows keep on those dates. Bookkeeping — "
            "not an amount of upcoming spending: quote scheduled_after_today for what is "
            "scheduled ahead and flexible_left for the flexible budgets. It can be lower than "
            "left_to_spend: rebalancing takes money from later dates to cover a day that went "
            "over, while money left unspent on a past date stays on that date."
        ),
        pattern=MONEY_PATTERN,
    )
    scheduled_after_today: Optional[Money] = Field(
        description=(
            "What is scheduled on the dates after today: planned purchases and bills due (in a "
            "month saved before MITA knew how the user buys, its old per-date layout). No "
            "flexible budget is in it — a monthly limit has no dates; what those still hold is "
            "flexible_left. Null for a past month or without a plan."
        ),
        pattern=MONEY_PATTERN,
    )
    flexible_left: Optional[Money] = Field(
        description="What can still be spent on the month's flexible budgets: their available amounts added up, never more than left_to_spend.",
        pattern=MONEY_PATTERN,
    )
    flexible_per_day: Optional[Money] = Field(
        description=(
            "The flexible budgets' average left per day: flexible_left divided by "
            "days_left (today included), rounded once — never the sum of the lines' "
            "own rounded averages. "
            + NO_MODEL
            + " Say 'about X a day on average'. It is not a purchase, a bill, a limit "
            "or a target for any date, and no date holds it: the user may spend it "
            "all on one day or none. The calendar shows it on today and each date "
            "ahead as a separate labeled layer, 'average left per day' — never part "
            "of planned_scheduled or scheduled_after_today. Null for a month without "
            "flexible budgets or one that ended, and null unless the user asked for "
            "an average (get_calendar_month include_averages) — analytics only."
        ),
        pattern=MONEY_PATTERN,
    )
    flexible_per_day_rounded: Optional[str] = Field(
        description="flexible_per_day in whole currency units; null unless the user asked for an average.",
        pattern=r"^\d+$",
    )
    flexible_per_day_capped: Optional[bool] = Field(
        description=(
            "Whether the flexible budgets still hold more of their own amounts "
            "than can be spent on them, so that flexible_left and flexible_per_day "
            "are lower than their remaining figures add up to; used_elsewhere_say "
            "is why. Null when flexible_per_day is null."
        )
    )
    bills_due_after_today: Money = money_field(
        "Saved regular payments that fall due after today in this month, as scheduled (a bill already paid early is still counted here; see bills[].state)."
    )


class CalendarPaymentOut(_Out):
    date: dt.date
    amount: Money = money_field("The part of the purchase paid on that date.")


class CalendarPurchaseOut(_Out):
    category: str = Field(description="The planned line's code.")
    date: dt.date = Field(description="The purchase date the plan holds money on.")
    planned: Money = money_field(
        "Money planned for the purchase (an allocation, not a transaction)."
    )
    spent: Money = money_field("Recorded on that line on that date.")
    paid: Money = Field(
        default="0.00",
        description=(
            "What the line's spending has paid of this purchase, whenever that was, "
            "never more than planned."
        ),
        pattern=MONEY_PATTERN,
    )
    paid_on: List[CalendarPaymentOut] = Field(
        default_factory=list,
        description=(
            "When it was paid. A date other than the purchase's: planned for one day "
            "and paid on another — say both ('planned for Dec 23, paid on Dec 25'), "
            "never that it was planned for the day it was paid on."
        ),
    )
    proposed: bool = Field(
        description=(
            "True when MITA proposed this date (the user gave a frequency, e.g. "
            "'about once a week', but no day): say it is a proposed date, not one "
            "the user chose."
        )
    )


PaceStatus = Literal["not_started", "on_pace", "faster_than_pace", "over_limit"]

CalendarSpendingType = Literal[
    "obligation", "planned", "flexible", "set_aside", "legacy", "unplanned"
]


class CalendarLineOut(_Out):
    category: str = Field(
        description="Stored code of the budget line (as in get_budget_status)."
    )
    category_label: str = category_label_field()
    category_codes: List[str]
    group: CalendarGroup = Field(
        description="commitment, set_aside or everyday: every line is in exactly one group, so the groups add up to total_planned."
    )
    planned: Money = money_field(
        "Planned for this line in the month; for an unplanned line (spending_type), "
        "what MITA moved there from other budgets to cover the spending."
    )
    spent: Money = money_field("Recorded on this line in the month.")
    remaining: Money = money_field(
        "planned minus spent; negative means over. The rest of this budget's own "
        "amount, not what can still be spent: that is available."
    )
    limit: Optional[Money] = Field(
        default=None, description=LIMIT_TEXT, pattern=MONEY_PATTERN
    )
    available: Optional[Money] = Field(
        default=None, description=AVAILABLE_TEXT, pattern=MONEY_PATTERN
    )
    adjustment: Optional[Money] = Field(
        default=None, description=ADJUSTMENT_TEXT, pattern=MONEY_PATTERN
    )
    source: Optional[LineSource] = Field(description=SOURCE_DESCRIPTION + NO_LINE_NULL)
    replaces: List[str] = Field(
        description="For a line the user set: MITA's own lines it takes the place of, as saved. Empty otherwise."
    )
    also_counts: List[str] = Field(
        default_factory=list,
        description=(
            "Kinds of spending that count on this line in this month though its "
            "name does not say so ('Entertainment' on the user's 'Art fair'), as "
            "they agreed when they saved it. If it is not what they meant, "
            "preview the month with replaces [] for the line."
        ),
    )
    spending_type: CalendarSpendingType = Field(
        description=(
            "obligation: a saved regular payment, on its due dates; planned: "
            "purchases on known dates (purchases), from a pattern the user stated; "
            "flexible: a monthly limit with no purchase dates — it is on no date of "
            "the calendar; its figures are this line's planned, spent and remaining, "
            "and left_per_day is an average. Never say a flexible budget is planned or "
            "due on a date, and never turn its monthly amount into daily purchases; "
            "set_aside: savings; legacy: a line of a month saved before MITA knew "
            "how the user buys (laid out by MITA's old pattern); unplanned: "
            "spending the budget has no line for — `planned` is then only what "
            "MITA moved there from other budgets to cover it, never a budget, a "
            "schedule or an old plan."
        )
    )
    pattern: Optional[str] = Field(
        description="For planned lines: how the user buys, in words, when it matches this month's dates."
    )
    purchases: List[CalendarPurchaseOut] = Field(
        description="For planned lines: every planned purchase of the month."
    )
    next_purchase: Optional[CalendarPurchaseOut] = Field(
        description="For planned lines: the first planned purchase from today on."
    )
    left_per_day: Optional[Money] = Field(
        description=(
            "Analytics only, null unless the user asked for an average "
            "(include_averages). "
            "For flexible lines of a month not ended: available ÷ the days left "
            "(today included) — '$100 left over 20 days is about $5 a day "
            "on average'. "
            + NO_MODEL
            + " Not a purchase, not a limit or a target for any date — the user may "
            "spend the rest on one day or none. The calendar filtered to the line "
            "shows it on today and each date ahead as the line's average left per "
            "day, apart from what the date has recorded or scheduled."
        ),
        pattern=MONEY_PATTERN,
    )
    left_per_day_rounded: Optional[str] = Field(
        description="left_per_day in whole currency units, only when the user asked for an average; null otherwise.",
        pattern=r"^\d+$",
    )
    left_per_week: Optional[Money] = Field(
        description="For flexible lines: left_per_day × 7 (all that is left when under a week remains). Null unless the user asked for an average.",
        pattern=MONEY_PATTERN,
    )
    purchase_dates_stated: Optional[bool] = Field(
        description="For planned lines: false when MITA proposed the dates (no day named)."
    )
    pace_per_day: Optional[Money] = Field(
        description=(
            "Analytics only, null unless the user asked for an average "
            "(include_averages). For flexible lines: spent so far ÷ the days of "
            "the plan that have begun (from the day a plan begun mid-month was "
            "saved, unless spending on the line was recorded before it) — an "
            "average, not a recommendation or a limit."
        ),
        pattern=MONEY_PATTERN,
    )
    planned_per_day: Optional[Money] = Field(
        description=(
            "Legacy analytics field, null unless the user asked for an average "
            "(include_averages). For flexible lines: the month's amount ÷ the days "
            "the plan covers — the even pace pace_status compares with. Nothing is "
            "planned, scheduled or due at this amount on any date; never what to "
            "spend on a day and never a daily limit ($200 of fuel is not $6.45 a "
            "day)."
        ),
        pattern=MONEY_PATTERN,
    )
    pace_status: Optional[PaceStatus] = Field(
        description=(
            "For flexible lines: not_started; on_pace; faster_than_pace (spending at "
            "least 1.2× the even pace, planned_per_day — the forecast's at-risk rule: still "
            "within the monthly limit, but it would run out early); over_limit "
            "(beyond the month's amount). Spending fast is not overspending. Null for "
            "other lines, and in the first two days of a plan, when a purchase says "
            "nothing about a pace yet."
        )
    )
    days_until_exhausted: Optional[int] = Field(
        description="For flexible lines: days what is available lasts at the current pace (0 = used up); null before any spending and while it is too early to tell a pace."
    )


class PaidHereOut(_Out):
    category: str
    category_label: str
    planned_for: dt.date = Field(description="The date it was planned for.")
    planned: Money = money_field("What was planned for it.")
    amount: Money = money_field(
        "The part of it paid on this date, never more than planned (all that was "
        "spent on the line that day is in the day's expenses)."
    )


class CalendarDayOut(_Out):
    date: dt.date = Field(description="Local day in the user's timezone.")
    day_kind: DayKind = Field(description="Relative to the user's today.")
    state: DayState = Field(
        description=(
            "Begun days: over (everyday spending above what the plan rows hold on the date — "
            "spending from a flexible budget inside its monthly limit is never over), within "
            "(something was scheduled and the spending stayed inside it), unplanned (spending "
            "on a date with nothing scheduled, e.g. from a flexible budget; no verdict), quiet "
            "(nothing scheduled or spent). Future dates: planned (an everyday purchase is "
            "scheduled) or free (none is — a flexible budget never makes a date planned). "
            "Never a forecast."
        )
    )
    planned: Money = money_field(
        "What the stored plan rows hold on this date, every line except money set "
        "aside: planned_scheduled + planned_flexible + moved_by_payments. "
        "Bookkeeping of the plan, not "
        "the date's schedule — present planned_scheduled as what is planned for a date."
    )
    planned_everyday: Money = money_field(
        "The everyday part of planned: planned_scheduled_everyday plus the flexible "
        "budgets' share kept on the date. Bookkeeping, like planned."
    )
    set_aside: Money = money_field(
        "Savings and goal slices planned on this date (not spendable)."
    )
    spent: Optional[Money] = Field(
        description="Recorded spending on this date; null for future dates.",
        pattern=MONEY_PATTERN,
    )
    spent_everyday: Optional[Money] = Field(
        description="The everyday part of spent; null for future dates.",
        pattern=MONEY_PATTERN,
    )
    everyday_left: Optional[Money] = Field(
        description=(
            "For a begun date whose state is over or within: planned_everyday minus "
            "spent_everyday; negative means over; today, never more than the month has "
            "(summary.left_to_spend). It counts the flexible budgets' share kept "
            "on the date, so it is not money left for that date alone. Null otherwise, "
            "and for a past date whose planned purchase was paid on another one."
        ),
        pattern=MONEY_PATTERN,
    )
    planned_scheduled: Money = money_field(
        "What is scheduled for this date: planned purchases (purchases) and saved "
        "bills due (bills). The only amount to present as planned for a date. "
        "0.00 when nothing is scheduled — the date is then empty, whatever the "
        "month's flexible budgets are. A date that is over keeps what was planned "
        "for it, also when it was paid on another date (purchases[].paid_on, "
        "bills[].paid_dates); from today on it is what is still to come."
    )
    moved_by_payments: Money = Field(
        default="0.00",
        description=(
            "Bookkeeping, signed: the plan's money for a purchase or a bill moves to "
            "the date it is paid on (above 0 there, below 0 on the date it was "
            "planned for), and money that covers overspending comes to the date it "
            "happened on. Never planned for this date: never present it."
        ),
        pattern=MONEY_PATTERN,
    )
    paid_here: List[PaidHereOut] = Field(
        default_factory=list,
        description=(
            "Planned purchases of other dates that were paid on this one: 'Easel, "
            "planned for Dec 23, paid today'."
        ),
    )
    still_to_come: Optional[Money] = Field(
        default=None,
        description=(
            "From today on: what is still to go out on the date as the budget stands "
            "now - bills due on it and not paid yet, and the purchases dated there "
            "with the money each still has (the amounts in suggestions). "
            "planned_scheduled is what the plan put there. Null for a date that has "
            "passed."
        ),
        pattern=MONEY_PATTERN,
    )
    planned_scheduled_everyday: Money = money_field(
        "The everyday part of planned_scheduled: planned purchases, without bills."
    )
    planned_flexible: Money = money_field(
        "Bookkeeping, not a schedule: the share of the flexible budgets' monthly "
        "money that the stored plan rows keep on this date (MITA stores a monthly "
        "limit evenly over the month and moves it to the dates it is spent on), "
        "and what MITA moved here to cover spending with no budget line. It "
        "is never a purchase, a bill, a limit or a target for this date — do not "
        "present it as planned, due or allowed on the date, and do not add it to "
        "planned_scheduled. A flexible budget's own figures are on its line in "
        "categories (planned, spent, remaining, left_per_day)."
    )
    purchases: List[CalendarPurchaseOut] = Field(
        description=(
            "Planned purchases on this date — only from a pattern the user stated "
            "(or dates MITA proposed for a stated frequency, marked proposed). "
            "Empty for every date a flexible budget alone would touch."
        )
    )


class CalendarBillOut(_Out):
    date: dt.date = Field(
        description="Due date. The plan holds the bill's full amount on this date and nowhere else (until it is paid on another date)."
    )
    name: Optional[str] = Field(
        description="Name the user saved for this payment, if any."
    )
    obligation_ref: Optional[str] = Field(
        description=(
            "Opaque reference of this saved regular payment: pass it as "
            "obligation_ref when recording (add_transaction) or correcting "
            "(update_transaction) the expense that paid this due date."
        )
    )
    category: str
    category_label: str = category_label_field()
    amount: Money = money_field("Amount the user saved for this payment.")
    recurrence: Optional[Literal["monthly", "weekly"]] = Field(
        description="Repeat rule the user saved; null for a one-time payment."
    )
    in_plan: bool = Field(
        description=(
            "True when the month's budget has money for this payment. False for "
            "one saved after the budget, also once it is paid: the plan covers "
            "it only when the month is saved again."
        )
    )
    state: BillState = Field(
        description=(
            "Relative to the user's today: paid (expenses the user linked to this due "
            "date cover it), overdue (due date passed, not paid in MITA — MITA cannot "
            "know whether it was paid outside MITA), due_today, upcoming (due within "
            "reminder_days) or later."
        )
    )
    days_until: int = Field(
        description="Days from the user's today to the due date; negative once it has passed."
    )
    paid: Money = money_field(
        "What the expenses the user linked to this due date paid (whenever recorded). "
        "Spending in the same category never counts: a car part is not the car loan."
    )
    outstanding: Money = money_field("amount minus paid, never below 0.")
    paid_dates: List[dt.date] = Field(
        description="Dates the linked expenses were recorded on (one before the due date = paid early, after = late)."
    )
    reminder_from: dt.date = Field(
        description="First day of the bill's reminder window (reminder_days before its due date). A reminder only: no money is planned on those days for the bill."
    )


class SuggestionItemOut(_Out):
    category: str = Field(description="The budget line (its code).")
    category_label: str = category_label_field()
    amount: Money = money_field(
        "A suggested amount of the line's remaining money for this date — a "
        "suggestion, not a purchase, a plan for the date or a limit."
    )
    source: Literal["stated", "proposed", "history"] = Field(
        description=(
            "stated: a day the user named; proposed: a date MITA proposed from a "
            "frequency the user stated; history: the user's own habit in their "
            "records."
        )
    )


class SuggestionDayOut(_Out):
    date: dt.date
    items: List[SuggestionItemOut]
    total: Money = money_field("The suggestions of the date added up.")


class SuggestionLineOut(_Out):
    category: str
    category_label: str = category_label_field()
    remaining: Money = money_field(
        "What is left of the line this month (never below 0)."
    )
    cadence: CadenceOut
    occasions_left: int = Field(description="Suggested occasions from today.")
    per_occasion: Optional[Money] = Field(
        default=None,
        description=(
            "The suggestions' average per occasion (suggested ÷ occasions_left); "
            "each is to the cent and they add up exactly. A planned line's follow "
            "its plan's own amounts on each date (an overspend on one purchase "
            "comes out of the next) and never go above them, so they can differ."
        ),
        pattern=MONEY_PATTERN,
    )
    suggested: Money = money_field("The line's suggestions added up.")
    held: Money = money_field(
        "What is left of the line with no date: a reserve, a line MITA has no "
        "cadence for, one with no purchase date left this month (its days "
        "have passed, or the next one the user gave is after the month: "
        "no_occasion_left), what its purchase dates that passed did not use "
        "(not_used: held_not_used), or (before_plan_"
        "start) what its purchase dates before its schedule began (began_on) hold — "
        "MITA does not know whether those purchases were made: ask once; if "
        "they were, record them; if not, agree the days still ahead and save "
        "them as the user's days. Never moved onto the dates ahead by MITA."
    )
    held_not_used: Money = money_field(
        "Of held: what the line's purchase dates that passed did not use — less "
        "was recorded on them than planned, or nothing. The line's money for any "
        "day: it never raises the next purchases above what they were planned at."
    )
    held_reason: Optional[
        Literal[
            "reserve",
            "no_cadence",
            "no_occasion_left",
            "over_safe_to_spend",
            "before_plan_start",
            "not_used",
        ]
    ] = None
    began_on: Optional[dt.date] = Field(
        default=None,
        description=(
            "before_plan_start: the day the line's schedule began — the plan's "
            "first day, or a later one when the user said how they buy it "
            "part-way through the month."
        ),
    )
    withheld: Money = money_field(
        "What the suggestions leave out because the month does not have it: "
        "spending elsewhere, bills or savings that need more, or an income that "
        "does not cover it (summary.used_elsewhere_say)."
    )


class CalendarSuggestionsOut(_Out):
    """Spending suggestions from today, from the month's approved lines and
    how the user spends each one (what they said, else their own history).
    Never stored, never an expense or a confirmed purchase, recalculated on
    every read — an expense recorded today changes the ones after it at once.
    Apart from activity: never part of a date's amount, a total or a balance.
    For a planned line a suggestion falls on a confirmed purchase date and is
    that purchase with the money it has now, never more than it was planned
    at — never add it to the date's planned purchase (show one or the other).
    Without evidence of how a line is spent there is no date for it: its
    money is held and MITA asks (cadence.question)."""

    total: Money = money_field("Every suggestion from today added up.")
    held: Money = money_field("The lines' money with no date (see each line).")
    safe_to_spend: Optional[Money] = Field(
        default=None,
        description=(
            "What is safe to spend for the rest of the month (the forecast's "
            "left_to_spend): the suggestions never add up to more."
        ),
        pattern=MONEY_PATTERN,
    )
    capped: bool = Field(
        description="True when the suggestions were scaled down to safe_to_spend."
    )
    days: List[SuggestionDayOut] = Field(
        description="Dates from today with at least one suggestion, in order."
    )
    lines: List[SuggestionLineOut]
    note: str


# --- spending windows (2.12, owner brief 2026-12-18, §7) ---------------------

WindowStatus = Literal["proposed", "accepted", "changed", "closed"]
WindowRationale = Literal[
    "weekly_staple",
    "flexible_until_month_end",
    "occasional_one_period",
    "user_windows",
    "until_next_payday",
]
WindowLimit = Literal[
    "line_share",
    "spent_in_window",
    "overspend_in_another_window",
    "bills_and_savings_first",
    "spending_elsewhere",
    "income_does_not_cover",
]


class WindowOut(_Out):
    """A period holding a share of ONE budget line's money — never a second
    amount, a purchase, an expense or a payment."""

    window_id: str = Field(
        description="Stable id: the same line and dates give the same id."
    )
    line: str = Field(description="The budget line (its code; the line's id).")
    line_label: str
    local_start: dt.date = Field(description="First local date of the period.")
    local_end: dt.date = Field(description="Last local date of the period (inclusive).")
    currency: str
    original_allocation: Money = money_field("The period's share of the line's month.")
    spent_in_window: Money = money_field(
        "Recorded on the line in the period (each expense counts once, on its local date)."
    )
    remaining: Money = money_field(
        "What is left in the period now; 0.00 once it ended (what was not spent then "
        "is the line's held money, never assumed still on hand). In the period that "
        "lasts to the month's end: all that is left of the line."
    )
    over: Money = money_field(
        "Spent in the period beyond its share (it comes out of other periods)."
    )
    status: WindowStatus = Field(
        description=(
            "proposed: MITA proposes it, nothing confirmed; accepted: the user "
            "accepted MITA's proposal; changed: the user's own period; closed: it "
            "ended before today."
        )
    )
    source: Literal["mita_proposal", "user_changed"] = Field(
        description="mita_proposal: say 'MITA suggests'. user_changed: the user's own."
    )
    confidence: Literal["low", "user_set"] = Field(
        description="low for a MITA proposal (a design choice, not a fact about the user)."
    )
    rationale_code: WindowRationale = Field(
        description=(
            "Why these dates: weekly_staple — bought again and again, a period a "
            "week; flexible_until_month_end — a few times a month, one period to "
            "the month's end; until_next_payday — a few times a month for a user "
            "paid twice a month: a period per paycheck, each until the next "
            "payday; occasional_one_period — an occasional purchase, one longer "
            "period; user_windows — the user's own."
        )
    )
    limiting_factor: WindowLimit = Field(
        description=(
            "What set 'remaining': its share of the line, spending in it, "
            "spending beyond another period's share, bills and savings that need "
            "more than planned, spending on other budgets or in none, or an income "
            "that covers less."
        )
    )
    active_today: bool


class WindowLineOut(_Out):
    line: str
    line_label: str
    planned: Money = money_field(
        "The line's money this month (one line, one remainder)."
    )
    spent: Money = money_field("Recorded on the line this month.")
    remaining: Money = money_field("planned minus spent, never below 0.")
    available_in_windows: Money = money_field("The open periods' remaining added up.")
    held: Money = money_field(
        "Left from periods that ended: MITA does not assume it is still on hand "
        "(it may have been spent without being recorded) — ask; the user can "
        "record what they spent or move it with set_spending_windows. 0.00 in the "
        "month's last period, which has all that is left: see from_ended_periods."
    )
    from_ended_periods: Money = money_field(
        "Of the last period's remaining, what earlier periods left: nothing is "
        "kept apart any more. Ask once whether any of it was spent without being "
        "recorded."
    )
    withheld: Money = money_field(
        "What the month does not have for it: summary.used_elsewhere_say is why."
    )
    over_by: Money = money_field("Spent beyond the whole line (shown apart).")
    spent_before_start: Money = money_field(
        "Recorded on the line before its first period (a plan begun after the "
        "1st): it counts, out of the open periods."
    )
    decision: Optional[Literal["accepted", "changed"]] = None
    stale_decision: bool = Field(
        description=(
            "The user's earlier answer no longer applies, so MITA proposes again "
            "and asks: their own periods no longer add up to the line (the plan "
            "changed), or the periods they accepted changed (new paydays or a new "
            "amount for the line) — never still called accepted."
        )
    )
    rationale_code: WindowRationale
    question: str = Field(
        description="What to ask the user about these periods, in English: ask in their language. Empty when there is nothing to ask: a single period to the month's end is the budget itself, not a split of it."
    )


class CalendarWindowsOut(_Out):
    """Periods for the budget lines MITA has no days for (nothing stated, no
    habit in the user's own records): MITA proposes them by the kind of
    spending, or they are the user's own. They only split a line's money in
    time: per line, open periods' remaining + held + withheld = what is left
    of the line. Never stored as purchases, never an expense or a payment;
    a period MITA proposes stays a proposal until the user accepts it."""

    generated_as_of: dt.date = Field(
        description="The user's local today they were computed for."
    )
    plan_revision: str = Field(
        description="Digest of the month's saved lines they were computed from."
    )
    available_today: Money = money_field(
        "Remaining in the periods open today, added up."
    )
    items: List[WindowOut]
    lines: List[WindowLineOut]
    limit_only: List[str] = Field(
        description="Lines the user wants as a monthly limit with no dates (respected: no periods)."
    )
    rejected: List[str] = Field(
        description="Lines whose proposed periods the user rejected this month (never proposed again)."
    )
    plan_started_on: Optional[dt.date] = Field(
        default=None,
        description=(
            "The day this month's plan was first saved, when after the 1st: "
            "MITA's proposed periods start then — never a period that ended "
            "before the plan existed. null = from the 1st."
        ),
    )
    earlier_spending_question: Optional[str] = Field(
        default=None,
        description=(
            "For a plan begun after the 1st: MITA does not assume the earlier "
            "part of the month was unspent — ask this once; record what the "
            "user says they spent (add_transaction, dated before the start)."
        ),
    )
    note: str


class SpendingNowItemOut(_Out):
    line: str
    line_label: str
    kind: Literal["window", "planned_purchase", "suggestion"] = Field(
        description=(
            "window: a period open today (its remaining lasts until 'until'); "
            "planned_purchase: a purchase dated today from days the user named "
            "(or MITA proposed from their frequency); suggestion: today from "
            "their own habit."
        )
    )
    amount: Money = money_field(
        "What is available on it now, until 'until' — never an amount for "
        "today alone and never added to line_planned."
    )
    until: dt.date = Field(description="The last date this amount is for.")
    source: Literal["mita_proposal", "user_changed", "stated", "proposed", "history"]
    window_id: Optional[str] = None
    period: Optional[Literal["proposed", "kept", "own"]] = Field(
        default=None,
        description=(
            "For a period: proposed (MITA suggests it; nothing confirmed), kept "
            "(MITA's period the user accepted) or own (the user's own dates or "
            "amounts). Null for a dated purchase."
        ),
    )
    line_planned: Optional[Money] = Field(
        default=None,
        pattern=MONEY_PATTERN,
        description="The budget line's monthly limit (its plan for the month).",
    )
    line_left_this_month: Optional[Money] = Field(
        default=None,
        pattern=MONEY_PATTERN,
        description="What can still be spent on the line this month (all its periods together): get_calendar_month categories[].available.",
    )


class SpendingNowLimitOut(_Out):
    line: str
    line_label: str
    remaining: Money = money_field("What is left of the line this month, with no date.")
    reason: Literal[
        "limit_only",
        "periods_rejected",
        "reserve",
        "no_date_known",
        "no_purchase_date_left",
    ]


class SpendingNowBillOut(_Out):
    name: str
    outstanding: Money = money_field("Still to pay on this due date.")
    due_date: dt.date
    state: Literal["paid", "overdue", "due_today", "upcoming", "later"]


class SpendingNowAverageOut(_Out):
    amount: Money = money_field("The average a day over the days given here.")
    days: int = Field(description="Its divisor: from_date to to_date.")
    from_date: dt.date
    to_date: dt.date
    note: str


class ReservedPurchaseOut(_Out):
    day: dt.date
    budget: str
    price: Money
    remaining: Money
    funded: Money
    shortfall: Money


class CashOut(_Out):
    """Optional reported money. Amounts are in currency unless confirmed_currency differs."""

    currency: str
    as_of: dt.date
    month_remaining: Optional[Money] = None
    plan_limit: Optional[Money] = None
    confirmed_amount: Optional[Money] = None
    confirmed_currency: Optional[str] = None
    confirmed_at: Optional[dt.datetime] = None
    confirmed_day: Optional[dt.date] = None
    complete: bool = False
    balance_known: bool = False
    refresh_suggested: bool = False
    calculated_balance: Optional[Money] = None
    difference: Optional[Money] = Field(
        default=None,
        description="Latest check minus the expected balance at that check. No transaction is created.",
    )
    included_savings: Optional[Money] = None
    bills_due: Money
    purchases_due: Money
    purchase_funding_gap: Money
    reserved_purchases: List[ReservedPurchaseOut]
    cash_shortfall: Optional[Money] = None
    free_cash: Optional[Money] = None
    next_income_date: Optional[dt.date] = None
    reserved_through: dt.date
    covered_through: Optional[dt.date] = None
    uncovered_from: Optional[dt.date] = None
    available_through: Optional[dt.date] = None
    available: Optional[Money] = Field(
        default=None,
        description="Limit after protecting savings and unpaid costs, capped by the budget for the known period. Never promise an amount when absent.",
    )
    question: Optional[str] = None


class SpendingNowOut(_Out):
    cash: Optional[CashOut] = None
    """The one answer to 'how much can I spend today?' (owner brief
    2026-12-18, §7.8), from the same calendar month as every other tool."""

    date: dt.date = Field(description="The user's local today.")
    currency: str
    plan_status: PlanStatus
    plan_started_on: Optional[dt.date] = Field(
        default=None,
        description=(
            "The day this month's plan was first saved, when after the 1st: "
            "periods start then, and spending recorded earlier still counts."
        ),
    )
    available_now: Optional[Money] = Field(
        pattern=MONEY_PATTERN,
        description=(
            "Budget items currently open. In the pilot limited by available reported funds, null without a reliable limit. "
            "Null without a saved plan. Never a bank balance."
        ),
    )
    items: List[SpendingNowItemOut]
    no_dates: List[SpendingNowLimitOut] = Field(
        description="Lines with money left but no date or period (not in available_now)."
    )
    held_from_ended_periods: Optional[Money] = Field(
        pattern=MONEY_PATTERN,
        description=(
            "Left from periods that ended while later ones are still ahead: never "
            "assumed still on hand (ask). In a budget's last period of the month it "
            "is part of the item's amount, and question asks about it."
        ),
    )
    spent_today: Money = money_field("Recorded today.")
    spent_this_month: Money = money_field("Recorded this month.")
    bills_held: Optional[Money] = Field(
        pattern=MONEY_PATTERN, description="Unpaid saved bills held this month."
    )
    savings_held: Optional[Money] = Field(
        pattern=MONEY_PATTERN,
        description="Savings set aside this month, not spendable.",
    )
    left_to_spend_this_month: Optional[Money] = Field(
        pattern=MONEY_PATTERN,
        description="What is left of the plan this month after bills and savings, never more than the income leaves (the forecast's).",
    )
    income_shortfall: Optional[IncomeShortfallOut] = shortfall_field()
    bills_due_soon: List[SpendingNowBillOut]
    average_from_today: Optional[SpendingNowAverageOut] = Field(
        default=None,
        description=(
            "Only when the user asked for an average (include_average): THE average "
            "to give, what is left spread evenly over today and the days after it. "
            "Never added to available_now. Null otherwise, on the month's last day "
            "and when less than nothing is left: notes say so."
        ),
    )
    average: Optional[SpendingNowAverageOut] = Field(
        description=(
            "Only when the user asked for an average (include_average): the "
            "forecast for the days AFTER today if nothing more is spent today "
            "(get_budget_forecast.safe_daily_limit), with its own divisor and "
            "dates. Give it only as 'from tomorrow', beside average_from_today — "
            "never added to available_now. Null whenever average_from_today is."
        )
    )
    say: List[str] = Field(
        default_factory=list,
        description=(
            "What MITA says about today — the same sentences as "
            "show_financial_calendar and get_calendar_month.today_summary, e.g. "
            "'MITA suggests <amount> for <budget> through <date>. Your monthly "
            "<budget> limit is <limit>.' Say them as they are; empty without a "
            "saved plan."
        ),
    )
    balance_known: bool = Field(
        description="True only for a recent, complete user-reported balance. No bank connection."
    )
    basis: str
    question: Optional[str] = Field(
        description="The next concrete question to ask, in English: ask in the user's language."
    )
    notes: List[str]


class SpendingWindowsSetOut(_Out):
    status: Literal["saved", "unchanged", "reset"]
    year: int
    month: int
    line: str
    line_label: str
    decision: Literal["accept", "change", "limit_only", "reject", "reset"]
    windows: List[WindowOut] = Field(
        description="The line's periods now (none for a limit with no dates or a rejection)."
    )
    notes: List[str]


class HighlightOut(_Out):
    """One budget on the calendar's first screen ("MITA suggests"), once."""

    kind: Literal[
        "today",
        "not_recorded",
        "runs_out_early",
        "period",
        "next_purchase",
        "left",
        "reserve",
        "used_up",
        "over",
    ] = Field(
        description=(
            "today: money dated today; not_recorded: planned for a date that passed, "
            "nothing recorded; runs_out_early: goes faster than the plan's own days; "
            "period: a period open now; next_purchase: its next date is ahead; left: "
            "left for the rest of the month, on no date; reserve: kept for when it is "
            "needed; used_up / over: nothing left."
        )
    )
    category: str
    category_label: str
    amount: Money = money_field(
        "What can be spent on it: on its date (today, next_purchase), in its period, "
        "or for the rest of the month."
    )
    when: str = Field(
        description=(
            "What the amount is for, said beside it: 'left' (this month), 'today', a "
            "date or 'through' a date (en-US)."
        )
    )
    limit: Money = money_field("The budget's own monthly amount.")
    spent: Money = money_field("Recorded on it this month.")
    over: Money = money_field("Spent beyond its limit.")
    date: Optional[dt.date] = Field(
        default=None,
        description="The date it is about: the purchase's, or when it runs out.",
    )
    until: Optional[dt.date] = Field(
        default=None, description="The last date the amount is for."
    )
    detail: str = Field(description="Why it is here, in a few words (en-US).")
    pace: Optional[str] = Field(
        default=None,
        description="runs_out_early only: how much of it went in how many days.",
    )
    question: Optional[str] = Field(
        default=None,
        description=(
            "At most one budget has one: the answer that would improve the plan "
            "most. Ask it in the user's language, once."
        ),
    )


class AheadEventOut(_Out):
    date: dt.date
    kind: Literal["bill", "purchase", "payday"]
    name: str
    amount: Optional[Money] = Field(
        default=None,
        description=(
            "Still to pay for a bill; what can go on a purchase. Null for a payday: "
            "MITA does not know what will arrive."
        ),
        pattern=MONEY_PATTERN,
    )
    category: Optional[str] = None
    state: Optional[str] = Field(
        default=None,
        description=(
            "A bill's state, or why a purchase has the date: stated (a day the user "
            "named), proposed (MITA's date for their frequency), history (their "
            "habit)."
        ),
    )
    more: int = Field(default=0, description="Its further dates in the same month.")


class AheadWeekOut(_Out):
    """The rest of this week, through Sunday (never past the month's end)."""

    to_date: dt.date
    days: int = Field(description="Its days, today included.")
    bills: Money = money_field("Bills due in them, not paid yet.")
    purchases: Money = money_field(
        "Planned purchases dated in them. A likely purchase from the user's own "
        "records is not counted: it is money of a flexible budget (even_share)."
    )
    even_share: Optional[Money] = Field(
        default=None,
        description=(
            "What the flexible budgets have, spread evenly, for these days: "
            "arithmetic ('spread evenly that is about X through Sunday'), never a "
            "limit or advice. Null unless the user asked for an average."
        ),
        pattern=MONEY_PATTERN,
    )


class AheadOut(_Out):
    """What the user knows is coming from today: bills not paid yet, purchases
    with a date and their next payday. A date with nothing on it is empty: MITA
    invents no purchase to fill it."""

    today: List[AheadEventOut]
    tomorrow: List[AheadEventOut]
    later: List[AheadEventOut] = Field(
        description=(
            "After tomorrow, nearest first; each payment and each budget's purchases "
            "once, on their nearest date."
        )
    )
    week: AheadWeekOut
    spent_today: Money = money_field("Recorded today on everyday things.")
    left_before_today: Optional[Money] = Field(
        default=None,
        description=(
            "What was left to spend this month before today's everyday spending: "
            "with left_to_spend it shows what today changed."
        ),
        pattern=MONEY_PATTERN,
    )


class CalendarMonthOut(_Out):
    cash: Optional[CashOut] = None
    year: int
    month: int
    month_position: MonthPosition
    currency: str
    timezone: str = Field(description="IANA timezone the dates are in.")
    today: dt.date = Field(description="The user's local today.")
    plan_status: PlanStatus
    method: str
    paydays: List[dt.date] = Field(
        default_factory=list,
        description=(
            "The dates in this month the user said they are paid on. MITA does not "
            "know whether money arrived."
        ),
    )
    summary: CalendarSummaryOut
    highlights: List[HighlightOut] = Field(
        default_factory=list,
        description=(
            "Every everyday budget once with the one amount that can be spent on it, "
            "the most useful to look at now first. Empty for a month that has ended "
            "or without a plan."
        ),
    )
    ahead: Optional[AheadOut] = Field(
        default=None,
        description="What is coming from today. Null for another month than today's.",
    )
    categories: List[CalendarLineOut] = Field(
        description="The month's budget lines, largest plan first."
    )
    days: List[CalendarDayOut] = Field(
        description=(
            "Every date of the month, in order: what was recorded on it and what is "
            "scheduled for it (planned purchases, bills due). A flexible budget is "
            "on no date."
        )
    )
    bills: List[CalendarBillOut] = Field(
        description="Dates the user's saved payments fall on this month, with their state."
    )
    reminders: List[CalendarBillOut] = Field(
        description=(
            "Bills to remind the user of now: due within reminder_days of today (this "
            "month or early next month), due today, or — for the current month — past due "
            "and not paid. Ordered by due date."
        )
    )
    reminder_days: int = Field(
        description="How many days before its due date a bill is announced (a reminder, not an allocation)."
    )
    income_shortfall: Optional[IncomeShortfallOut] = shortfall_field()
    notes: List[str]
    suggestions: Optional[CalendarSuggestionsOut] = Field(
        default=None,
        description=(
            "Spending suggestions from today by category and date (2.11): from "
            "the approved plan and how the user spends each line. Null for an "
            "ended month or a month without a plan."
        ),
    )
    windows: Optional[CalendarWindowsOut] = Field(
        default=None,
        description=(
            "Periods for the lines MITA has no days for (2.12): proposed by MITA "
            "or the user's own. Null for an ended month or a month without a plan."
        ),
    )
    averages: Literal["omitted", "included"] = Field(
        default="omitted",
        description=(
            "omitted (default): every average a day (left_per_day, "
            "left_per_week, pace_per_day, planned_per_day, flexible_per_day, "
            "average_per_day) is null — MITA never offers a budget divided by "
            "days; included: the user asked for an average (include_averages), "
            "analytics only, never what to spend on a date."
        ),
    )
    today_summary: Optional[List[str]] = Field(
        default=None,
        description=(
            "What MITA says about today, the same sentences as "
            "show_financial_calendar's text and get_spending_now.say: the "
            "periods open today (what is left in each until its last date, with "
            "the budget's monthly limit — never an amount for today alone and "
            "never added to that limit), purchases dated today, money held from "
            "periods that ended, monthly limits with no dates, reserves and what "
            "changes next. Null unless this is the current month with a saved plan."
        ),
    )


class CalendarViewOut(_Out):
    cash: Optional[CashOut] = None
    year: int
    month: int
    month_position: MonthPosition
    currency: str
    plan_status: PlanStatus
    focus_date: Optional[dt.date] = Field(
        description="Date the calendar opens on, when one was asked for."
    )
    category: Optional[str] = Field(
        description="Budget line the calendar is filtered to, when one was asked for and found."
    )
    summary: CalendarSummaryOut
    income_shortfall: Optional[IncomeShortfallOut] = shortfall_field()
    reminders: List[CalendarBillOut] = Field(
        description="get_calendar_month reminders: bills due soon, due today or past due and not paid."
    )
    today_summary: Optional[List[str]] = Field(
        default=None,
        description=(
            "What MITA says about today, the same sentences as "
            "show_financial_calendar's text and get_spending_now.say: the "
            "periods open today (what is left in each until its last date, with "
            "the budget's monthly limit — never an amount for today alone and "
            "never added to that limit), purchases dated today, money held from "
            "periods that ended, monthly limits with no dates, reserves and what "
            "changes next. Null unless this is the current month with a saved plan."
        ),
    )
    shown: str = Field(
        description=(
            "What MITA sent to be shown. MITA cannot see whether the host drew "
            "it: if the calendar does not appear, show it again or read "
            "get_calendar_month — never save again. The figures are MITA's, "
            "not the arguments'."
        )
    )
    notes: List[str]


# --- get_regional_context (2.8, Milestone 2) -----------------------------------

RegionalIndicator = Literal[
    "household_energy_price",
    "consumer_price_inflation",
    "consumer_price_inflation_annual",
    "price_level_index",
    "household_spending_share",
]
RegionalCategory = Literal[
    "all_items",
    "food",
    "clothing",
    "housing",
    "household_energy",
    "transport",
    "fuel",
    "recreation",
    "restaurants",
    "electricity",
    "gas",
]


class RegionalStatisticOut(_Out):
    indicator: RegionalIndicator
    indicator_label: str = Field(
        description="What the figure measures, in plain words."
    )
    category: RegionalCategory
    category_label: str = Field(description="The category as the provider names it.")
    value: str = Field(
        description=(
            "The figure exactly as published, in its unit: e.g. 6.0 for a 6.0 % "
            "annual rise, 59.1 for a price level at 59.1 % of the EU average, 246 "
            "for 246 per mille of household spending, 0.135 for an average "
            "electricity price of 0.135 EUR per kWh (an amount only with currency)."
        )
    )
    display: str = Field(description="A short rendering with its unit, for a summary.")
    unit_kind: Literal[
        "percent_change", "index", "price_level_index", "per_mille", "currency_amount"
    ]
    unit: str
    currency: Optional[str] = Field(
        default=None,
        description="For an amount of money only: its ISO currency (never converted).",
    )
    base_period: Optional[str] = Field(
        description="For an index: what equals 100 (e.g. EU27_2020=100)."
    )
    period: str = Field(description="The reference period: YYYY-MM or YYYY.")
    stale: bool = Field(
        description=(
            "True when the figure is older than its usual publication cycle allows. "
            "Say how old it is; never present it as current."
        )
    )
    quality_flags: List[str] = Field(
        description=(
            "estimated / provisional (the provider's own flag), revised, "
            "break_suspected, extreme_value. Mention estimated or provisional."
        )
    )
    geographic_scope: str = Field(description="Always a whole country.")
    source: str = Field(description="Attribution to show with the figure.")
    provider: Literal["eurostat", "worldbank", "oecd"]
    dataset: str
    source_url: str = Field(description="The official request MITA's copy came from.")
    published_at: Optional[dt.datetime] = Field(
        description="When the provider last updated the dataset, if it says."
    )
    retrieved_at: dt.datetime = Field(description="When MITA last confirmed the value.")
    license: str
    limitation: str = Field(description="What this figure is not. Say it.")


class RegionalContextOut(_Out):
    status: Literal["available", "no_country", "turned_off", "unavailable"] = Field(
        description=(
            "no_country: the user has not confirmed a country (ask, then "
            "update_financial_profile country). turned_off: the user turned "
            "regional statistics off. unavailable: MITA has no figures for that "
            "country yet — say so; never estimate one."
        )
    )
    country: Optional[str]
    country_name: Optional[str]
    statistics: List[RegionalStatisticOut]
    spending_references: List[SpendingReferenceOut] = Field(
        default_factory=list,
        description=(
            "With topic household_spending (or no topic): what households in the "
            "country spend a month on food, clothing, home energy and fuel, on "
            "average, carried to recent prices — each available or "
            "insufficient_data with its reason."
        ),
    )
    notes: List[str]

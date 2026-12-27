"""Setup: what MITA knows about the user, and saving what they tell it.

Personalized onboarding (2.8, docs/chatgpt-app/personalization-2.8.md): the
status reports a derived onboarding stage and the region the user confirmed
(or the country of ChatGPT's approximate location, as a question to ask);
``update_financial_profile`` saves the optional facts the user states — their
country, how their income arrives — and their answers to setup questions
("no regular payments", "that is what I spend on", "skip it").
"""

from __future__ import annotations

from datetime import date as Date
from decimal import Decimal
from typing import Annotated, Dict, List, Literal, Optional, Sequence
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from mcp.server.mcpserver import Context, MCPServer
from mcp_types import CallToolResult
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from app.db.models import McpSetupAnswer, McpUserProfile, Transaction, User
from app.mcp import analytics, location_hint
from app.mcp.auth.scopes import FINANCE_WRITE, PROFILE_READ
from app.mcp.categories import label as category_label
from app.mcp.countries import country_code, country_name
from app.mcp.errors import ValidationError
from app.mcp.queries import obligation_reviews as review_queries
from app.mcp.queries import setup as setup_queries
from app.mcp.queries.periods import load_user_context
from app.mcp.queries.spending import spending_profile
from app.mcp.runtime import McpRuntime
from app.mcp.schemas import (
    CountrySuggestionOut,
    IncomeShortfallOut,
    KnownProfileOut,
    OnboardingOut,
    ProfileUpdateOut,
    RegionOut,
    SetupConflictOut,
    SetupQuestionOut,
    SetupStateOut,
    SetupStatusOut,
    SetupTopicOut,
    SpendingLineOut,
    SpendingProfileOut,
)
from app.mcp.serializers import money as money_text
from app.mcp.serializers import optional_money
from app.mcp.tools.common import (
    NO_MONEY_MOVEMENT,
    READ_ONLY_DISCLAIMER,
    month_shortfall,
    read_only_annotations,
    tool_meta,
    write_annotations,
)
from app.mcp.tools.inputs import money
from app.regional import us_reference
from app.services.core.engine.expense_tracker import lock_user_ledger
from app.services.core.engine.spending_schedule import KIND_NOT_APPLICABLE
from app.services.core.engine.user_budget_lines import is_user_line

STATUS_DESCRIPTION = (
    "Use at the start of any setup or budgeting request, and before asking the user "
    "for income, currency, timezone, household size or savings: reports what MITA "
    "already knows about this user (values included), which profile fields are "
    "still missing, whether a budget plan exists for the current month, and how "
    "many expenses, recurring expenses and savings goals are recorded, and how the "
    "user spends line by line (spending: stated purchase patterns, lines without "
    "one, MITA lines that do not apply). onboarding gives the setup stage, whether "
    "a budget would be preliminary or personalized, and the next questions to ask "
    "(a returning user is never asked again); region gives the country the user "
    "confirmed, or ChatGPT's approximate one as a question to ask. Ask only for "
    "missing_fields and onboarding.next_questions; never re-ask what is in "
    "'known' or 'spending'. MITA keeps this across all future conversations. "
    + READ_ONLY_DISCLAIMER
)

UPDATE_DESCRIPTION = (
    "Save facts the user states about their finances to their MITA profile: monthly "
    "net income, currency (ISO code such as EUR), timezone (IANA name such as "
    "Europe/Sofia), household size, and how much they want to save each month. "
    "Example phrasing (never values to save): 'I earn <income> net, there are two "
    "of us and I want to save <amount>' → monthly_net_income <income>, "
    "household_size 2, monthly_savings_target <amount> (and currency if not yet "
    "set). Optional, only when the user says so: the "
    "country where they usually live and spend money (ISO code, after they "
    "confirm it — ChatGPT's approximate location alone is not enough), whether "
    "their income is regular or varies, how often and on which days of the "
    "month it arrives, the least they receive in a month when it varies, "
    "how many of the household are children under 14 (children_under_14: "
    "MITA places the household's income in its country's official "
    "distribution with it), whether MITA may show regional statistics, for "
    "the United States the state they live in (us_state, e.g. 'US-CA'; DC is "
    "'US-DC'; never guessed from a timezone, currency or location) and — only "
    "if they want to compare, never needed for a budget — the household's "
    "gross annual income before tax in USD (household_gross_annual_income, "
    "or a range up to household_gross_annual_income_to): MITA places it among "
    "the state's household income fifths (Census ACS), never from the net "
    "monthly income; the user can ask MITA to forget the state "
    "(forget_us_state true) or that income "
    "(forget_household_gross_annual_income true): only what they name goes, "
    "and it is never sent again unless they state it again; and "
    "setup_answers: "
    "regular_payments none ('I have no regular payments'), everyday_spending "
    "described (the user has said what they regularly spend on — MITA then "
    "budgets only the lines they confirmed), or skipped for a question they "
    "prefer not to answer. Send only fields the user actually stated; never "
    "guess or estimate a value. Overwrites the previous value of each field sent. "
    "Does not change an already saved budget. Before a first budget, ask whether the "
    "user has regular payments (rent, utilities, loans, subscriptions) and save them "
    "with add_recurring_expense; then preview_monthly_budget. The currency cannot be "
    "changed once expenses are recorded, because MITA does not convert amounts; a "
    "new country changes neither the currency nor any saved budget. "
    + NO_MONEY_MOVEMENT
)

DESCRIBE_SPENDING = (
    "Before the first budget, ask once, in one short message, what the user "
    "spends on each month and how often they buy (their own amounts, e.g. fuel "
    "$200 a month, groceries every Wednesday, coffee whenever). The user can "
    "simply say it, by voice too. Save the patterns with save_spending_patterns "
    "and the amounts with preview_monthly_budget budget_lines. Optional: if they "
    "prefer to skip, MITA plans every line as a flexible budget."
)

OBLIGATIONS_FIRST = (
    "No regular payments are saved yet. Before building a first budget, ask once "
    "whether the user has any (rent, utilities, loans, subscriptions) and save each "
    "with add_recurring_expense; a budget previewed now assumes there are none. If "
    "they have none, save setup_answers regular_payments none."
)

PROFILE_FIELDS = (
    setup_queries.FIELD_INCOME,
    setup_queries.FIELD_CURRENCY,
    setup_queries.FIELD_TIMEZONE,
    setup_queries.FIELD_HOUSEHOLD,
    setup_queries.FIELD_SAVINGS,
)
FIELD_COUNTRY = "country"
FIELD_REGULARITY = "income_regularity"
FIELD_PAY_FREQUENCY = "pay_frequency"
FIELD_PAY_DAYS = "pay_days"
FIELD_MINIMUM = "minimum_monthly_income"
FIELD_REGIONAL = "regional_comparisons"
FIELD_ANSWERS = "setup_answers"
FIELD_CHILDREN = "children_under_14"
FIELD_US_STATE = "us_state"
FIELD_GROSS = "household_gross_annual_income"
UPDATED_ORDER = PROFILE_FIELDS + (
    FIELD_COUNTRY,
    FIELD_REGULARITY,
    FIELD_PAY_FREQUENCY,
    FIELD_PAY_DAYS,
    FIELD_MINIMUM,
    FIELD_REGIONAL,
    FIELD_ANSWERS,
    FIELD_CHILDREN,
    FIELD_US_STATE,
    FIELD_GROSS,
)

# Pay days make sense only for these frequencies (how many days each takes).
PAY_DAYS_FOR = {"monthly": 1, "twice_monthly": 2}

COUNTRY_SOURCE_STATED = "stated"
COUNTRY_SOURCE_HINT = "chatgpt_location_confirmed"
UNSTATED_COUNTRY = "ZZ"  # what ChatGPT sign-up stores: "not stated"

MonthlyIncome = money(
    "Monthly net income in the user's currency, as stated (at most two "
    "decimals). 0 only when the user says they have no income now.",
    maximum=Decimal("10000000.00"),
    allow_zero=True,
)
SavingsAmount = money(
    "Amount the user wants to save each month (0 if they want no fixed savings).",
    maximum=Decimal("10000000.00"),
    allow_zero=True,
)
MinimumIncome = money(
    "For income that varies: the least the user says they receive in a month, "
    "as stated (0 is allowed).",
    maximum=Decimal("10000000.00"),
    allow_zero=True,
)

SetupTopicIn = Literal[
    "regular_payments",
    "everyday_spending",
    "irregular_expenses",
    "income_schedule",
    "region",
]


class SetupAnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: Annotated[
        SetupTopicIn,
        Field(
            description=(
                "The setup question answered: regular_payments (rent, loans, "
                "bills, subscriptions), everyday_spending (what the user regularly "
                "spends on), irregular_expenses (annual bills, repairs, holidays, "
                "gifts), income_schedule, region."
            )
        ),
    ]
    answer: Annotated[
        Literal["none", "described", "skipped"],
        Field(
            description=(
                "none: the user said they have none (regular_payments, "
                "irregular_expenses). described: the user has told you what they "
                "regularly spend on and said that is it (everyday_spending), said "
                "the regular payments saved are all of them (regular_payments), or "
                "described their irregular expenses (irregular_expenses) — save "
                "what they described with the other tools first. skipped: the "
                "user prefers not to answer; MITA will not ask again and the "
                "budget stays preliminary. Never answer for the user."
            )
        ),
    ]


def known_profile(ctx) -> KnownProfileOut:
    return KnownProfileOut(
        next_income_date=ctx.next_income_date,
        monthly_net_income=(
            optional_money(ctx.stated_monthly_income)
            if setup_queries.income_set(ctx)
            else None
        ),
        currency=ctx.currency if setup_queries.currency_set(ctx) else None,
        timezone=ctx.timezone if setup_queries.timezone_set(ctx) else None,
        household_size=ctx.household_size,
        children_under_14=ctx.children_under_14,
        monthly_savings_target=optional_money(setup_queries.known_monthly_savings(ctx)),
        country=ctx.country,
        income_regularity=ctx.income_regularity,
        pay_frequency=ctx.pay_frequency,
        pay_days=list(ctx.pay_days),
        minimum_monthly_income=optional_money(ctx.minimum_monthly_income),
        us_state=ctx.us_state,
        household_gross_annual_income=optional_money(ctx.household_gross_income_min),
        household_gross_annual_income_to=(
            optional_money(ctx.household_gross_income_max)
            if ctx.household_gross_income_max is not None
            and ctx.household_gross_income_max != ctx.household_gross_income_min
            else None
        ),
    )


def region_out(ctx) -> RegionOut:
    hint = location_hint.current_country()
    return RegionOut(
        country=ctx.country,
        country_name=country_name(ctx.country) if ctx.country else None,
        source=ctx.country_source,
        regional_context=ctx.regional_context_enabled,
        suggestion=(
            CountrySuggestionOut(
                country=hint,
                country_name=country_name(hint),
                source="chatgpt_approximate_location",
            )
            if hint is not None and ctx.country is None
            else None
        ),
    )


def onboarding_out(state: setup_queries.SetupState) -> OnboardingOut:
    next_questions, optional_questions = state.open_topics()
    return OnboardingOut(
        stage=state.stage,
        budget_readiness=state.budget_readiness,
        topics=[
            SetupTopicOut(
                topic=topic,
                state=state.topic_state(topic),
                needed_for_personalized_budget=topic
                in setup_queries.PERSONALIZED_REQUIRES,
            )
            for topic in setup_queries.QUESTION_ORDER
        ],
        next_questions=next_questions,
        optional_questions=optional_questions,
    )


# One short question per topic, in the order the conversation asks (owner
# brief 2026-12-18, §5: two or three short steps, at most three related
# questions at a time). ChatGPT asks them in the user's language.
TOPIC_QUESTIONS: Dict[str, str] = {
    setup_queries.TOPIC_PROFILE: (
        "How much do you receive a month after tax, in which currency, and how "
        "many people does this budget cover?"
    ),
    setup_queries.TOPIC_REGION: (
        "Where do you usually live and spend money — the country (for the US, "
        "the state)?"
    ),
    setup_queries.TOPIC_INCOME_SCHEDULE: (
        "How often does your income arrive, on which days, and is it the same "
        "every month?"
    ),
    setup_queries.TOPIC_REGULAR_PAYMENTS: (
        "Do you pay rent or a mortgage, or have regular bills or loans? "
        "What amounts and due days should I plan for, if any?"
    ),
    setup_queries.TOPIC_EVERYDAY_SPENDING: (
        "How do you usually get around (car, public transport or something else) "
        "and eat (cooking at home or eating out)? What do those typically cost?"
    ),
    setup_queries.TOPIC_IRREGULAR_EXPENSES: (
        "Any irregular costs ahead — yearly bills, repairs, gifts, travel?"
    ),
}
# A topic partly known is asked as a follow-up, never the first question
# again (owner brief 2026-12-19, §4: do not repeat what was answered).
PARTIAL_QUESTIONS: Dict[str, str] = {
    setup_queries.TOPIC_REGULAR_PAYMENTS: (
        "Besides the regular payments already saved, are there any others?"
    ),
    setup_queries.TOPIC_EVERYDAY_SPENDING: (
        "Besides what you already told me, is there anything else you spend on "
        "in a normal month — or is that everything?"
    ),
}
MAX_QUESTIONS = 3
MAX_CONFLICTS = 5


def setup_conflicts(session, user_ctx, keys) -> List[SetupConflictOut]:
    """Saved payments still running that nobody confirmed (0047): asked about
    once, never assumed right or wrong — "MITA has a saved rent payment of
    700 €. Is it still current?" (owner brief 2026-12-18, §4)."""
    found = []
    for row in review_queries.unconfirmed_pending(session, user_ctx)[:MAX_CONFLICTS]:
        terms = review_queries.terms_of(row)
        label = terms.name or category_label(terms.category)
        if terms.recurrence == "monthly":
            rule = f"every month on day {terms.day_of_month or terms.first_date.day}"
        elif terms.recurrence == "weekly":
            rule = f"every {terms.first_date:%A}"
        else:
            rule = f"once, on {terms.first_date.isoformat()}"
        amount = money_text(terms.amount)
        found.append(
            SetupConflictOut(
                kind="unconfirmed_obligation",
                obligation_ref=keys.obligation_ref(user_ctx.user_id, row.id),
                name=label,
                category_label=category_label(terms.category),
                amount=amount,
                currency=user_ctx.currency,
                question=(
                    f"MITA has a saved payment '{label}' of {amount} "
                    f"{user_ctx.currency} ({rule}). Is it still current? (Yes / "
                    "Change it / Not mine)"
                ),
            )
        )
    return found


def next_step(
    state: setup_queries.SetupState,
    conflicts: Sequence[SetupConflictOut] = (),
    shortfall: Optional[IncomeShortfallOut] = None,
) -> str:
    """The one next action, everywhere it is reported: an unconfirmed saved
    payment is asked about before a budget is built on it, and a budget the
    income does not cover is never "ready"."""
    step = state.suggested_next_step
    if shortfall is not None and step in ("refine_plan", "record_expenses", "ready"):
        step = "review_budget"
    if conflicts and step in (
        "ask_about_obligations",
        "build_budget",
        "describe_spending",
        "refine_plan",
        "review_budget",
    ):
        # first whether a saved payment nobody confirmed is real, then
        # whether there are others (2.12: partly known payments are asked)
        return "review_obligations"
    return step


def _next_question(state: setup_queries.SetupState, topic: str) -> str:
    if topic == setup_queries.TOPIC_PROFILE:
        missing = [
            name
            for known, name in (
                (state.income_set, "monthly income after tax"),
                (state.currency_set, "currency"),
                (state.timezone_set, "time zone"),
                (state.household_size_set, "household size"),
            )
            if not known
        ]
        return "What should I use for your " + ", ".join(missing[:3]) + "?"
    if state.topic_state(topic) == setup_queries.STATE_PARTIAL:
        return PARTIAL_QUESTIONS.get(topic, TOPIC_QUESTIONS[topic])
    question = TOPIC_QUESTIONS[topic]
    if (
        topic == setup_queries.TOPIC_REGULAR_PAYMENTS
        and not state.savings_preference_set
    ):
        question += " How much would you like to set aside each month, if anything?"
    return question


def setup_state_out(
    state: setup_queries.SetupState,
    conflicts: Sequence[SetupConflictOut] = (),
    shortfall: Optional[IncomeShortfallOut] = None,
) -> SetupStateOut:
    """The one setup answer (owner brief 2026-12-18, §5): plan, profile,
    readiness, what is answered, conflicts, the next action and at most three
    questions — derived from what is stored on every call."""
    next_questions, _optional = state.open_topics()
    answered, unknown = [], []
    for topic in setup_queries.QUESTION_ORDER:
        if state.topic_state(topic) in (
            setup_queries.STATE_UNKNOWN,
            setup_queries.STATE_PARTIAL,
        ):
            unknown.append(topic)
        else:
            answered.append(topic)
    next_action = next_step(state, conflicts, shortfall)
    stop_reason = None
    if not state.profile_complete:
        stop_reason = "profile_incomplete"
    elif conflicts:
        stop_reason = "obligations_to_confirm"
    elif not state.monthly_plan_exists and state.needs_answers:
        stop_reason = "needs_answers"
    questions = [
        SetupQuestionOut(
            topic=topic,
            question=_next_question(state, topic),
        )
        for topic in next_questions
    ][:MAX_QUESTIONS]
    return SetupStateOut(
        plan=state.plan_state,
        profile="complete" if state.profile_complete else "incomplete",
        readiness=state.budget_readiness,
        answered_topics=answered,
        unknown_topics=unknown,
        conflicts=list(conflicts),
        next_action=next_action,
        questions=questions,
        stop_reason=stop_reason,
    )


def spending_out(profile) -> SpendingProfileOut:
    return SpendingProfileOut(
        lines=[
            SpendingLineOut(
                category=line.key,
                category_label=category_label(line.key),
                source="set_by_you" if is_user_line(line.key) else "calculated_by_mita",
                line_status=(
                    "user_confirmed"
                    if is_user_line(line.key)
                    or (
                        line.pattern is not None
                        and line.pattern.kind != KIND_NOT_APPLICABLE
                    )
                    else "mita_suggested"
                ),
                monthly_amount=optional_money(line.planned),
                pattern_stated=line.pattern is not None,
                spending_type=(
                    "planned"
                    if line.pattern is not None and line.pattern.kind == "planned"
                    else "flexible"
                ),
                pattern=line.words,
                only_this_month=line.only_this_month,
            )
            for line in profile.lines
        ],
        lines_without_pattern=profile.missing,
        not_applicable=list(profile.not_applicable),
    )


def setup_status_out(
    state: setup_queries.SetupState,
    ctx,
    profile=None,
    conflicts: Sequence[SetupConflictOut] = (),
    shortfall: Optional[IncomeShortfallOut] = None,
) -> SetupStatusOut:
    notes: List[str] = []
    if state.transaction_count == 0:
        notes.append("No expenses are recorded in MITA yet.")
    if not state.monthly_plan_exists:
        notes.append("No budget plan is saved for the current month yet.")
    if state.suggested_next_step == "ask_about_obligations":
        notes.append(OBLIGATIONS_FIRST)
    if conflicts:
        notes.append(
            f"{len(conflicts)} saved payment(s) were never confirmed by the user "
            "(state.conflicts). Ask each question once, in the user's words, with "
            "three answers — yes / change it / not mine — and answer it with "
            "review_recurring_expense. Never call an unpaid date a debt."
        )
    if state.suggested_next_step == "describe_spending":
        notes.append(DESCRIBE_SPENDING)
    if profile is not None and profile.not_in_plan:
        names = ", ".join(category_label(line) for line in profile.not_in_plan)
        notes.append(
            f"Described by the user but not in this month's saved plan: {names}. "
            "Nothing is budgeted for it there. Say so once and offer to preview "
            "the month with it (preview_monthly_budget)."
        )
    if profile is not None and profile.plan_exists and profile.missing:
        notes.append(
            f"MITA does not know when the user buys for {len(profile.missing)} "
            "line(s) of this month's plan (lines_without_pattern): they are "
            "flexible budgets with no purchase dates. Ask only if the user wants a "
            "day-by-day plan."
        )
    region = region_out(ctx)
    if region.suggestion is not None and state.stage != setup_queries.STAGE_ESTABLISHED:
        notes.append(
            "ChatGPT shared an approximate location in "
            f"{region.suggestion.country_name}. That is where the user is now, "
            "not necessarily where they live: ask whether they normally live and "
            f"spend money in {region.suggestion.country_name} or another country, "
            "and save only their answer (country), or setup_answers region skipped."
        )
    if state.stage == setup_queries.STAGE_ESTABLISHED:
        if state.suggested_next_step == "refine_plan":
            notes.append(
                "A returning user whose plan for this month was built on MITA's "
                "suggestions: do not repeat setup. Offer once to refine the plan, "
                "asking only state.questions; never block anything on it."
            )
        else:
            notes.append(
                "A returning user: do not repeat setup. optional_questions are "
                "only for when the user wants to update how MITA plans."
            )
    elif state.plan_state == setup_queries.PLAN_PAST_ONLY:
        notes.append(
            "An earlier month has a saved plan, this month has none: an old plan "
            "is no finished setup — ask only state.questions (never what 'known' "
            "holds), then preview this month."
        )
    return SetupStatusOut(
        profile_complete=state.profile_complete,
        income_set=state.income_set,
        currency_set=state.currency_set,
        timezone_set=state.timezone_set,
        household_size_set=state.household_size_set,
        savings_preference_set=state.savings_preference_set,
        monthly_plan_exists=state.monthly_plan_exists,
        current_month=f"{ctx.today.year:04d}-{ctx.today.month:02d}",
        transaction_count=state.transaction_count,
        recurring_expense_count=state.recurring_expense_count,
        savings_goal_count=state.savings_goal_count,
        months_of_history=state.months_of_history,
        missing_fields=state.missing_fields,
        suggested_next_step=next_step(state, conflicts, shortfall),
        known=known_profile(ctx),
        spending=(
            spending_out(profile)
            if profile is not None
            else SpendingProfileOut(
                lines=[], lines_without_pattern=[], not_applicable=[]
            )
        ),
        onboarding=onboarding_out(state),
        state=setup_state_out(state, conflicts, shortfall),
        income_shortfall=shortfall,
        region=region,
        notes=notes,
    )


def _differs(current, value) -> bool:
    if current is None:
        return True
    if isinstance(value, Decimal):
        return Decimal(str(current)) != value
    return current != value


def _valid_timezone(name: str) -> str:
    try:
        return ZoneInfo(name).key
    except (ZoneInfoNotFoundError, ValueError):
        raise ValidationError(
            "timezone must be an IANA timezone name such as 'Europe/Sofia'."
        ) from None


def _valid_us_state(code: str) -> str:
    found = us_reference.state(code)
    if found is None:
        raise ValidationError(
            f"'{code.strip()[:8]}' is not one of the 50 US states or DC (use "
            "ISO 3166-2, e.g. US-CA; DC is US-DC)."
        )
    return found.code


def _gross_range(low, high):
    """(lower, upper) of the stated gross annual income, or None when not
    sent; a single amount is (amount, None)."""
    if low is None:
        if high is not None:
            raise ValidationError(
                "household_gross_annual_income_to is the upper end of a range: send "
                "household_gross_annual_income with it."
            )
        return None
    low = Decimal(low).quantize(Decimal("0.01"))
    if high is None:
        return (low, None)
    high = Decimal(high).quantize(Decimal("0.01"))
    if high < low:
        raise ValidationError(
            "The range's upper end is below its lower end: check both with the user."
        )
    return (low, None if high == low else high)


def _valid_country(value: str) -> str:
    code = country_code(value)
    if code is None:
        raise ValidationError(
            "country must be the ISO 3166-1 alpha-2 code of the country the user "
            "named, e.g. 'BG' for Bulgaria."
        )
    return code


def _checked_answers(answers: Optional[List[SetupAnswerIn]]) -> Dict[str, str]:
    found: Dict[str, str] = {}
    for item in answers or ():
        if item.topic in found:
            raise ValidationError(
                f"setup_answers names {item.topic} twice; send one answer per topic."
            )
        if item.answer not in setup_queries.TOPIC_ANSWERS[item.topic]:
            allowed = ", ".join(sorted(setup_queries.TOPIC_ANSWERS[item.topic]))
            raise ValidationError(
                f"{item.topic} can be answered only with: {allowed}. A fact the "
                "user stated (a payment, an income schedule, a country) is saved "
                "with its own field or tool, not as an answer."
            )
        found[item.topic] = item.answer
    return found


def register(server: MCPServer, runtime: McpRuntime) -> None:
    @server.tool(
        name="get_setup_status",
        title="Check MITA setup",
        description=STATUS_DESCRIPTION,
        annotations=read_only_annotations("Check MITA setup"),
        meta=tool_meta(
            PROFILE_READ, "Checking your MITA setup…", "Checked your MITA setup"
        ),
    )
    async def get_setup_status(
        ctx: Context,
    ) -> Annotated[CallToolResult, SetupStatusOut]:
        def body(session, user_ctx):
            state = setup_queries.setup_state(session, user_ctx)
            if not state.setup_complete:
                analytics.emit("onboarding_started")
            return setup_status_out(
                state,
                user_ctx,
                spending_profile(session, user_ctx),
                conflicts=setup_conflicts(session, user_ctx, runtime.data_keys),
                shortfall=month_shortfall(session, user_ctx),
            )

        return await runtime.execute(
            "get_setup_status", PROFILE_READ, body, ctx=ctx, intent="onboarding"
        )

    @server.tool(
        name="update_financial_profile",
        title="Update MITA financial profile",
        description=UPDATE_DESCRIPTION,
        annotations=write_annotations(
            "Update MITA financial profile", destructive=True, idempotent=True
        ),
        meta=tool_meta(FINANCE_WRITE, "Saving your profile…", "Saved your profile"),
    )
    async def update_financial_profile(
        ctx: Context,
        next_income_date: Annotated[
            Optional[Date],
            Field(
                description="Only the date the user confirms for their next expected income. Never credit this to the balance. Synthetic pilot only."
            ),
        ] = None,
        forget_next_income_date: bool = False,
        monthly_net_income: Optional[MonthlyIncome] = None,
        currency: Annotated[
            Optional[str],
            Field(
                description="ISO 4217 currency code the user uses, e.g. 'EUR'.",
                pattern=r"^[A-Za-z]{3}$",
            ),
        ] = None,
        timezone: Annotated[
            Optional[str],
            Field(
                description="IANA timezone the user confirmed, e.g. 'Europe/Sofia'.",
                min_length=1,
                max_length=64,
            ),
        ] = None,
        household_size: Annotated[
            Optional[int],
            Field(
                description="Number of people the budget covers (1-20).", ge=1, le=20
            ),
        ] = None,
        children_under_14: Annotated[
            Optional[int],
            Field(
                description=(
                    "How many of the household are children under 14, only as the "
                    "user said (0 when none). Needs a household_size; at most "
                    "household_size - 1. MITA uses it to place the household's "
                    "income in its country's official distribution."
                ),
                ge=0,
                le=19,
            ),
        ] = None,
        monthly_savings_target: Optional[SavingsAmount] = None,
        country: Annotated[
            Optional[str],
            Field(
                description=(
                    "ISO 3166-1 alpha-2 code of the country where the user says "
                    "they usually live and spend money, e.g. 'BG'. Only after the "
                    "user confirmed it; never a city or address."
                ),
                pattern=r"^[A-Za-z]{2}$",
            ),
        ] = None,
        income_regularity: Annotated[
            Optional[Literal["regular", "variable"]],
            Field(
                description=(
                    "regular: about the same amount every month; variable: it "
                    "changes from month to month."
                )
            ),
        ] = None,
        pay_frequency: Annotated[
            Optional[
                Literal[
                    "monthly", "twice_monthly", "every_two_weeks", "weekly", "irregular"
                ]
            ],
            Field(description="How often the user's income arrives, as they said."),
        ] = None,
        pay_days: Annotated[
            Optional[List[Annotated[int, Field(ge=1, le=31)]]],
            Field(
                max_length=2,
                description=(
                    "Days of the month income usually arrives on (31 = the last "
                    "day): one for monthly, two for twice_monthly."
                ),
            ),
        ] = None,
        minimum_monthly_income: Optional[MinimumIncome] = None,
        regional_comparisons: Annotated[
            Optional[bool],
            Field(
                description=(
                    "Whether MITA may show statistics for the user's country "
                    "(false when the user turns them off)."
                )
            ),
        ] = None,
        setup_answers: Annotated[
            Optional[List[SetupAnswerIn]],
            Field(
                max_length=5,
                description=(
                    "Answers to setup questions that no other field records — "
                    "only what the user said."
                ),
            ),
        ] = None,
        us_state: Annotated[
            Optional[str],
            Field(
                description=(
                    "United States only: the state the user says they live in, as "
                    "ISO 3166-2 'US-XX' (DC is 'US-DC'). Never guessed. After "
                    "the user asked MITA to forget it, only if they name a "
                    "state again."
                ),
                pattern=r"^[Uu][Ss]-[A-Za-z]{2}$",
            ),
        ] = None,
        household_gross_annual_income: Annotated[
            Optional[Decimal],
            Field(
                gt=0,
                le=100_000_000,
                max_digits=12,
                decimal_places=2,
                description=(
                    "United States only, optional: the whole household's income "
                    "before tax for a year, in USD, as the user stated it (the "
                    "lower end of a range). Only for comparing with the state's "
                    "income fifths; a budget never needs it."
                ),
            ),
        ] = None,
        household_gross_annual_income_to: Annotated[
            Optional[Decimal],
            Field(
                gt=0,
                le=100_000_000,
                max_digits=12,
                decimal_places=2,
                description="The upper end when the user gave a range.",
            ),
        ] = None,
        forget_us_state: Annotated[
            Optional[bool],
            Field(
                description=(
                    "true only when the user asks MITA to forget which US state "
                    "they live in: MITA removes the state and nothing else. The "
                    "country, the incomes, the savings target, the expenses, the "
                    "spending patterns and every saved budget stay; MITA then "
                    "uses no state's prices and places the household in no "
                    "income fifth. Never together with us_state."
                )
            ),
        ] = None,
        forget_household_gross_annual_income: Annotated[
            Optional[bool],
            Field(
                description=(
                    "true only when the user asks MITA to forget the household's "
                    "gross annual income: MITA removes it, and with it the "
                    "state income fifth it was placed in. The account, the "
                    "country, the state, the monthly net income and every "
                    "budget stay."
                )
            ),
        ] = None,
    ) -> Annotated[CallToolResult, ProfileUpdateOut]:
        async def body(session, user_ctx, call):
            forget_state = forget_us_state is True
            if forget_state and us_state is not None:
                raise ValidationError(
                    "Send either us_state or forget_us_state, not both."
                )
            forget_gross = forget_household_gross_annual_income is True
            if forget_gross and (
                household_gross_annual_income is not None
                or household_gross_annual_income_to is not None
            ):
                raise ValidationError(
                    "Send either household_gross_annual_income or "
                    "forget_household_gross_annual_income, not both."
                )
            sent = {
                setup_queries.FIELD_INCOME: monthly_net_income,
                setup_queries.FIELD_CURRENCY: currency.upper() if currency else None,
                setup_queries.FIELD_TIMEZONE: (
                    _valid_timezone(timezone) if timezone is not None else None
                ),
                setup_queries.FIELD_HOUSEHOLD: household_size,
                FIELD_CHILDREN: children_under_14,
                setup_queries.FIELD_SAVINGS: monthly_savings_target,
                FIELD_COUNTRY: _valid_country(country) if country is not None else None,
                FIELD_REGULARITY: income_regularity,
                FIELD_PAY_FREQUENCY: pay_frequency,
                FIELD_PAY_DAYS: (
                    sorted(set(pay_days)) if pay_days is not None else None
                ),
                FIELD_MINIMUM: minimum_monthly_income,
                FIELD_REGIONAL: regional_comparisons,
                FIELD_ANSWERS: _checked_answers(setup_answers) or None,
                FIELD_US_STATE: _valid_us_state(us_state) if us_state else None,
                FIELD_GROSS: _gross_range(
                    household_gross_annual_income, household_gross_annual_income_to
                ),
            }
            sent = {k: v for k, v in sent.items() if v is not None}
            change_date = next_income_date is not None or forget_next_income_date
            if change_date:
                from app.services.financial_features import enabled

                if not enabled("MONEY_ON_HAND", user_ctx):
                    raise ValidationError(
                        "Expected income dates are limited to the synthetic pilot."
                    )
                if next_income_date and (
                    forget_next_income_date or next_income_date < user_ctx.today
                ):
                    raise ValidationError(
                        "Confirm one expected date today or later, or forget the date."
                    )
            if not sent and not forget_state and not forget_gross and not change_date:
                raise ValidationError(
                    "Send at least one field the user stated: monthly_net_income, "
                    "currency, timezone, household_size, children_under_14, "
                    "monthly_savings_target, country, income_regularity, "
                    "pay_frequency, pay_days, minimum_monthly_income, "
                    "regional_comparisons, setup_answers, us_state, "
                    "household_gross_annual_income, forget_us_state or "
                    "forget_household_gross_annual_income."
                )
            answers_sent: Dict[str, str] = sent.get(FIELD_ANSWERS, {})
            if FIELD_COUNTRY in sent and setup_queries.TOPIC_REGION in answers_sent:
                raise ValidationError(
                    "Send either the user's country or region skipped, not both."
                )
            if (
                FIELD_REGULARITY in sent
                and setup_queries.TOPIC_INCOME_SCHEDULE in answers_sent
            ):
                raise ValidationError(
                    "Send either how the user's income arrives or income_schedule "
                    "skipped, not both."
                )

            def write(s) -> ProfileUpdateOut:
                lock_user_ledger(s, user_ctx.user_id)
                user = s.get(User, user_ctx.user_id)
                # Locked: two concurrent updates (a household size and its
                # children) are checked one after the other, never combined
                # into a pair the 0046 CHECK refuses with an internal error.
                profile = s.get(McpUserProfile, user_ctx.user_id, with_for_update=True)
                had_confirmed = bool(
                    profile
                    and (
                        profile.income_confirmed_at
                        or profile.currency_confirmed_at
                        or profile.timezone_confirmed_at
                        or profile.savings_confirmed_at
                        or profile.household_size is not None
                    )
                )
                before = setup_queries.setup_state(s, user_ctx)

                income = sent.get(
                    setup_queries.FIELD_INCOME,
                    user_ctx.stated_monthly_income if before.income_set else None,
                )
                savings = sent.get(setup_queries.FIELD_SAVINGS)
                if savings is not None and income is not None and savings > income:
                    raise ValidationError(
                        "monthly_savings_target cannot be more than the monthly net "
                        "income. Check both amounts with the user."
                    )
                new_currency = sent.get(setup_queries.FIELD_CURRENCY)
                if (
                    new_currency is not None
                    and new_currency != (user.currency or "").upper()
                    and s.scalar(
                        select(func.count(Transaction.id)).where(
                            Transaction.user_id == user_ctx.user_id,
                            Transaction.deleted_at.is_(None),
                        )
                    )
                ):
                    raise ValidationError(
                        "The currency cannot be changed after expenses have been "
                        "recorded: MITA does not convert existing amounts."
                    )

                # The income schedule, as it will be after this call.
                regularity = sent.get(FIELD_REGULARITY, user_ctx.income_regularity)
                frequency = sent.get(FIELD_PAY_FREQUENCY, user_ctx.pay_frequency)
                minimum = sent.get(FIELD_MINIMUM)
                if minimum is not None:
                    if regularity != "variable":
                        raise ValidationError(
                            "minimum_monthly_income is only for income that varies: "
                            "send income_regularity variable with it."
                        )
                    if income is not None and minimum > income:
                        raise ValidationError(
                            "minimum_monthly_income cannot be more than the monthly "
                            "net income MITA plans on. Check both amounts with the "
                            "user."
                        )
                days = sent.get(FIELD_PAY_DAYS)
                if days is not None:
                    needed = PAY_DAYS_FOR.get(frequency or "")
                    if needed is None:
                        raise ValidationError(
                            "pay_days are days of the month: send them with "
                            "pay_frequency monthly (one day) or twice_monthly (two)."
                        )
                    if len(days) != needed:
                        raise ValidationError(
                            f"pay_frequency {frequency} takes {needed} pay day(s)."
                        )
                if (
                    answers_sent.get(setup_queries.TOPIC_REGULAR_PAYMENTS)
                    == setup_queries.ANSWER_NONE
                    and before.recurring_expense_count
                ):
                    raise ValidationError(
                        f"MITA has {before.recurring_expense_count} saved regular "
                        "payment(s) for this user, so 'none' does not fit. Check "
                        "with the user (get_recurring_expenses)."
                    )

                now = call.now
                if profile is None:
                    profile = McpUserProfile(
                        user_id=user_ctx.user_id,
                        pay_days=[],
                        regional_context_enabled=True,
                    )
                    s.add(profile)
                changed: List[str] = []
                if change_date and profile.next_income_date != next_income_date:
                    profile.next_income_date = next_income_date
                    profile.income_date_confirmed_at = now if next_income_date else None
                    profile.income_date_source = "user" if next_income_date else None
                    changed.append("next_income_date")

                def confirm(field: str, attr: str, column: str, value) -> None:
                    """Store a stated value on ``users`` and mark it confirmed.

                    Confirming a value equal to the column default (e.g. a
                    user who really is on UTC) is still a change: MITA did not
                    know it before."""
                    if _differs(getattr(user, column), value):
                        setattr(user, column, value)
                        changed.append(field)
                    elif getattr(profile, attr) is None:
                        changed.append(field)
                    setattr(profile, attr, getattr(profile, attr) or now)

                def keep(field: str, attr: str, value) -> None:
                    if getattr(profile, attr) != value:
                        setattr(profile, attr, value)
                        changed.append(field)

                def drop_us_state() -> None:
                    """The state wherever MITA keeps one: the profile, and the
                    account's region when that names a state ("US-CA" puts the
                    budget engine on California's rules)."""
                    in_region = us_reference.names_state(user.region)
                    if profile.us_state is None and not in_region:
                        return
                    profile.us_state = None
                    if in_region:
                        user.region = None
                    changed.append(FIELD_US_STATE)

                def drop_gross_income() -> None:
                    if (
                        profile.household_gross_income_min is None
                        and profile.household_gross_income_max is None
                        and profile.household_gross_income_year is None
                    ):
                        return
                    profile.household_gross_income_min = None
                    profile.household_gross_income_max = None
                    profile.household_gross_income_year = None
                    changed.append(FIELD_GROSS)

                if setup_queries.FIELD_INCOME in sent:
                    confirm(
                        setup_queries.FIELD_INCOME,
                        "income_confirmed_at",
                        "monthly_income",
                        sent[setup_queries.FIELD_INCOME],
                    )
                if setup_queries.FIELD_SAVINGS in sent:
                    confirm(
                        setup_queries.FIELD_SAVINGS,
                        "savings_confirmed_at",
                        "savings_goal",
                        sent[setup_queries.FIELD_SAVINGS],
                    )
                if setup_queries.FIELD_CURRENCY in sent:
                    confirm(
                        setup_queries.FIELD_CURRENCY,
                        "currency_confirmed_at",
                        "currency",
                        new_currency,
                    )
                if setup_queries.FIELD_TIMEZONE in sent:
                    confirm(
                        setup_queries.FIELD_TIMEZONE,
                        "timezone_confirmed_at",
                        "timezone",
                        sent[setup_queries.FIELD_TIMEZONE],
                    )
                if setup_queries.FIELD_HOUSEHOLD in sent:
                    if profile.household_size != household_size:
                        profile.household_size = household_size
                        changed.append(setup_queries.FIELD_HOUSEHOLD)
                        if (
                            FIELD_CHILDREN not in sent
                            and profile.children_under_14 is not None
                            and profile.children_under_14 > household_size - 1
                        ):
                            # A smaller household than its stated children:
                            # what the user said no longer fits, so it is
                            # forgotten rather than guessed.
                            profile.children_under_14 = None
                            changed.append(FIELD_CHILDREN)
                if FIELD_CHILDREN in sent:
                    size = profile.household_size
                    if size is None:
                        raise ValidationError(
                            "children_under_14 needs the household size: ask how "
                            "many people the budget covers and send both."
                        )
                    if children_under_14 > size - 1:
                        raise ValidationError(
                            f"children_under_14 ({children_under_14}) must leave at "
                            f"least one person aged 14 or over in a household of "
                            f"{size}."
                        )
                    if profile.children_under_14 != children_under_14:
                        profile.children_under_14 = children_under_14
                        changed.append(FIELD_CHILDREN)

                old_country = user_ctx.country
                if FIELD_COUNTRY in sent:
                    code = sent[FIELD_COUNTRY]
                    source = (
                        COUNTRY_SOURCE_HINT
                        if location_hint.current_country() == code
                        else COUNTRY_SOURCE_STATED
                    )
                    if (
                        old_country != code
                        or profile.country_source != source
                        or (user.country or "").upper() != code
                    ):
                        changed.append(FIELD_COUNTRY)
                    user.country = code
                    if user.region and not str(user.region).upper().startswith(code):
                        # An app region of another country ("US-CA") would keep
                        # the engine on that country's rules.
                        user.region = None
                    profile.country_source = source
                    profile.country_confirmed_at = now  # last confirmation
                    _clear_answer(s, user_ctx.user_id, setup_queries.TOPIC_REGION)
                    if code != "US" or old_country != "US":
                        # A state and a gross income belong to a confirmed US:
                        # another country forgets them rather than keep a wrong
                        # place. Neither can be saved before the US is
                        # confirmed, so what is found when it is confirmed
                        # again was left by an earlier "I'd rather not say"
                        # (until 2.13.0) and never comes back by itself.
                        if profile.us_state is not None:
                            profile.us_state = None
                            changed.append(FIELD_US_STATE)
                        drop_gross_income()
                us_country = sent.get(FIELD_COUNTRY, old_country)
                if FIELD_US_STATE in sent or FIELD_GROSS in sent:
                    if us_country != "US":
                        raise ValidationError(
                            "us_state and household_gross_annual_income are for the "
                            "United States: confirm the country with the user and "
                            "send country US with them."
                        )
                if FIELD_US_STATE in sent and profile.us_state != sent[FIELD_US_STATE]:
                    profile.us_state = sent[FIELD_US_STATE]
                    changed.append(FIELD_US_STATE)
                # P-1b and P-1 (privacy): only what the user names goes — the
                # account, the country, the other fact and every budget stay
                if forget_state:
                    drop_us_state()
                if forget_gross:
                    drop_gross_income()
                if FIELD_GROSS in sent:
                    low, high = sent[FIELD_GROSS]
                    if (
                        profile.household_gross_income_min != low
                        or profile.household_gross_income_max != high
                    ):
                        profile.household_gross_income_min = low
                        profile.household_gross_income_max = high
                        profile.household_gross_income_year = user_ctx.today.year
                        changed.append(FIELD_GROSS)
                if FIELD_REGULARITY in sent:
                    keep(FIELD_REGULARITY, "income_regularity", regularity)
                    if (
                        regularity != "variable"
                        and profile.minimum_monthly_income is not None
                    ):
                        profile.minimum_monthly_income = None
                        changed.append(FIELD_MINIMUM)
                    _clear_answer(
                        s, user_ctx.user_id, setup_queries.TOPIC_INCOME_SCHEDULE
                    )
                if FIELD_PAY_FREQUENCY in sent:
                    keep(FIELD_PAY_FREQUENCY, "pay_frequency", frequency)
                    if (
                        days is None
                        and list(profile.pay_days or [])
                        and (PAY_DAYS_FOR.get(frequency) != len(profile.pay_days))
                    ):
                        profile.pay_days = []  # days no longer fit the frequency
                        changed.append(FIELD_PAY_DAYS)
                if days is not None:
                    keep(FIELD_PAY_DAYS, "pay_days", list(days))
                if minimum is not None:
                    if _differs(profile.minimum_monthly_income, minimum):
                        profile.minimum_monthly_income = minimum
                        changed.append(FIELD_MINIMUM)
                if FIELD_REGIONAL in sent:
                    keep(
                        FIELD_REGIONAL, "regional_context_enabled", regional_comparisons
                    )

                for topic, answer in answers_sent.items():
                    if (
                        topic == setup_queries.TOPIC_REGION
                        and answer == setup_queries.ANSWER_SKIPPED
                    ):
                        # The user prefers not to say: no country is used, and
                        # nothing that names a place or belongs to one stays —
                        # said again, a country never brings them back.
                        user.country = UNSTATED_COUNTRY
                        profile.country_source = None
                        profile.country_confirmed_at = None
                        drop_us_state()
                        drop_gross_income()
                        user.region = None
                    row = s.get(McpSetupAnswer, (user_ctx.user_id, topic))
                    if row is None:
                        s.add(
                            McpSetupAnswer(
                                user_id=user_ctx.user_id,
                                topic=topic,
                                answer=answer,
                                answered_at=now,
                            )
                        )
                    elif row.answer != answer:
                        row.answer = answer
                        row.answered_at = now
                    else:
                        continue
                    if FIELD_ANSWERS not in changed:
                        changed.append(FIELD_ANSWERS)
                if changed:
                    user.updated_at = now
                    profile.updated_at = now
                s.flush()

                after_ctx = load_user_context(s, user_ctx.user_id, now=now)
                after = setup_queries.setup_state(s, after_ctx)
                conflicts = setup_conflicts(s, after_ctx, runtime.data_keys)
                shortfall = month_shortfall(s, after_ctx)
                s.commit()

                fields = [f for f in UPDATED_ORDER if f in changed]
                if fields:
                    analytics.emit(
                        (
                            "financial_profile_updated"
                            if had_confirmed
                            else "financial_profile_created"
                        ),
                        fields=sorted(fields),
                    )
                if after.setup_complete and not before.setup_complete:
                    analytics.emit("onboarding_completed")

                notes = _update_notes(changed, after, after_ctx, answers_sent)
                if forget_state:
                    notes[:0] = _forgotten_state_notes(changed, forget_gross, after_ctx)
                elif forget_gross and FIELD_GROSS in changed:
                    notes.insert(
                        0,
                        "MITA forgot the household's gross annual income. The "
                        "account, the country, the state, the monthly net income "
                        "and the saved budgets are unchanged. MITA no longer "
                        "places the household among the state's income fifths, "
                        "and its US estimates no longer use an income group.",
                    )
                return ProfileUpdateOut(
                    status="updated" if changed else "unchanged",
                    updated_fields=fields
                    + (["next_income_date"] if "next_income_date" in changed else []),
                    profile=known_profile(after_ctx),
                    profile_complete=after.profile_complete,
                    missing_fields=after.missing_fields,
                    suggested_next_step=next_step(after, conflicts, shortfall),
                    onboarding=onboarding_out(after),
                    state=setup_state_out(after, conflicts, shortfall),
                    income_shortfall=shortfall,
                    region=region_out(after_ctx),
                    notes=notes,
                )

            return await session.run_sync(write)

        return await runtime.execute_write(
            "update_financial_profile",
            FINANCE_WRITE,
            body,
            ctx=ctx,
            intent="profile_update",
        )


def _forgotten_state_notes(changed, with_income: bool, after_ctx) -> List[str]:
    """P-1b: what MITA forgot, what stayed and what it changes. Says "nothing
    else changed" only when that is so."""
    gone = [FIELD_US_STATE] if FIELD_US_STATE in changed else []
    if with_income and FIELD_GROSS in changed:
        gone.append(FIELD_GROSS)
    if not gone:
        return ["MITA holds no US state for this user, so there was nothing to forget."]
    what = " and ".join(
        {
            FIELD_US_STATE: "the US state",
            FIELD_GROSS: "the household's gross annual income",
        }[field]
        for field in gone
    )
    if set(changed) == set(gone):
        incomes = "the monthly net income" if FIELD_GROSS in gone else "the incomes"
        kept = (
            f"MITA forgot {what}. Nothing else changed: the country, {incomes}, the "
            "savings target, the recorded expenses, the spending patterns and the "
            "saved budgets are as they were."
        )
    else:
        kept = (
            f"MITA forgot {what} and saved the other facts sent. The recorded "
            "expenses, the spending patterns and the saved budgets are as they were."
        )
    notes = [
        f"{kept} From the next preview MITA uses no state's prices and places the "
        "household in no income fifth. Send us_state again only if the user names "
        "a state again."
    ]
    if after_ctx.household_gross_income_min is not None:
        notes.append(
            "The household's gross annual income stays saved, but MITA does not "
            "use it without a state. MITA forgets it too if the user asks."
        )
    return notes


def _clear_answer(s, user_id, topic: str) -> None:
    """A fact the user now stated replaces an earlier "skipped"."""
    row = s.get(McpSetupAnswer, (user_id, topic))
    if row is not None:
        s.delete(row)


def _update_notes(changed, after, after_ctx, answers_sent) -> List[str]:
    notes: List[str] = []
    if (
        setup_queries.FIELD_INCOME in changed or setup_queries.FIELD_SAVINGS in changed
    ) and after.monthly_plan_exists:
        notes.append(
            "The saved budget for this month is unchanged. Preview a new "
            "budget (preview_monthly_budget) to plan with the new figures."
        )
    if setup_queries.FIELD_TIMEZONE in changed:
        notes.append("Days and months are now counted in the new timezone.")
    if FIELD_COUNTRY in changed and after_ctx.country:
        notes.append(
            f"MITA now uses {country_name(after_ctx.country)} as the user's country. "
            "The currency, recorded expenses and saved budgets are unchanged."
        )
    if answers_sent.get(
        setup_queries.TOPIC_REGION
    ) == setup_queries.ANSWER_SKIPPED and (
        FIELD_ANSWERS in changed or FIELD_US_STATE in changed or FIELD_GROSS in changed
    ):
        us_facts = [
            words
            for field, words in (
                (FIELD_US_STATE, "the US state"),
                (FIELD_GROSS, "the household's gross annual income"),
            )
            if field in changed
        ]
        forgot = f", and MITA forgot {' and '.join(us_facts)}" if us_facts else ""
        notes.append(
            f"No country is kept for the user{forgot}; MITA will not ask again "
            "unless they bring it up."
        )
    if (
        answers_sent.get(setup_queries.TOPIC_EVERYDAY_SPENDING)
        == setup_queries.ANSWER_DESCRIBED
        and FIELD_ANSWERS in changed
    ):
        notes.append(
            "From the next preview, MITA budgets only the lines the user confirmed "
            "(their own lines and stated patterns); MITA's other lines are listed "
            "in not_included with what MITA would suggest. A saved plan changes "
            "only when the user previews and saves it."
        )
    skipped = sorted(
        topic
        for topic, answer in answers_sent.items()
        if answer == setup_queries.ANSWER_SKIPPED
        and topic != setup_queries.TOPIC_REGION
    )
    if skipped and FIELD_ANSWERS in changed:
        notes.append(
            "Skipped: "
            + ", ".join(skipped)
            + ". MITA will not ask again unless the user brings it up; a budget "
            "stays preliminary where it depends on them."
        )
    if (
        FIELD_ANSWERS in changed
        or FIELD_REGULARITY in changed
        or FIELD_MINIMUM in changed
    ) and after.monthly_plan_exists:
        notes.append(
            "The saved plan for this month is unchanged; preview it again "
            "(preview_monthly_budget) to show the effect and save only after a yes."
        )
    if after.suggested_next_step == "ask_about_obligations":
        notes.append(OBLIGATIONS_FIRST)
    return notes

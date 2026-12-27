from __future__ import annotations

import calendar
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, List, Literal, Optional

from mcp.server.mcpserver import Context, MCPServer
from mcp_types import CallToolResult
from pydantic import BaseModel, ConfigDict, Field

from app.mcp import analytics
from app.mcp.auth.scopes import FINANCE_READ, FINANCE_WRITE
from app.mcp.categories import CALCULATED_BY_MITA, PLAN_LABELS, SET_BY_YOU
from app.mcp.categories import label as category_label
from app.mcp.categories import source_of
from app.mcp.countries import country_name
from app.mcp.crypto import MAX_DRAFT_TOKEN_CHARS
from app.mcp.errors import ValidationError
from app.mcp.queries import (
    budget_draft,
    described,
    ledger,
    own_amounts,
    personalization,
    plan,
    regional,
)
from app.mcp.queries import setup as setup_queries
from app.mcp.queries.periods import load_user_context, month_days, resolve_month
from app.mcp.runtime import McpRuntime
from app.mcp.schemas import (
    AllocationOut,
    AmountSetOut,
    BudgetPreviewOut,
    BudgetSavedOut,
    BudgetStatusOut,
    CarriedLineOut,
    CarriedOverOut,
    DataSourceOut,
    DescribedLineOut,
    ExcludedLineOut,
    FinancialSummaryOut,
    ForecastOut,
    FreedLineOut,
    FreedMoneyOut,
    HistoryUsedOut,
    LeftOutLineOut,
    LineRecommendationOut,
    NotIncludedLineOut,
    ObligationOut,
    PersonalizationOut,
    PlanChangeOut,
    PlannedPurchaseOut,
    RecommendationSummaryOut,
    RegionalComparisonOut,
    RegionalSummaryOut,
    ScheduleChangeOut,
    ScheduleOut,
    UnconfirmedMoneyOut,
    UnfundedLineOut,
    VariableIncomeOut,
)
from app.mcp.serializers import (
    budget_status_out,
    financial_summary_out,
    forecast_out,
    money,
    optional_money,
)
from app.mcp.today_words import say_day, say_days, say_money
from app.mcp.tools import personalization as personalization_tools
from app.mcp.tools import regional as regional_tools
from app.mcp.tools.common import (
    NO_MONEY_MOVEMENT,
    READ_ONLY_DISCLAIMER,
    SHORTFALL_FIRST,
    read_only_annotations,
    tool_meta,
    write_annotations,
)
from app.mcp.tools.inputs import SpendingPatternIn
from app.mcp.tools.inputs import money as money_input
from app.mcp.writes import budget as budget_writes
from app.regional import catalog
from app.regional import income_position as position_engine
from app.regional import reference as reference_engine
from app.regional import us_spending
from app.services.core.engine.counted_purchases import IS_PURCHASES
from app.services.core.engine.spending_rhythm import RESERVE, rhythm_of
from app.services.core.engine.spending_schedule import (
    dates_are_stated,
    describe,
    describe_once,
)
from app.services.core.engine.user_budget_lines import ENGINE_BUCKETS, MAX_LABEL_CHARS
from app.services.expense_lines import line_map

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

PLAN_NOTE = (
    "If MITA has not generated a plan for the month, plan_status is 'not_generated' and "
    "no budget figure is estimated."
)

SUMMARY_DESCRIPTION = (
    "One-month overview of the user's MITA finances: the monthly income the user "
    "entered (self-reported, may be null), the month's total budget plan, total "
    "recorded spending, what remains of the plan, the transaction count and the three "
    "largest spending categories. top_categories is not a full breakdown: spending "
    "outside those three is in other MITA categories, which get_spending_breakdown "
    "lists by name — do not report that remainder as a category of its own. Months "
    "follow the user's timezone; default is the current month. What is free to "
    "spend is left_to_spend, never remaining_total. "
    + SHORTFALL_FIRST
    + PLAN_NOTE
    + " "
    + READ_ONLY_DISCLAIMER
)

STATUS_DESCRIPTION = (
    "Budget vs. actual for one month, per category: planned amount, spent, remaining, "
    "percent used and a state (within_budget, over_budget, unplanned_spending, "
    "not_started), plus today's planned/spent/remaining for the current month (today "
    "counts spending allocations only, not money set aside for savings or goals; "
    "its everyday_* figures also leave out bills planned for today, which are not "
    "free to spend). "
    "Allocations are MITA's persisted daily plan (including any automatic "
    "redistribution MITA already applied); spending is the user's recorded expenses. "
    "Each line has category_label, MITA's display name, and category_codes: expenses "
    "are shown on the line of the plan category they spend from (expenses recorded as "
    "'gas' with the 'transport gas' plan, as 'Fuel'). "
    + SHORTFALL_FIRST
    + PLAN_NOTE
    + " "
    + READ_ONLY_DISCLAIMER
)

FORECAST_DESCRIPTION = (
    "Project where the user's budget lands at month end at the current pace, using "
    "MITA's forecast engine: daily pace so far, safe daily amount for the remaining "
    "days, projected month-end spend and balance, a status (on_track / warning / "
    "danger / no_data) and the categories spending 1.2× faster than planned. The safe "
    "daily amount never counts as spendable the money the plan sets aside for "
    "savings, goals or investments (savings_set_aside) or the money the month's bills "
    "still need (commitments_reserved), and never more than the monthly income "
    "leaves (not_covered_by_income). Use method and notes to distinguish the "
    "legacy all-spending trend from the pilot projection of confirmed routine "
    "expenses, unpaid obligations and dated purchases. Never treat an uncertain "
    "scenario as a verdict. " + SHORTFALL_FIRST + PLAN_NOTE + " " + READ_ONLY_DISCLAIMER
)


PREVIEW_DESCRIPTION = (
    "Build a monthly budget for the user to REVIEW — nothing is saved. Use it for "
    "'Build my budget for this month' or to change an existing plan. MITA computes "
    "it from what the user stated (monthly net income, monthly savings target, "
    "household, country), their saved recurring obligations and deterministic "
    "rules: each of MITA's own lines takes its amount from the strongest evidence "
    "(amount_basis) — purchases the user described with their usual amount, then "
    "their own history on the line (at least two purchase days in each of at "
    "least two fully recorded months), then official "
    "figures for their income group (income_position). Ask about missing "
    "amounts. Treat any legacy generic share as unconfirmed. "
    "Unallocated income is outside the plan. Never count it as cash. "
    "When the user states their own monthly "
    "amount for something ('fuel <amount>', 'cigarettes <amount>'), pass "
    "it in budget_lines with the user's own name for it as label: MITA keeps it "
    "exactly as a line of the user's (source set_by_you, category 'my:<label>') "
    "and allocates only the money left to its own lines. If it is the same "
    "spending as one of MITA's own lines (the user's 'Fuel' and MITA's "
    "'transport gas', also shown as Fuel), list that line in replaces: it is not "
    "budgeted twice. Read counts in the preview to see what the line actually "
    "collects. In the pilot ask before setting counts, including for occasions. Leave "
    "replaces out when MITA has no such line, and for an occasion ('Art fair', "
    "'Vacation'), so other evenings out can keep their own budget. If one "
    "amount covers several things, ask whether it is one line. A saved plan's "
    "own lines are kept; to change one, send it again with the new amount; "
    "remove_lines takes lines out (MITA's lines they replaced come back). "
    "'$5 every working day' and '$115 a month' are two different things: for a "
    "price and days send amount_is purchases without an amount (MITA counts "
    "each month's own purchases: 23 in one month, 20 in another), for a monthly "
    "amount send amount, with amount_is monthly_limit when they also gave a "
    "price. Never work the total out yourself, and never choose for them. "
    "Against a saved plan, changes lists the lines whose money differs and "
    "schedule_changes the lines whose dates do, even when no amount changes: "
    "tell the user each summary and give no other reason. In a month without a "
    "plan, carried_over lists the user's own lines continued from an earlier "
    "month, with the same amounts or this month's own purchases: show them as "
    "one short list and ask only its "
    "question. A cost for one month alone gets only_this_month (a purchase on one "
    "date also its day in spending_patterns; without an amount, ask how much). "
    "If bills, "
    "savings and the "
    "user's lines exceed the income, MITA refuses and names each part: ask the "
    "user what to change. It returns fixed obligations, savings, category "
    "allocations (each with its source), unallocated money, a daily average, "
    "assumptions, warnings and data sources. personalization says whether the "
    "plan is preliminary (MITA's default lines as suggestions: line_status "
    "mita_suggested — say so and ask which apply) or personalized (only lines "
    "the user confirmed; not_included lists MITA's lines they never mentioned "
    "with what MITA would suggest — ask, never add them yourself); "
    "described_not_budgeted lists what the user described that still has no "
    "amount: ask each question before they confirm, never leave one out; "
    "variable_income, for income that varies, shows a month at the stated "
    "minimum. Each line carries amount_basis (what its amount rests on; "
    "scaled_to_fit when the money left did not cover every line — MITA's own "
    "shares give way first) and cadence (how its money is usually spent: days "
    "the user named, their own habit in their records, or unknown with a "
    "question — ask it; never assume a day); recorded_average and "
    "regional_comparison are context to show with their source and period. "
    "income_position says where the household's income places it in its "
    "country — a statistical position, provisional or not classified with "
    "reasons, never a judgment of the user; ask for children_under_14 when "
    "it says so. Official figures are national averages with low confidence, "
    "never a city or shop price and never the user's cost; MITA has no "
    "verified local prices (recommendations.verified_local_prices). To change "
    "a line the user sets their own amount (budget_lines) or says how they buy "
    "(spending_patterns: 'I refuel every Saturday', 'groceries four times a "
    "month' — MITA proposes the dates when no day is named), and you show the "
    "new preview; the calendar suggests days only from such answers or the "
    "user's own records. Show the figures to the "
    "user; if "
    "they confirm, call save_monthly_budget with the draft_token. Never present a "
    "preview as saved, never call an amount the user's unless its source is "
    "set_by_you, and never recompute, split or edit the numbers yourself. Needs "
    "income and currency (see get_setup_status); for a first budget, ask about "
    "regular payments such as rent first — without them the preview is a default "
    "draft and says so. " + READ_ONLY_DISCLAIMER
)

EngineLine = Literal[tuple(sorted(ENGINE_BUCKETS))]  # type: ignore[valid-type]
CENT = Decimal("0.01")
ZERO_MONEY = Decimal("0.00")

REPLACES_HELP = (
    "MITA's own lines that are the SAME spending under the user's name ('Petrol' "
    "for 'transport gas'). This removes the duplicate budget line. Check counts "
    "in the preview to see which expenses go here. Never for an occasion or a "
    "purpose that holds only some of that spending ('Art fair', 'Vacation', "
    "'Kids'): "
    + ", ".join(f"'{code}' ({PLAN_LABELS[code]})" for code in sorted(ENGINE_BUCKETS))
    + ". Leave it out when MITA has no line for it (cigarettes, cat food); for a "
    "line the user already has, leaving it out keeps the earlier choice. A line "
    "with exactly the name of one of these is that line. When the user's word "
    "covers several of them ('Food'), or you are not sure, ask."
)


MAX_BUDGET_LINES = 20


class BudgetLineIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: Annotated[
        str,
        Field(
            min_length=1,
            max_length=MAX_LABEL_CHARS + 3,
            description=(
                "The user's own name for the line, as they said it ('Fuel', "
                "'Cigarettes', 'Coffee and walks'), or an existing line's id "
                "('my:Fuel'). The same name, in any letter case, is the same line."
            ),
        ),
    ]
    amount: Optional[
        money_input(
            "The monthly amount the user set for this line, in their MITA "
            "currency, exactly as they said it (at most two decimal places). "
            "Leave it out when they gave a price and days instead (amount_is "
            "purchases), or for a line of the plan whose amount stays."
        )
    ] = None
    amount_is: Annotated[
        Optional[Literal[own_amounts.ANSWERS]],
        Field(
            description=(
                "What the user said the line's amount is. purchases: what they buy "
                "costs, a price and days ('$5 every working day'): MITA counts "
                "every month's own purchases, so the amount differs from month to "
                "month; needs the days and typical_amount in spending_patterns or "
                "saved earlier. monthly_limit: one amount for every month, however "
                "many days it has. Omit it when they said neither: MITA keeps the "
                "amount and says when to ask. Never choose for them."
            )
        ),
    ] = None
    counts: Annotated[
        Optional[List[EngineLine]],
        Field(
            max_length=len(ENGINE_BUCKETS),
            description="Only after confirmation: types of purchases to assign automatically in this month. [] means explicit purchases only. Separate from replaces, which hides a duplicate plan line.",
        ),
    ] = None
    replaces: Annotated[
        Optional[List[EngineLine]],
        Field(max_length=len(ENGINE_BUCKETS), description=REPLACES_HELP),
    ] = None
    only_this_month: Annotated[
        Optional[bool],
        Field(
            description=(
                "true only when the user said this is for this month alone — a "
                "one-time purchase ('money for a colleague on the 28th'), a holiday, "
                "a last instalment they track as a "
                "line: MITA does not continue it next month, and its days "
                "(spending_patterns with days_of_month) are this month's. false: "
                "every month again. Omit it otherwise; never guess it from the "
                "name — ask."
            )
        ),
    ] = None


NO_OBLIGATIONS_WARNING = (
    "No regular payments (rent, utilities, loans, subscriptions) are saved, so this "
    "is a default draft that assumes there are none. Ask the user about them, save "
    "them with add_recurring_expense and preview again before relying on it."
)

SAVE_DESCRIPTION = (
    "Save the monthly budget the user reviewed and confirmed, using the draft_token "
    "from preview_monthly_budget. Saves exactly that previewed plan and nothing "
    "else — including the user's own budget lines, which stay theirs (set_by_you "
    "in the result) — and if the user's income, savings target, obligations or "
    "budget lines changed since the preview, it refuses and you must preview "
    "again. It replaces any existing plan for that month (existing_plan in the "
    "preview says so), keeps savings-goal reservations, and recalculates the "
    "month with the recorded expenses. Only call it after the user said yes to "
    "the shown plan. A plan is preliminary while MITA does not know the user's "
    "regular payments or everyday spending (the preview's "
    "personalization.open_topics): ask those questions first; save such a "
    "plan only when the user chooses to keep it as a first draft — then pass "
    "preliminary_confirmed=true. A topic the user chose to skip needs no "
    "confirmation. " + NO_MONEY_MOVEMENT
)

PRELIMINARY_NOT_CHOSEN = (
    "This plan would be preliminary: MITA does not know the user's {topics} "
    "yet, so parts of it are MITA's assumptions. Ask those questions first "
    "(get_setup_status questions). If the user prefers to keep this plan as "
    "a first draft now, save it with preliminary_confirmed=true; if they "
    "prefer not to answer at all, record that they skipped "
    "(update_financial_profile setup_answers) and preview again. Nothing was "
    "saved."
)
TOPIC_WORDS = {
    "regular_payments": "regular payments (bills, loans, subscriptions)",
    "everyday_spending": "everyday spending",
}


# After a save: the everyday lines with no purchase days, which the calendar
# dates only from the user's words or their own records (owner brief
# 2026-12-09: ask a few short questions, never invent a schedule).
UNDATED_NOTE = (
    "No purchase days are known for: {lines}. Unless the user's own records "
    "show a habit, the calendar suggests no day for them and holds their money "
    "— never present one of them as an amount a day. Ask, in one short message "
    "and only about lines the user has (at most four), how often and on which "
    "days they usually spend on them (get_calendar_month "
    "suggestions.lines[].cadence.question); with the answers, preview again with "
    "spending_patterns and save after a yes — the calendar then suggests what "
    "to spend on which day."
)
MAX_UNDATED_IN_NOTE = 6


def undated_lines(draft: budget_draft.BudgetDraft) -> List[str]:
    """Labels of the saved plan's everyday lines with no purchase days (a
    flexible line), largest first, reserves (medical, flights) left out."""
    amounts = draft.allocation.allocations
    found = [
        line
        for line, kind in draft.line_kinds.items()
        if kind == "flexible"
        and amounts.get(line, ZERO_MONEY) > ZERO_MONEY
        and rhythm_of(line, draft.replaces.get(line, ())) != RESERVE
    ]
    found.sort(key=lambda line: (-amounts.get(line, ZERO_MONEY), line))
    return [category_label(line) for line in found[:MAX_UNDATED_IN_NOTE]]


def variable_income_out(ctx, draft: budget_draft.BudgetDraft):
    """For variable income only: the plan against a month at the stated
    minimum — exact arithmetic on stated figures, no other basis chosen."""
    if ctx.income_regularity != "variable":
        return None
    committed = (
        draft.fixed_total
        + draft.allocation.savings
        + draft.goals
        + draft.user_set_total
    )
    minimum = ctx.minimum_monthly_income
    return VariableIncomeOut(
        planned_on=money(draft.income),
        minimum_monthly_income=optional_money(minimum),
        committed=money(committed),
        shortfall_at_minimum=(
            money(max(ZERO_MONEY, draft.plan_total + draft.goals - minimum))
            if minimum is not None
            else None
        ),
        committed_exceeds_minimum=(
            committed > minimum if minimum is not None else None
        ),
    )


def regional_comparison_out(item) -> RegionalComparisonOut:
    row = item.row
    return RegionalComparisonOut(
        category=item.category_key,
        category_label=row.category_label or "All items",
        display=regional_tools.display(row),
        period=row.period,
        stale=item.stale,
        estimated=bool({"estimated", "provisional"} & set(row.quality_flags or [])),
        geographic_scope="country",
        source=f"{catalog.ATTRIBUTION[row.provider]} ({row.dataset})",
        limitation=item.spec.limitation,
    )


# The order evidence for a line is trusted in, first wins (owner brief
# 2026-11-09). Saved obligations are the user's contracts and are planned as
# they are (fixed_obligations), never compared with statistics.
PRECEDENCE = [
    "obligation",
    "user_amount",
    "planned_pattern",
    "history",
    "verified_local_price",
    "regional_statistics",
    "mita_default",
]
NO_VERIFIED_PRICES = (
    "MITA has no verified shop, fare, fuel or service prices: paid web search is "
    "not approved and no free authorised source exists. Never present a web "
    "result or a guess as MITA's price."
)
RECOMMENDATION_NOTE = (
    "Since 2.11 each of MITA's own lines takes its amount from the first "
    "evidence in this order (amount_basis), fitted to the money left; the "
    "user's own amounts are never changed. Nothing is saved before the user "
    "confirms the preview; to change a line, the user sets their own amount "
    "(budget_lines) or tells MITA how they buy (spending_patterns)."
)
NATIONAL_FIGURES_NOTE = (
    "MITA has no income class for the user: lines with official national "
    "figures (amount_basis regional_statistics) are national averages — over "
    "all households, or for fuel the households that buy it — never the "
    "user's own cost; MITA's other lines take the user's history or stated "
    "purchases where amount_basis says so, else its generic shares, which do "
    "not adjust for the currency or local prices."
)
INCOME_BANDS_NOTE = (
    "MITA's income bands and shares are fixed rules: they do not adjust for "
    "the currency or for prices where the user lives, so MITA's own lines are a "
    "starting point, not an estimate of local costs."
)


def line_recommendation(
    *,
    line: str,
    amount: Decimal,
    source: str,
    replaces,
    references: Optional[regional.SpendingReferences],
    evidence: Optional[personalization.LineEvidence] = None,
    counted: bool = False,
) -> LineRecommendationOut:
    """The evidence the line's amount rests on, by PRECEDENCE (2.11: the one
    the draft applied to a MITA line; for theirs the user's amount, or the
    purchases they had MITA count); the regional reference is shown whatever
    wins."""
    regional_on = references is not None and references.status in (
        regional.STATUS_AVAILABLE,
        regional.STATUS_UNAVAILABLE,
    )
    ref_key, line_reason = regional.line_reference(line, tuple(replaces))
    ref = references.references.get(ref_key) if regional_on and ref_key else None
    low = high = None
    if source == SET_BY_YOU:
        basis, value = "planned_pattern" if counted else "user_amount", amount
    elif evidence is not None and evidence.amount is not None:
        basis, value = evidence.basis, evidence.amount
        if evidence.reference is not None:
            ref = evidence.reference
            ref_key = ref.category
    else:
        basis, value = "mita_default", amount
    if value is not None:
        differs = value.quantize(CENT, ROUND_HALF_UP) != amount
    else:
        differs = not (low <= amount <= high)
    return LineRecommendationOut(
        basis=basis,
        amount=optional_money(value),
        low=optional_money(low),
        high=optional_money(high),
        confirmed_by_user=basis in ("user_amount", "planned_pattern"),
        differs_from_plan=differs,
        regional_reference=(regional_tools.reference_out(ref) if ref else None),
        regional_reason=(line_reason if regional_on and ref_key is None else None),
    )


def recommendation_summary(
    ctx, references: Optional[regional.SpendingReferences]
) -> RecommendationSummaryOut:
    return RecommendationSummaryOut(
        precedence=list(PRECEDENCE),
        country=ctx.country,
        currency=ctx.currency,
        household_size=ctx.household_size,
        regional_status=(
            references.status if references is not None else regional.STATUS_NO_COUNTRY
        ),
        verified_local_prices="none",
        verified_local_prices_note=NO_VERIFIED_PRICES,
        method=(
            reference_engine.METHOD
            + (
                ""
                if ctx.household_size is not None
                else " The user's household size is not known: figures are for one adult."
            )
        ),
        note=RECOMMENDATION_NOTE,
    )


def _month_name(label: str) -> str:
    return date(int(label[:4]), int(label[5:]), 1).strftime("%B")


def schedule_change_out(
    change: budget_draft.ScheduleChange, draft: budget_draft.BudgetDraft, currency: str
) -> ScheduleChangeOut:
    """One line's schedule, before and after, with the sentence for the user.
    Says what the two plans hold and nothing about why (owner brief
    2026-12-22, §2: a bill was blamed for a change of a fuel line)."""
    names = {item.line: item.name for item in draft.obligations}
    name = names.get(change.line) or category_label(change.line)
    same = change.amount_before == change.amount_after
    bill = change.changed == (budget_draft.CHANGED_BILL_DATES,)

    def part(found: budget_draft.SchedulePart) -> ScheduleOut:
        kind = "bill" if found.kind == "obligation" else found.kind
        return ScheduleOut(
            spending_type=kind,  # type: ignore[arg-type]
            how=("due on its dates" if bill else found.how or "purchases on set dates"),
            dates=list(found.dates),
        )

    before, after = part(change.before), part(change.after)
    money_words = (
        f"stays {say_money(change.amount_after, currency)}"
        if same
        else f"changes from {say_money(change.amount_before, currency)} to "
        f"{say_money(change.amount_after, currency)}"
    )
    if bill:
        summary = (
            f"{name}: this month's amount {money_words}; it is due on "
            f"{say_days(after.dates)}, not {say_days(before.dates)} as in the "
            "saved plan."
        )
    else:
        summary = (
            f"{name}: the monthly amount {money_words}; "
            + ("only its schedule" if same else "its schedule")
            + f" changes, from {_schedule_words(before)} to {_schedule_words(after)}."
        )
    return ScheduleChangeOut(
        category=change.line,
        category_label=name,
        changed=list(change.changed),  # type: ignore[arg-type]
        amount=money(change.amount_after),
        amount_unchanged=same,
        before=before,
        after=after,
        summary=summary,
    )


MAX_DATES_IN_WORDS = 8


def _schedule_words(part: ScheduleOut) -> str:
    """ "every Saturday: Dec 5, Dec 12 and Dec 19"; a long run of dates
    ("every day") is its own description."""
    if not part.dates or len(part.dates) > MAX_DATES_IN_WORDS:
        return part.how
    return f"{part.how}: {say_days(part.dates)}"


def past_dates_words(line: AllocationOut, past, *, new_plan: bool) -> str:
    """The question about a schedule's dates before today, asked once before
    the save. A date is never a purchase: nothing says one was made."""
    one = len(past) == 1
    begins = "this plan would begin" if new_plan else "its schedule would begin"
    dates = (
        ("a planned date" if one else "planned dates")
        if line.purchase_dates_stated
        else ("a date MITA proposed" if one else "dates MITA proposed")
    )
    return (
        f"{line.category_label}: {len(past)} of its {len(line.purchases)} "
        f"purchase dates this month ({say_days(list(past))}) "
        f"{'is' if one else 'are'} before today, when {begins}: {dates}, not "
        f"{'a purchase' if one else 'purchases'}. Ask once before saving: "
        + (
            "was that purchase made (record it)"
            if one
            else "were those purchases made (record them)"
        )
        + ", or are all of them still ahead (agree the days ahead and preview "
        "again with them as the user's days)? MITA never moves "
        f"{'its' if one else 'their'} money onto the dates ahead by itself."
    )


def carried_over_out(
    draft: budget_draft.BudgetDraft, currency: str
) -> Optional[CarriedOverOut]:
    """What a month without a plan continues from an earlier one, and the one
    question about what is unclear (owner brief 2026-12-22, §3B)."""
    found = draft.carried_over
    if found is None:
        return None
    label = f"{found.year:04d}-{found.month:02d}"
    name = _month_name(label)
    last = date(
        found.year, found.month, calendar.monthrange(found.year, found.month)[1]
    )
    part = [x for x in found.unclear if x.why == budget_draft.WHY_PART_MONTH]
    dated = [x for x in found.unclear if x.why == budget_draft.WHY_DATED]
    either = [x.line for x in found.unclear if x.why == budget_draft.WHY_NOT_SAID]

    def named(lines) -> str:
        return ", ".join(
            f"{category_label(x.line)} {say_money(x.amount, currency)}" for x in lines
        )

    questions = []
    if part and found.began is not None:
        questions.append(
            f"{name}'s plan began on {say_day(found.began)}, so MITA does not know "
            f"what these amounts were for: {named(part)}. Ask once, in one "
            "message: is each a limit for a whole month, an amount a week, only "
            f"for {say_day(found.began)}–{say_day(last)}, or one-time?"
        )
    if dated:
        questions.append(
            f"{named(dated)}: dated in {name} by its day of the month. Ask once: "
            f"every month on that day, or only in {name}?"
        )
    which = own_amounts.question(
        [(line, draft.own_amounts[line]) for line in either],
        draft.year,
        draft.month,
        currency,
    )
    if which is not None:
        questions.append(which)
    return CarriedOverOut(
        from_month=label,
        plan_began=found.began,
        lines=[
            CarriedLineOut(
                category=x.line,
                category_label=category_label(x.line),
                amount=money(x.amount),
                amount_before=optional_money(x.before),
                how=describe(draft.patterns.get(x.line)),
                reading=x.reading,  # type: ignore[arg-type]
            )
            for x in found.lines
        ],
        left_out=[
            LeftOutLineOut(
                category=line, category_label=category_label(line), amount=money(amount)
            )
            for line, amount in found.left_out
        ],
        question=" ".join(questions) or None,
    )


def carried_over_words(found: CarriedOverOut, currency: str) -> str:
    def named(lines) -> str:
        return ", ".join(
            f"{x.category_label} {say_money(Decimal(x.amount), currency)}"
            for x in lines
        )

    text = []
    if found.lines:
        again = [x for x in found.lines if x.amount_before not in (None, x.amount)]
        same = [x for x in found.lines if x not in again]
        parts = []
        if same:
            parts.append(f"with the same amounts: {named(same)}")
        if again:
            parts.append(
                "with what this month's own purchases cost: "
                + ", ".join(
                    f"{named([x])} (it was "
                    f"{say_money(Decimal(x.amount_before), currency)})"
                    for x in again
                )
            )
        text.append(
            f"The user's own budget lines from {found.from_month} continue in this "
            f"month {'; '.join(parts)}. Show them as one short list."
        )
    if found.left_out:
        text.append(
            f"For {_month_name(found.from_month)} only, so not continued: "
            f"{named(found.left_out)}."
        )
    if found.question:
        text.append(found.question)
        text.append(
            "Change what they correct with budget_lines, take out what is over "
            "with remove_lines; MITA changes no amount by itself."
        )
    return " ".join(text)


def described_out(item: described.DescribedLine, currency: str) -> DescribedLineOut:
    return DescribedLineOut(
        category=item.line,
        category_label=category_label(item.line),
        pattern=describe(item.pattern),
        purchases=item.purchases,
        typical_amount=optional_money(item.pattern.typical_amount),
        proposed_amount=optional_money(item.proposed_amount),
        reason=item.reason,  # type: ignore[arg-type]
        question=item.question(currency),
    )


def preview_out(
    ctx,
    draft: budget_draft.BudgetDraft,
    token: str,
    expires: int,
    regional_ctx: Optional[regional.RegionalContext] = None,
    references: Optional[regional.SpendingReferences] = None,
    averages: bool = False,
) -> BudgetPreviewOut:
    """``averages``: a flexible line's per_day only when the user asked for
    an average (owner brief 2026-12-20, §1: never a budget divided by days by
    default — $200 of fuel is not $6.45 a day)."""
    alloc = draft.allocation
    month_label = f"{draft.year:04d}-{draft.month:02d}"
    is_current = (draft.year, draft.month) == (ctx.today.year, ctx.today.month)
    position = draft.evidence.position if draft.evidence is not None else None
    statistics_lines = sorted(
        line
        for line, item in (draft.evidence.lines if draft.evidence else {}).items()
        if item.basis == personalization.BASIS_STATISTICS
        and line in alloc.discretionary
    )
    assumptions = [
        (
            budget_draft.region_note(ctx.region)
            if not statistics_lines
            else (
                f"MITA has no allocation rules file of its own for {ctx.region}: "
                "official statistics set the lines they cover "
                "(amount_basis regional_statistics); "
                + personalization_tools.OTHER_LINES
                + "."
            )
        ),
        "Each of MITA's own lines takes its amount from the strongest evidence "
        "(amount_basis): purchases the user described with their usual amount, "
        "then the user's own history, then official figures for their income "
        "fifth, then MITA's generic share. A starting plan, not an assessment "
        "of the user.",
    ]
    if draft.evidence_first:
        assumptions = [
            "Keep the user's amounts. For other lines use their stated purchases, "
            "then their recorded history, then relevant official spending figures. "
            "Ask about missing amounts one at a time. Never use a share of income."
        ]
    if position is not None:
        assumptions.append(
            personalization_tools.position_words(
                position, statistics_lines, evidence_first=draft.evidence_first
            )
        )
    provisional_years = sorted(
        {
            (item.reference.survey_year, draft.year)
            for line, item in (draft.evidence.lines if draft.evidence else {}).items()
            if line in statistics_lines
            and item.reference is not None
            and us_spending.FLAG_PROVISIONAL in (item.reference.quality_flags or ())
        }
    )
    for survey, year in provisional_years:
        # the data vintage wherever a provisional figure sets a line
        # (owner brief 2026-12-20, §4)
        assumptions.append(
            us_spending.PROVISIONAL_NOTE.format(survey=survey, year=year)
        )
    if (
        not draft.evidence_first
        and (position is None or position.tier is None)
        and not statistics_lines
    ):
        assumptions.append(INCOME_BANDS_NOTE)
    elif not draft.evidence_first and (position is None or position.tier is None):
        assumptions.append(NATIONAL_FIGURES_NOTE)
    assumptions += [
        "Each saved bill is planned in full on its due date. A line the user "
        "said they buy on known days is split over those real dates; every other "
        "line is a flexible monthly budget with no purchase dates — MITA may "
        "propose periods for it (what is left until a date), never an amount a "
        "day; an average a day only when the user asks for one.",
    ]
    if alloc.manual:
        assumptions.append(
            "The user's own budget lines are kept exactly and MITA never moves "
            "money into or out of them; MITA allocates only the money left after "
            "bills, savings and those lines, and lowers its own lines (never the "
            "user's) when that money is not enough."
        )
    if draft.obligations:
        assumptions.append("Repeating obligations count in full for the month.")
    elif draft.payments_state == "none":
        assumptions.append("The user said they have no regular payments.")
    if draft.personalization == "personalized":
        assumptions.append(
            "Personalized: MITA budgets only the lines the user confirmed (their "
            "own lines and the spending they described). Lines they never "
            "mentioned are in not_included, not budgeted; their money stays "
            "outside the plan."
        )
    else:
        open_parts = [
            f"{name} ({state.replace('_', ' ')})"
            for name, state in (
                ("regular payments", draft.payments_state),
                ("everyday spending", draft.spending_state),
            )
            if state not in ("answered", "none", "described")
        ]
        assumptions.append(
            "Preliminary: not confirmed yet — "
            + "; ".join(open_parts)
            + ". Lines marked mita_suggested are estimates, not the "
            "user's choices; ask which apply."
        )
    if ctx.income_regularity == "variable":
        assumptions.append(
            "The user said their income varies: the plan uses the monthly net "
            f"income they stated ({money(draft.income)}); variable_income shows "
            "what a month at their minimum would mean."
        )
    classified = position is not None and position.quintile is not None
    if classified or statistics_lines:
        # The official figures are per adult equivalent × the household's
        # scale whether or not there is a class (independent review
        # 2026-12-02, F1: without a class the preview never asked).
        if classified:
            size, children = position.household_size, position.children_under_14
            scale, basis = position.scale, position.scale_basis
        else:
            size, children = ctx.household_size, ctx.children_under_14
            scale, basis, _ = position_engine.household(size, children)
        assumptions.append(
            (
                "Household size not stated: one adult assumed. Ask how many "
                "people the budget covers."
                if basis == position_engine.SCALE_SIZE_UNKNOWN
                else f"Household: {size} {'person' if size == 1 else 'people'}"
                + (f", {children} under 14" if children else "")
            )
            + f" = {personalization_tools.adult_equivalents_words(scale)} "
            + (
                "(modified OECD scale): the income class and the official "
                "figures use it."
                if classified
                else "(modified OECD scale): the official figures use it."
            )
            + (
                " Ask how many are children under 14: MITA counted everyone "
                "else as aged 14 or over."
                if basis == position_engine.SCALE_AGES_ASSUMED
                else ""
            )
            + (
                " The stated monthly net income is taken as the whole "
                "household's: if anyone else in it earns, ask for the combined "
                "figure — without it the class reads too low."
                if classified and (size or 1) > 1
                else ""
            )
        )
    elif ctx.household_size is not None and not draft.evidence_first:
        assumptions.append(
            f"Household size ({ctx.household_size}) is recorded; without official "
            "income figures for the country MITA's own shares do not change with it."
        )
    if alloc.unallocated > 0:
        assumptions.append(
            f"{money(alloc.unallocated)} is unallocated income outside the calendar. "
            "It does not establish a cash balance or spending limit."
        )
    warnings: List[str] = []
    if (
        not draft.obligations
        and not draft.starts_later
        and draft.payments_state != "none"
    ):
        warnings.append(NO_OBLIGATIONS_WARNING)
    if draft.starts_later:
        # MB-1: a payment counts from its first due date, so a bill saved
        # after its day this month starts next month — said, never hidden.
        assumptions.append(
            f"Saved regular payments first due after {month_label} are not in it: "
            + ", ".join(
                f"{name} (first due {first.isoformat()})"
                for name, first in draft.starts_later[:10]
            )
            + (
                f" and {len(draft.starts_later) - 10} more"
                if len(draft.starts_later) > 10
                else ""
            )
            + "."
        )
    if draft.existing_plan:
        warnings.append(
            f"A plan for {month_label} is already saved; saving this one replaces it"
            + (", including days already past." if is_current else ".")
        )
    history = draft.history
    # The user's own recorded spending per line, by the ledger's rule
    # (``expense_lines``: fuel recorded as ``gas`` on the Fuel line — MITA's
    # or the user's own line replacing it): a fact to compare.
    lines_rule = line_map(set(alloc.allocations), draft.replaces, draft.counts)
    recorded: dict = {}
    for code, average in history.category_averages.items():
        key = lines_rule.line_of(code)
        recorded[key] = recorded.get(key, Decimal("0.00")) + average
    spendable = draft.plan_total - alloc.savings
    if not draft.evidence_first:
        spendable += alloc.unallocated
    if (
        history.average_monthly_spending is not None
        and history.average_monthly_spending > spendable
    ):
        warnings.append(
            f"In the last {history.months_used} complete month(s) MITA recorded an "
            f"average of {money(history.average_monthly_spending)} a month in expenses, "
            f"more than the {money(spendable)} this plan leaves for spending."
        )
    for line, average in sorted(recorded.items()):
        planned = alloc.allocations.get(line)
        if planned is not None and average > planned:
            warnings.append(
                f"{category_label(line)}: recorded average {money(average)} a "
                f"month vs {money(planned)} planned."
            )
    unfunded = sorted(
        code
        for code, asked in alloc.requested.items()
        if asked > 0 and code not in alloc.discretionary
    )
    if unfunded:
        warnings.append(
            "The money left after bills, savings and the user's own lines "
            "covered only MITA's lines with stronger evidence; these got nothing: "
            + ", ".join(category_label(code) for code in unfunded)
            + " (unfunded_lines). Ask the user what matters to them."
        )
    assumptions.extend(draft.assumed)
    not_budgeted = [described_out(item, ctx.currency) for item in draft.described]
    warnings.extend(item.question for item in not_budgeted)
    if draft.evidence_first and not alloc.allocations and not not_budgeted:
        warnings.append(
            "Nothing is budgeted yet. Ask for one monthly cost before saving."
        )
    if draft.as_payments:
        assumptions.append(described.say_payments(draft.as_payments))
    if not setup_queries.savings_set(ctx):
        warnings.append("No monthly savings target is set, so nothing is set aside.")
    schedule_changes = [
        schedule_change_out(change, draft, ctx.currency)
        for change in draft.schedule_changes
    ]
    warnings.extend(change.summary for change in schedule_changes)
    carried_over = carried_over_out(draft, ctx.currency)
    if carried_over is not None:
        warnings.append(carried_over_words(carried_over, ctx.currency))
    warnings.extend(draft.notes)

    income_source = (
        "stated by the user" if ctx.income_confirmed else "entered in the MITA app"
    )
    sources = [
        DataSourceOut(input="monthly_net_income", source=income_source),
        DataSourceOut(
            input="monthly_savings_target",
            source=(
                "stated by the user" if setup_queries.savings_set(ctx) else "not set"
            ),
        ),
        DataSourceOut(
            input="fixed_obligations",
            source=(
                f"{len(draft.obligations)} recurring or scheduled expense(s) the user "
                "saved in MITA"
                if draft.obligations
                else "none saved"
            ),
        ),
        DataSourceOut(
            input="category_allocations",
            source=(
                "the user's own budget lines, and MITA budget engine "
                "(deterministic rules) for the rest"
                if alloc.manual
                else "MITA budget engine (deterministic rules)"
            ),
        ),
        DataSourceOut(
            input="history",
            source=(
                f"{history.months_used} complete month(s) of recorded expenses: a "
                "MITA line's amount when the habit repeats (at least two purchase "
                "days in each of at least two fully recorded months), and warnings"
                if history.months_used
                else "no complete month of recorded expenses yet"
            ),
        ),
    ]

    def by_size(item):
        return (-item[1], item[0])

    entries = draft.calendar_entries()
    comparisons = (
        regional.inflation_by_category(regional_ctx)
        if regional_ctx is not None and regional_ctx.status == regional.STATUS_AVAILABLE
        else {}
    )

    line_evidence = draft.evidence.lines if draft.evidence is not None else {}

    def allocation(key: str, amount, source: str, replaces) -> AllocationOut:
        kind = draft.line_kinds.get(key, "flexible")
        pattern = draft.patterns.get(key)
        planned = kind == "planned"
        # planned purchases with no date this month (every two weeks from a
        # date after it): the money has no date, the pattern is still the
        # user's — said as theirs, never as "flexible"
        undated = not planned and pattern is not None and pattern.kind == "planned"
        confirmed = source == SET_BY_YOU or (
            pattern is not None and pattern.kind != "not_applicable"
        )
        per_day = (
            (amount / draft.days_in_month).quantize(CENT, ROUND_HALF_UP)
            if not planned and averages
            else None
        )
        own = draft.own_amounts.get(key)
        cost = own.purchases if own is not None else None
        evidence = line_evidence.get(key)
        return AllocationOut(
            category=key,
            category_label=category_label(key),
            amount=money(amount),
            amount_is=(
                own.meaning
                if own is not None
                else (
                    IS_PURCHASES
                    if evidence is not None
                    and evidence.basis == personalization.BASIS_PATTERN
                    else None
                )
            ),
            source=source,
            replaces=list(replaces),
            counts=list(lines_rule.counted_here.get(key, ())),
            spending_type="planned" if planned else "flexible",
            pattern=(
                describe_once(
                    pattern,
                    [
                        day
                        for (day, line), value in sorted(entries.items())
                        if line == key and value
                    ],
                )
                if key in draft.once
                else describe(pattern if planned or undated else None)
            ),
            only_this_month=key in draft.once,
            pattern_source=(
                "user_confirmed"
                if pattern is not None and pattern.kind != "not_applicable"
                else "mita_default"
            ),
            purchases=[
                PlannedPurchaseOut(
                    date=day,
                    amount=money(value),
                    proposed=not dates_are_stated(pattern),
                )
                for (day, line), value in sorted(entries.items())
                if line == key and planned
            ],
            purchase_dates_stated=(dates_are_stated(pattern) if planned else None),
            per_day=optional_money(per_day),
            per_day_rounded=(
                str(per_day.quantize(Decimal("1"), ROUND_HALF_UP))
                if per_day is not None
                else None
            ),
            typical_amount=optional_money(
                pattern.typical_amount if pattern is not None else None
            ),
            line_status="user_confirmed" if confirmed else "mita_suggested",
            recorded_average=(
                optional_money(recorded.get(key)) if history.months_used else None
            ),
            regional_comparison=(
                regional_comparison_out(comparisons[category])
                if (category := regional.comparison_category(key, tuple(replaces)))
                in comparisons
                else None
            ),
            recommendation=line_recommendation(
                line=key,
                amount=amount,
                source=source,
                replaces=replaces,
                references=references,
                evidence=evidence,
                counted=cost is not None,
            ),
            amount_basis=personalization_tools.amount_basis_out(
                line=key,
                amount=amount,
                user_set=source == SET_BY_YOU,
                counted=cost,
                evidence=evidence,
                position=position,
                requested=alloc.requested.get(key),
            ),
            cadence=personalization_tools.cadence_out(
                line=key,
                replaces=replaces,
                pattern=pattern,
                purchase_days=[
                    day for (day, line) in sorted(entries) if line == key and planned
                ],
                history=(
                    draft.evidence.history.cadence(key)
                    if draft.evidence is not None
                    else None
                ),
            ),
        )

    categories = [
        allocation(key, amount, SET_BY_YOU, draft.replaces.get(key, ()))
        for key, amount in sorted(alloc.manual.items(), key=by_size)
    ] + [
        allocation(category, amount, CALCULATED_BY_MITA, ())
        for category, amount in sorted(alloc.discretionary.items(), key=by_size)
    ]
    changes = [
        PlanChangeOut(
            category=change.category,
            category_label=category_label(change.category),
            before=optional_money(change.before),
            after=optional_money(change.after),
            source=source_of(change.category),
        )
        for change in draft.changes
    ]
    # A schedule that begins today, part-way through the month — with the
    # plan (owner brief 2026-12-20, §3) or in a month that already has one
    # (2026-12-22, §2): "four times a month" could mean the whole month or
    # four more, and MITA's own dates before today are proposals, never
    # purchases. Asked once, before the save; the calendar holds those dates'
    # money until then.
    for line in categories:
        past = draft.past_dates.get(line.category)
        if past:
            warnings.append(
                past_dates_words(line, past, new_plan=not draft.existing_plan)
            )
    # Planned purchases with no date this month: the next one the user gave
    # is after it (independent review 2026-12-21 — never a date before it).
    # The money is kept with no date; whether the month needs it is theirs.
    month_name = date(draft.year, draft.month, 1).strftime("%B")
    for line in categories:
        pattern = draft.patterns.get(line.category)
        if (
            pattern is None
            or pattern.kind != "planned"
            or line.spending_type == "planned"
        ):
            continue
        after = pattern.anchor_date
        warnings.append(
            f"{line.category_label}: the next purchase the user gave is "
            + (f"{say_day(after)}, so " if after is not None else "after it, so ")
            + f"{month_name} has no purchase date for it: its "
            f"{say_money(Decimal(line.amount), ctx.currency)} is kept with no date "
            f"this month. Ask whether {month_name} still needs it."
        )
    return BudgetPreviewOut(
        status="preview",
        month=month_label,
        currency=ctx.currency,
        existing_plan=draft.existing_plan,
        stated_monthly_income=money(draft.income),
        fixed_obligations=[
            ObligationOut(
                name=o.name,
                line=o.line,
                category=o.category,
                category_label=category_label(o.category),
                amount=money(o.amount),
                basis=o.basis,
                due_dates=list(o.due_dates),
            )
            for o in draft.obligations
        ],
        fixed_obligations_total=money(draft.fixed_total),
        savings_allocation=money(alloc.savings),
        goal_reservations=money(draft.goals) if draft.goals > ZERO_MONEY else None,
        category_allocations=categories,
        not_applicable_lines=[
            ExcludedLineOut(
                category=code,
                category_label=category_label(code),
                amount_freed=optional_money(
                    draft.freed.excluded.get(code) if draft.freed else None
                ),
            )
            for code in draft.not_applicable
        ],
        freed_money=(
            FreedMoneyOut(
                total=money(draft.freed.total),
                to_other_lines=[
                    FreedLineOut(
                        category=code,
                        category_label=category_label(code),
                        amount=money(amount),
                    )
                    for code, amount in sorted(
                        draft.freed.added.items(), key=lambda kv: (-kv[1], kv[0])
                    )
                    if amount > 0
                ],
                unallocated=money(draft.freed.unallocated),
            )
            if draft.freed is not None
            else None
        ),
        unfunded_lines=[
            UnfundedLineOut(
                category=code,
                category_label=category_label(code),
                requested=money(asked),
                basis=(
                    line_evidence[code].basis
                    if code in line_evidence and line_evidence[code].amount is not None
                    else "mita_default"
                ),
            )
            for code, asked in sorted(
                alloc.requested.items(), key=lambda kv: (-kv[1], kv[0])
            )
            if asked > 0 and code not in alloc.discretionary
        ],
        described_not_budgeted=not_budgeted,
        not_included=[
            NotIncludedLineOut(
                category=code,
                category_label=category_label(code),
                would_suggest=money(amount),
            )
            for code, amount in sorted(
                (draft.unconfirmed.excluded if draft.unconfirmed else {}).items(),
                key=lambda kv: (-kv[1], kv[0]),
            )
        ],
        not_included_money=(
            UnconfirmedMoneyOut(
                total=money(draft.unconfirmed.total),
                to_other_lines=[
                    FreedLineOut(
                        category=code,
                        category_label=category_label(code),
                        amount=money(amount),
                    )
                    for code, amount in sorted(
                        draft.unconfirmed.added.items(),
                        key=lambda kv: (-kv[1], kv[0]),
                    )
                    if amount > 0
                ],
                unallocated=money(draft.unconfirmed.unallocated),
            )
            if draft.unconfirmed is not None
            else None
        ),
        personalization=PersonalizationOut(
            level=draft.personalization,
            regular_payments=draft.payments_state,
            everyday_spending=draft.spending_state,
            open_topics=list(draft.open_topics),
            save_needs_choice=draft.needs_choice,
        ),
        variable_income=variable_income_out(ctx, draft),
        regional=(
            RegionalSummaryOut(
                country=regional_ctx.country,
                country_name=country_name(regional_ctx.country),
                statistics_shown=sum(
                    1 for c in categories if c.regional_comparison is not None
                ),
                note=(
                    "Official national price changes next to lines, for comparison "
                    "only: an inflation figure sets no amount (the amounts' own "
                    "evidence is in each line's amount_basis)."
                ),
            )
            if comparisons
            else None
        ),
        recommendations=recommendation_summary(ctx, references),
        income_position=(
            personalization_tools.income_position_out(position)
            if position is not None
            else None
        ),
        user_set_total=money(draft.user_set_total),
        unallocated=money(alloc.unallocated),
        flexible_total=money(draft.flexible_total),
        plan_total=money(draft.plan_total),
        daily_flexible_average=money(draft.daily_flexible_average),
        days_in_month=draft.days_in_month,
        days_remaining=(
            (draft.days_in_month - ctx.today.day + 1) if is_current else None
        ),
        recurring_included=bool(draft.obligations),
        history=HistoryUsedOut(
            months_used=history.months_used,
            period_start=history.period_start,
            period_end=history.period_end,
            average_monthly_spending=optional_money(history.average_monthly_spending),
        ),
        assumptions=assumptions,
        warnings=warnings,
        data_sources=sources,
        changes=changes,
        schedule_changes=schedule_changes,
        carried_over=carried_over,
        draft_token=token,
        expires_at=datetime.fromtimestamp(expires, tz=timezone.utc),
    )


def register(server: MCPServer, runtime: McpRuntime) -> None:
    @server.tool(
        name="get_financial_summary",
        title="Get monthly financial summary",
        description=SUMMARY_DESCRIPTION,
        annotations=read_only_annotations("Get monthly financial summary"),
        meta=tool_meta(
            FINANCE_READ, "Summarizing your month…", "Summarized your month"
        ),
    )
    async def get_financial_summary(
        ctx: Context, year: Year = None, month: Month = None
    ) -> Annotated[CallToolResult, FinancialSummaryOut]:
        def body(session, user_ctx):
            y, m = resolve_month(user_ctx, year, month)
            # Totals only: the redistribution note belongs to get_budget_status.
            status = plan.budget_status(
                session, user_ctx, y, m, with_redistribution=False
            )
            first, last = month_days(y, m)
            totals = ledger.on_one_line(
                session,
                user_ctx,
                ledger.totals_by_category(session, user_ctx, first, last),
            )
            return financial_summary_out(user_ctx, status, totals)

        return await runtime.execute(
            "get_financial_summary",
            FINANCE_READ,
            body,
            ctx=ctx,
            intent="monthly_summary",
        )

    @server.tool(
        name="get_budget_status",
        title="Get budget status",
        description=STATUS_DESCRIPTION,
        annotations=read_only_annotations("Get budget status"),
        meta=tool_meta(FINANCE_READ, "Checking your budget…", "Checked your budget"),
    )
    async def get_budget_status(
        ctx: Context, year: Year = None, month: Month = None
    ) -> Annotated[CallToolResult, BudgetStatusOut]:
        def body(session, user_ctx):
            y, m = resolve_month(user_ctx, year, month)
            return budget_status_out(
                user_ctx, plan.budget_status(session, user_ctx, y, m)
            )

        return await runtime.execute(
            "get_budget_status", FINANCE_READ, body, ctx=ctx, intent="budget_status"
        )

    @server.tool(
        name="get_budget_forecast",
        title="Get month-end budget forecast",
        description=FORECAST_DESCRIPTION,
        annotations=read_only_annotations("Get month-end budget forecast"),
        meta=tool_meta(FINANCE_READ, "Projecting your month…", "Projected your month"),
    )
    async def get_budget_forecast(
        ctx: Context, year: Year = None, month: Month = None
    ) -> Annotated[CallToolResult, ForecastOut]:
        def body(session, user_ctx):
            y, m = resolve_month(user_ctx, year, month)
            forecast = plan.month_forecast(session, user_ctx, y, m)
            first, last = month_days(y, m)
            others = ledger.other_currencies_in_range(session, user_ctx, first, last)
            return forecast_out(user_ctx, forecast, others)

        return await runtime.execute(
            "get_budget_forecast", FINANCE_READ, body, ctx=ctx, intent="forecast"
        )

    @server.tool(
        name="preview_monthly_budget",
        title="Preview a monthly budget",
        description=PREVIEW_DESCRIPTION,
        annotations=read_only_annotations("Preview a monthly budget"),
        meta=tool_meta(
            FINANCE_READ, "Building a budget preview…", "Built a budget preview"
        ),
    )
    async def preview_monthly_budget(
        ctx: Context,
        month: Annotated[
            Optional[str],
            Field(
                pattern=r"^\d{4}-\d{2}$",
                description="YYYY-MM: the current month (default) or the next one.",
            ),
        ] = None,
        apply_existing: Annotated[
            bool,
            Field(
                description="Only true after the user confirms the previewed reassignment of existing purchases."
            ),
        ] = False,
        budget_lines: Annotated[
            Optional[List[BudgetLineIn]],
            Field(
                max_length=MAX_BUDGET_LINES,
                description=(
                    "Budget lines the user named and set, each with its monthly "
                    "amount exactly as they said it, or amount_is purchases. MITA "
                    "keeps them and allocates only what is left."
                ),
            ),
        ] = None,
        remove_lines: Annotated[
            Optional[
                List[
                    Annotated[str, Field(min_length=1, max_length=MAX_LABEL_CHARS + 3)]
                ]
            ],
            Field(
                max_length=MAX_BUDGET_LINES,
                description=(
                    "The user's own lines (name or 'my:' id) to take out of the "
                    "month's plan."
                ),
            ),
        ] = None,
        spending_patterns: Annotated[
            Optional[List[SpendingPatternIn]],
            Field(
                max_length=MAX_BUDGET_LINES + len(ENGINE_BUCKETS),
                description=(
                    "How the user buys for a line, when it differs from what MITA "
                    "has saved (get_setup_status spending): shown in this preview "
                    "and saved only with save_monthly_budget. Use it to show a "
                    "change before the user confirms it (groceries from weekly to "
                    "twice a month)."
                ),
            ),
        ] = None,
        include_averages: Annotated[
            bool,
            Field(
                description=(
                    "Only when the user explicitly asks for an average a day: "
                    "adds each flexible line's per_day (an average, never what "
                    "to spend on a day). Leave false otherwise."
                )
            ),
        ] = False,
    ) -> Annotated[CallToolResult, BudgetPreviewOut]:
        def body(session, user_ctx):
            y, m = budget_draft.target_month(user_ctx, month)
            request = budget_draft.DraftRequest(
                tuple(
                    (
                        line.label,
                        line.amount,
                        tuple(line.replaces) if line.replaces is not None else None,
                    )
                    for line in budget_lines or []
                ),
                tuple(remove_lines or []),
                tuple((p.line, p.pattern()) for p in spending_patterns or []),
                tuple(
                    (line.label, line.only_this_month)
                    for line in budget_lines or []
                    if line.only_this_month is not None
                ),
                tuple(
                    (line.label, line.amount_is)
                    for line in budget_lines or []
                    if line.amount_is is not None
                ),
                tuple(
                    (line.label, tuple(line.counts))
                    for line in budget_lines or []
                    if line.counts is not None
                ),
                apply_existing,
            )
            draft = budget_draft.build_draft(session, user_ctx, y, m, request)
            # Comparison only, from MITA's own table; read after the draft, so
            # it can never be an input of it (the digest is computed above).
            regional_ctx = regional.regional_context(
                session, user_ctx, topic="inflation"
            )
            references = regional.spending_references(session, user_ctx)
            now = runtime.clock()
            expires = int((now + budget_draft.DRAFT_TTL).timestamp())
            token = runtime.data_keys.budget_draft(
                user_ctx.user_id, draft.request.claims(y, m, expires, draft.digest)
            )
            analytics.emit(
                "budget_previewed",
                month_offset=(y * 12 + m)
                - (user_ctx.today.year * 12 + user_ctx.today.month),
                existing_plan=draft.existing_plan,
            )
            return preview_out(
                user_ctx,
                draft,
                token,
                expires,
                regional_ctx,
                references,
                averages=include_averages,
            )

        return await runtime.execute(
            "preview_monthly_budget",
            FINANCE_READ,
            body,
            ctx=ctx,
            intent="create_budget",
        )

    @server.tool(
        name="save_monthly_budget",
        title="Save the reviewed monthly budget",
        description=SAVE_DESCRIPTION,
        annotations=write_annotations(
            "Save the reviewed monthly budget", destructive=True, idempotent=True
        ),
        meta=tool_meta(FINANCE_WRITE, "Saving your budget…", "Saved your budget"),
    )
    async def save_monthly_budget(
        ctx: Context,
        draft_token: Annotated[
            str,
            Field(
                min_length=10,
                max_length=MAX_DRAFT_TOKEN_CHARS,
                description="The draft_token from preview_monthly_budget, unchanged.",
            ),
        ],
        preliminary_confirmed: Annotated[
            bool,
            Field(
                description=(
                    "true only when the user chose to save a preliminary plan "
                    "(personalization.save_needs_choice in the preview) as a "
                    "first draft instead of answering the open questions. "
                    "Leave false otherwise."
                )
            ),
        ] = False,
    ) -> Annotated[CallToolResult, BudgetSavedOut]:
        async def body(session, user_ctx, call):
            def write(s) -> BudgetSavedOut:
                before = setup_queries.setup_state(s, user_ctx)
                draft = budget_writes.verified_draft(
                    s, user_ctx, runtime.data_keys, draft_token, call.now
                )
                if draft.needs_choice and not preliminary_confirmed:
                    # a preliminary plan is the user's conscious choice,
                    # never a silent save (owner brief 2026-12-20, §2)
                    raise ValidationError(
                        PRELIMINARY_NOT_CHOSEN.format(
                            topics=" and ".join(
                                TOPIC_WORDS.get(t, t) for t in draft.open_topics
                            )
                        ),
                        details={
                            "reason": "preliminary_not_chosen",
                            "open_topics": list(draft.open_topics),
                        },
                    )
                outcome = budget_writes.save(s, user_ctx, draft, call.now)
                s.commit()
                offset = (draft.year * 12 + draft.month) - (
                    user_ctx.today.year * 12 + user_ctx.today.month
                )
                notes: List[str] = []
                if outcome.status == "replaced":
                    analytics.emit("budget_replaced", month_offset=offset)
                    if offset == 0:
                        notes.append(
                            "The new plan replaces the old one for the whole month, "
                            "including days already past."
                        )
                elif outcome.status == "saved":
                    analytics.emit("budget_saved", month_offset=offset)
                if outcome.redistributed:
                    notes.append(
                        "Expenses already recorded this month were applied to the "
                        "new plan; where a day was already over plan, MITA moved "
                        "money between its own categories (its automatic "
                        "redistribution, as in the app; never into or out of the "
                        "user's own lines). The saved base plan is the one reviewed."
                    )
                # what the user described and the saved plan has no money for
                # is said once more: never lost without a word (2.13.2)
                notes.extend(
                    item.question(user_ctx.currency) for item in draft.described
                )
                undated = undated_lines(draft)
                if undated:
                    notes.append(UNDATED_NOTE.format(lines=", ".join(undated)))
                after = setup_queries.setup_state(
                    s, load_user_context(s, user_ctx.user_id, now=call.now)
                )
                if after.setup_complete and not before.setup_complete:
                    analytics.emit("onboarding_completed")
                return BudgetSavedOut(
                    status=outcome.status,
                    month=f"{draft.year:04d}-{draft.month:02d}",
                    currency=user_ctx.currency,
                    plan_total=money(draft.plan_total),
                    category_count=len(draft.allocation.allocations),
                    set_by_you=[
                        AmountSetOut(
                            category=key,
                            category_label=category_label(key),
                            amount=money(amount),
                        )
                        for key, amount in sorted(draft.allocation.manual.items())
                    ],
                    notes=notes,
                )

            return await session.run_sync(write)

        return await runtime.execute_write(
            "save_monthly_budget",
            FINANCE_WRITE,
            body,
            ctx=ctx,
            intent="save_budget",
        )

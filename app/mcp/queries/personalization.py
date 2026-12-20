"""The evidence behind one user's reviewed budget and calendar suggestions
(owner brief 2026-12-01; docs/chatgpt-app/economic-personalization.md).

Three things, each read from MITA's own tables inside the caller's
transaction, never from a provider or the model:

* the household's **income position** — its national income fifth from
  official statistics (``app/regional/income_position``), or MITA's own US
  profile (provisional), or no class at all;
* each MITA line's **evidence**, first wins: what the user said (a planned
  purchase with its usual amount), their own history on the line, official
  statistics for their income fifth (or the country's households), MITA's
  generic share (the same for every class);
* the user's **history by line**: which local days, and how much a month,
  they spent on each line in complete months — for amounts and for cadence
  (``spending_rhythm``).

The user's own amounts (F-11), bills, savings and the user's "that is
everything" (2.8) never reach here: those lines are kept or left out before
any evidence is looked at.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.country_profiles_loader import has_own_thresholds, profile_currency
from app.db.models.regional import RegionalObservation
from app.mcp.categories import line_key
from app.mcp.queries import ledger
from app.mcp.queries import setup as setup_queries
from app.mcp.queries.periods import UserContext, month_days
from app.regional import catalog
from app.regional import reference as reference_engine
from app.regional.income_position import (
    PROVISIONAL,
    IncomePosition,
    household,
    income_position,
)
from app.services.core.engine.spending_rhythm import (
    Cadence,
    complete_months_before,
    history_cadence,
    is_habit,
)
from app.services.core.engine.spending_schedule import (
    KIND_NOT_APPLICABLE,
    KIND_PLANNED,
    SpendingPattern,
    purchase_dates,
)
from app.services.expense_lines import LineMap

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
# ``line_history(first_recorded=…)`` not given: read it (None is an answer:
# nothing recorded yet).
READ_FIRST = object()

# Every statistic the income position and the references read: one query.
EVIDENCE_INDICATORS = (
    catalog.INCOME_CUTOFF,
    catalog.PRICE_INDEX_ANNUAL,
    catalog.HOUSEHOLD_EXPENDITURE,
    catalog.SPENDING_SHARE,
    catalog.SPENDING_SHARE_BY_QUINTILE,
    catalog.EXPENDITURE_BY_QUINTILE,
    catalog.HOUSEHOLDS_BUYING,
)

# A provisional class from MITA's own profile thresholds (the US, its four
# states): never verified against current official figures.
MITA_PROFILE = "mita_profile"
PROFILE_REASON = (
    "MITA's own thresholds for this region (set in its currency, never "
    "verified against current official figures)"
)

# How a MITA line's amount was chosen, first wins.
BASIS_PATTERN = "planned_pattern"  # purchases the user described × usual amount
BASIS_HISTORY = "history"  # the user's own average on the line
BASIS_STATISTICS = "regional_statistics"  # official, by income fifth or country
BASIS_DEFAULT = "mita_default"  # MITA's generic share, the same for every class
BASIS_RANK = {BASIS_PATTERN: 1, BASIS_HISTORY: 2, BASIS_STATISTICS: 3}

# Which official reference a MITA line takes: by income fifth first, then
# every household in the country. Fuel: in Europe only for every household
# (Eurostat has no figure by income fifth; households that buy fuel), in the
# US by BLS income group (Table 1101, every consumer unit of the group).
CLASS_REFERENCE_LINES: Dict[str, str] = {
    "groceries": "food",
    "clothing": "clothing",
    "dining out": "restaurants",
    "transport gas": "fuel",
}
COUNTRY_REFERENCE_LINES: Dict[str, str] = {
    "groceries": "food",
    "clothing": "clothing",
    "transport gas": "fuel",
}
# A figure for "households that buy it" fits only a user who said they do:
# the fuel figure applies only to a fuel line the user confirmed (a stated
# pattern), never to MITA's default line for someone who may have no car.
CONFIRMED_ONLY = frozenset({"transport gas"})
# app/regional/us_spending.PROVIDER (imported lazily there)
US_PROVIDER = "bls_ce"


# The columns the pure engines read (``income_position``, ``reference``):
# plain rows, not ORM objects — a classified user's country has ~160.
EVIDENCE_COLUMNS = (
    RegionalObservation.provider,
    RegionalObservation.geo_code,
    RegionalObservation.indicator,
    RegionalObservation.category,
    RegionalObservation.series_key,
    RegionalObservation.period,
    RegionalObservation.period_start,
    RegionalObservation.value,
    RegionalObservation.currency,
    RegionalObservation.quality_flags,
)


def evidence_rows(db: Session, ctx: UserContext) -> List:
    """MITA's copy of the statistics for the user's confirmed country — none
    without one or with regional statistics off. One indexed query
    (``ix_regional_observations_geo_indicator``)."""
    if ctx.country is None or not ctx.regional_context_enabled:
        return []
    return list(
        db.execute(
            select(*EVIDENCE_COLUMNS).where(
                RegionalObservation.geo_code == ctx.country,
                RegionalObservation.indicator.in_(EVIDENCE_INDICATORS),
            )
            # a stable order: the engines never depend on how rows arrive
            .order_by(
                RegionalObservation.indicator,
                RegionalObservation.series_key,
                RegionalObservation.period,
            )
        )
    )


def position_of(ctx: UserContext, rows: Iterable) -> IncomePosition:
    """The household's income position from official statistics; for a
    region with MITA's own thresholds in the user's currency (the US), a
    provisional class from them; otherwise not classified."""
    found = income_position(
        rows,
        country=ctx.country,
        currency=ctx.currency if setup_queries.currency_set(ctx) else None,
        monthly_income=ctx.stated_monthly_income,
        household_size=ctx.household_size,
        children_under_14=ctx.children_under_14,
        today=ctx.today,
        enabled=ctx.regional_context_enabled,
    )
    if found.classified:
        return found
    if ctx.country == "US":
        return us_position(ctx, found)
    region = (ctx.region or "").upper()
    income = ctx.stated_monthly_income
    # Only for a country the user confirmed (``ctx.country``): the app's
    # registration stores "US" by default, which is not a statement (2.8),
    # so a profile region must belong to the confirmed country (independent
    # review 2026-12-02, F4).
    confirmed = ctx.country is not None and (
        region == ctx.country or region.startswith(ctx.country + "-")
    )
    if (
        income is not None
        and income > 0
        and confirmed
        and ctx.regional_context_enabled
        and setup_queries.currency_set(ctx)
        and has_own_thresholds(region)
        and profile_currency(region) == ctx.currency
    ):
        from app.services.core.income_classification_service import classify_income

        return replace(
            found,
            status=PROVISIONAL,
            tier=classify_income(float(income), region).value,
            quintile=None,
            reasons=(MITA_PROFILE,),
        )
    return found


def us_position(ctx: UserContext, found: IncomePosition) -> IncomePosition:
    """A US household among its state's household income fifths (Census ACS
    2025, B19080) by the gross annual income the user stated — never MITA's
    own thresholds on the monthly net income (owner brief 2026-12-18, §6:
    no net × 12, no per-person income, no tax factor). Without the state or
    the gross income: not classified, with what is missing."""
    from app.regional import income_position as position_engine
    from app.regional import us_reference

    if not ctx.regional_context_enabled:
        return found
    reasons = []
    ref = us_reference.state(ctx.us_state)
    if ref is None:
        reasons.append("no_us_state")
    if ctx.household_gross_income_min is None:
        reasons.append("no_gross_income")
    if reasons:
        return replace(
            found,
            status=position_engine.NOT_CLASSIFIED,
            tier=None,
            quintile=None,
            reasons=tuple(reasons),
            country="US",
        )
    low = ctx.household_gross_income_min
    high = ctx.household_gross_income_max
    first, last = us_reference.quintile_range(low, high, ref)
    status = position_engine.CLASSIFIED
    if first != last:
        reasons.append("range_spans_fifths")
    if us_reference.near_cutoff(low, ref) or (
        high is not None and us_reference.near_cutoff(high, ref)
    ):
        reasons.append("near_cutoff")
    # the EU rule (``incomes_older``): provisional when the survey's incomes
    # are two or more years older than the income compared with them
    if (
        ctx.household_gross_income_year is not None
        and ctx.household_gross_income_year - us_reference.income_year() >= 2
    ):
        reasons.append("income_year_differs")
    if reasons:
        status = position_engine.PROVISIONAL
    return IncomePosition(
        status=status,
        tier=position_engine.TIER_OF_QUINTILE[first],
        quintile=first,
        reasons=tuple(reasons),
        country="US",
        currency="USD",
        household_size=ctx.household_size,
        children_under_14=ctx.children_under_14,
        survey_year=us_reference.income_year(),
        income_year=us_reference.income_year(),
        area=ref.code,
        area_name=ref.name,
        quintile_high=last if last != first else None,
        gross_annual_income=low,
        gross_annual_income_to=high,
        annual_cutoffs=tuple(ref.upper_limits),
    )


def engine_tier(position: IncomePosition) -> Optional[str]:
    """Whose shares the engine uses for MITA's lines with no evidence: the
    generic ones, the same for every class, always.

    A class changes an amount only where official figures for that class
    exist (``line_evidence``): MITA's per-class shares
    (``get_budget_weights``: entertainment 4 % of income "low" … 10 % "high";
    the US profile's are the same table) were never derived from data, and
    the brief allows class-specific defaults "only where evidence supports
    them", else a neutral fallback. MITA's US thresholds still give a
    provisional class label, never class shares (independent review
    2026-12-02)."""
    return None


@dataclass(frozen=True)
class LineHistory:
    """The user's spending on each line in complete months."""

    months: Tuple[Tuple[int, int], ...] = ()
    days: Mapping[str, Tuple[date, ...]] = field(default_factory=dict)
    totals: Mapping[str, Decimal] = field(default_factory=dict)
    # The same spending per expense category (before mapping to lines): the
    # preview's recorded_average reads it, so a line's recorded average and
    # its history amount come from the same expenses (independent review
    # 2026-12-02, F2: other currencies and linked bill payments in one and
    # not the other gave "recorded 316.67 vs 216.67 planned").
    categories: Mapping[str, Decimal] = field(default_factory=dict)

    def average(self, line: str) -> Optional[Decimal]:
        """The line's monthly average over the months read — only when it is a
        habit (``spending_rhythm.is_habit``: at least two purchase days in each
        of at least two fully recorded months)."""
        if not is_habit(self.days.get(line, ()), self.months):
            return None
        total = self.totals.get(line, ZERO)
        if total <= ZERO:
            return None
        return (total / len(self.months)).quantize(CENT, ROUND_HALF_UP)

    def cadence(self, line: str) -> Cadence:
        return history_cadence(self.days.get(line, ()), self.months)


def line_history(
    db: Session,
    ctx: UserContext,
    buckets: Iterable[str],
    year: int,
    month: int,
    first_recorded: object = READ_FIRST,
    lines: Optional[LineMap] = None,
) -> LineHistory:
    """The complete months among the three before ``(year, month)`` — the
    preview's own window (``budget_draft.history_before``) — none before the
    first recorded expense: each expense on its plan line (``lines``, the
    ledger's rule, ``expense_lines``; without it ``line_key`` with
    ``buckets``); a payment linked to a saved bill never counts on an
    everyday line. ``first_recorded``: the first recorded expense's local
    day when the caller already read it."""
    if first_recorded is READ_FIRST:
        first_recorded = ledger.first_expense_day(db, ctx)
    months = tuple(
        complete_months_before(ctx.today, first_recorded, target=(year, month))
    )
    if not months:
        return LineHistory()
    start = date(*months[0], 1)
    end = month_days(*months[-1])[1]
    spend = ledger.unlinked_daily_totals(db, ctx, start, end)
    buckets = set(buckets)
    days: Dict[str, set] = defaultdict(set)
    totals: Dict[str, Decimal] = defaultdict(lambda: ZERO)
    categories: Dict[str, Decimal] = defaultdict(lambda: ZERO)
    for (day, code), amount in spend.items():
        if amount <= ZERO:
            continue
        line = lines.line_of(code) if lines is not None else line_key(code, buckets)
        days[line].add(day)
        totals[line] += amount
        categories[code] += amount
    return LineHistory(
        months=months,
        days={line: tuple(sorted(found)) for line, found in days.items()},
        totals=dict(totals),
        categories=dict(categories),
    )


@dataclass(frozen=True)
class LineEvidence:
    """What one MITA line's amount rests on."""

    basis: str  # planned_pattern | history | regional_statistics | mita_default
    amount: Optional[Decimal] = None  # None: MITA's share for the class
    reference: Optional[reference_engine.Reference] = None
    months: int = 0  # history: complete months read
    purchases: int = 0  # planned_pattern: purchases this month
    typical_amount: Optional[Decimal] = None


@dataclass(frozen=True)
class Evidence:
    position: IncomePosition
    lines: Mapping[str, LineEvidence]
    history: LineHistory
    class_references: Mapping[str, reference_engine.Reference]
    country_references: Mapping[str, reference_engine.Reference]

    @property
    def line_amounts(self) -> Dict[str, Decimal]:
        """What the engine is given for MITA's lines with evidence."""
        return {
            line: item.amount
            for line, item in self.lines.items()
            if item.amount is not None
        }

    @property
    def line_ranks(self) -> Dict[str, int]:
        """How strong each line's evidence is, 1 the strongest: when the
        money left does not cover every line, MITA's own shares give way
        first, then statistics, then history, then what the user said."""
        return {
            line: BASIS_RANK[item.basis]
            for line, item in self.lines.items()
            if item.amount is not None
        }


def statistics(
    rows: Sequence,
    ctx: UserContext,
    position: IncomePosition,
    as_of: Optional[date] = None,
) -> Tuple[
    Dict[str, reference_engine.Reference], Dict[str, reference_engine.Reference]
]:
    """``(by income fifth, every household)`` references for the household.
    By income fifth only when MITA classified it from official statistics;
    the country's all-household figures whenever MITA holds them (country
    evidence needs no class). The household as the position counts it
    (the others aged 14+ when their ages are not known). A US household:
    ``us_statistics`` (2.12)."""
    if ctx.country == "US":
        return us_statistics(ctx, as_of)
    if not rows:
        return {}, {}
    scale = position.scale
    if scale is None:
        scale = household(ctx.household_size, ctx.children_under_14)[0]
    by_class = (
        reference_engine.class_references(
            rows,
            country=ctx.country,
            currency=ctx.currency,
            quintile=position.quintile,
            scale=scale,
            today=ctx.today,
        )
        if position.quintile is not None
        else {}
    )
    by_country = reference_engine.references(
        rows,
        country=ctx.country,
        currency=ctx.currency,
        household_size=ctx.household_size,
        today=ctx.today,
        scale=scale,
    )
    return by_class, by_country


def us_statistics(
    ctx: UserContext,
    as_of: Optional[date] = None,
) -> Tuple[
    Dict[str, reference_engine.Reference], Dict[str, reference_engine.Reference]
]:
    """A US household's references (owner brief 2026-12-19, §2): national
    BLS spending of the NATIONAL income fifth of its stated gross annual
    income (chosen apart from its state fifth), at its state's BEA price
    level, for its size — ``app/regional/us_spending.py``. None when the
    user turned statistics off. ``as_of``: the first day of the planned
    month (its year decides whether the survey's dollars are current,
    provisional or refused)."""
    from app.regional import us_spending

    if not ctx.regional_context_enabled:
        return {}, {}
    return us_spending.references(
        state_code=ctx.us_state,
        currency=ctx.currency,
        gross_low=ctx.household_gross_income_min,
        gross_high=ctx.household_gross_income_max,
        household_size=ctx.household_size,
        today=ctx.today,
        as_of=as_of,
    )


def _reference_amount(ref: reference_engine.Reference) -> Optional[Decimal]:
    if ref.status != reference_engine.AVAILABLE:
        return None
    amount = ref.household_amount if ref.household_amount is not None else ref.per_adult
    return amount if amount is not None and amount > ZERO else None


def line_evidence(
    line: str,
    *,
    pattern: Optional[SpendingPattern],
    year: int,
    month: int,
    history: LineHistory,
    by_class: Mapping[str, reference_engine.Reference],
    by_country: Mapping[str, reference_engine.Reference],
    bill_lines: frozenset = frozenset(),
) -> LineEvidence:
    """One MITA line's evidence, first wins (the brief's hierarchy).
    ``bill_lines``: MITA lines whose expense categories the user has a saved
    bill in this month — their history may hold that bill's payments (paid
    without a link), so it is not an amount (it would be budgeted twice)."""
    if (
        pattern is not None
        and pattern.kind == KIND_PLANNED
        and pattern.typical_amount is not None
    ):
        dates = purchase_dates(pattern, year, month)
        if dates:
            return LineEvidence(
                BASIS_PATTERN,
                (pattern.typical_amount * len(dates)).quantize(CENT, ROUND_HALF_UP),
                purchases=len(dates),
                typical_amount=pattern.typical_amount,
            )
    average = history.average(line) if line not in bill_lines else None
    if average is not None:
        return LineEvidence(BASIS_HISTORY, average, months=len(history.months))
    confirmed = pattern is not None and pattern.kind != KIND_NOT_APPLICABLE
    # A US reference MITA could not use is kept, so the line says why it
    # fell back to MITA's share (2.12: fuel has no verified figure, a range
    # spans two groups, no state). Eurostat lines keep 2.11's output.
    fallback = None
    for key, refs in (
        (CLASS_REFERENCE_LINES.get(line), by_class),
        (COUNTRY_REFERENCE_LINES.get(line), by_country),
    ):
        if line in CONFIRMED_ONLY and not confirmed:
            break
        ref = refs.get(key) if key else None
        amount = _reference_amount(ref) if ref is not None else None
        if amount is not None:
            return LineEvidence(BASIS_STATISTICS, amount, reference=ref)
        if (
            fallback is None
            and ref is not None
            and getattr(ref, "provider", None) == US_PROVIDER
        ):
            fallback = ref
    return LineEvidence(BASIS_DEFAULT, reference=fallback)


def evidence(
    db: Session,
    ctx: UserContext,
    *,
    lines: Iterable[str],
    patterns: Mapping[str, SpendingPattern],
    year: int,
    month: int,
    buckets: Iterable[str],
    first_recorded: object = READ_FIRST,
    bill_categories: Iterable[str] = (),
    line_map: Optional[LineMap] = None,
) -> Evidence:
    """Everything the reviewed budget needs to choose MITA's lines' amounts.
    ``lines``: MITA's own lines still in the plan; ``buckets``: the lines
    expenses are matched to (``line_key``) unless ``line_map`` (the ledger's
    rule, ``expense_lines``) is given; ``bill_categories``: the expense
    categories of the user's saved bills this month."""
    rows = evidence_rows(db, ctx)
    position = position_of(ctx, rows)
    by_class, by_country = statistics(rows, ctx, position, date(year, month, 1))
    history = line_history(db, ctx, buckets, year, month, first_recorded, line_map)
    buckets = set(buckets)
    bill_lines = frozenset(
        line_map.line_of(code) if line_map is not None else line_key(code, buckets)
        for code in bill_categories
    )
    found = {
        line: line_evidence(
            line,
            pattern=patterns.get(line),
            year=year,
            month=month,
            history=history,
            by_class=by_class,
            by_country=by_country,
            bill_lines=bill_lines,
        )
        for line in sorted(set(lines))
    }
    return Evidence(position, found, history, by_class, by_country)

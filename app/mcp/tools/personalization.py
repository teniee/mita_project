"""How the reviewed budget and the calendar say what MITA's personalization
rests on (2.11; docs/chatgpt-app/economic-personalization.md): the
household's income position, each line's amount basis and its cadence."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional, Sequence

from app.mcp.categories import label as category_label
from app.mcp.countries import country_name
from app.mcp.queries import personalization
from app.mcp.schemas import (
    AmountBasisOut,
    CadenceOut,
    IncomePositionOut,
    IncomeReasonOut,
)
from app.mcp.serializers import cadence_of, money, optional_money
from app.mcp.tools import regional as regional_tools
from app.regional import income_position as position_engine
from app.regional import reference as reference_engine
from app.regional import us_spending
from app.services.core.engine import spending_rhythm as rhythm_engine
from app.services.core.engine.counted_purchases import MonthCost
from app.services.core.engine.spending_schedule import (
    KIND_PLANNED,
    SpendingPattern,
    dates_are_stated,
)

FIFTH_WORDS = {1: "bottom", 2: "second", 3: "middle", 4: "fourth", 5: "top"}

NOT_CLASSIFIED_NOTE = (
    "MITA could not place this income in its country's distribution: no "
    "income class. Its own lines take, in this order, the user's stated "
    "purchases, their own history, official national figures where they "
    "exist (amount_basis says which), else MITA's generic shares, which do "
    "not adjust for the currency or local prices. Never tell the user they "
    "have an income class."
)
# What sets MITA's lines a statistic did not set (independent review
# 2026-12-02, F1: lines set by history were called "generic shares").
OTHER_LINES = (
    "the other lines the user's history or stated purchases where "
    "amount_basis says so, else MITA's generic shares (the same for every class)"
)


def _reasons(codes: Sequence[str]):
    texts = dict(position_engine.REASONS)
    texts[personalization.MITA_PROFILE] = personalization.PROFILE_REASON
    return [IncomeReasonOut(code=c, text=texts.get(c, c)) for c in codes]


def income_position_out(position) -> IncomePositionOut:
    if getattr(position, "area", None):
        return us_position_out(position)
    official = position.quintile is not None
    basis = (
        "official_statistics"
        if official
        else ("mita_profile" if position.tier is not None else "none")
    )
    return IncomePositionOut(
        status=position.status,
        tier=position.tier,
        income_fifth=position.quintile,
        basis=basis,
        reasons=_reasons(position.reasons),
        country=position.country,
        currency=position.currency,
        household_size=position.household_size,
        children_under_14=position.children_under_14,
        adult_equivalents=(
            format(position.scale.normalize(), "f")
            if position.scale is not None
            else None
        ),
        adult_equivalents_basis=position.scale_basis,
        per_adult_equivalent=optional_money(position.equivalised_monthly),
        in_income_year_money=optional_money(position.in_income_year_money),
        fifth_upper_limits=[money(c) for c in position.cutoffs_monthly],
        survey_year=position.survey_year,
        income_year=position.income_year,
        price_year=position.price_year,
        price_factor=(
            format(position.price_factor, "f")
            if position.price_factor is not None
            else None
        ),
        distribution_growth=(
            format(position.distribution_growth, "f")
            if position.distribution_growth is not None
            else None
        ),
        price_growth=(
            format(position.price_growth, "f")
            if position.price_growth is not None
            else None
        ),
        source=(
            "Source: Eurostat (ilc_di01, prc_hicp_aind)"
            if official
            else (
                "MITA's own US profile (app/config/country_profiles)"
                if basis == "mita_profile"
                else None
            )
        ),
        method=(
            position_engine.METHOD
            if official
            else (
                "MITA's own annual income thresholds for this region, in its "
                "currency."
                if basis == "mita_profile"
                else NOT_CLASSIFIED_NOTE
            )
        ),
        limitation=position_engine.LIMITATION,
    )


def _lines_words(lines) -> str:
    return ", ".join(category_label(code) for code in sorted(lines))


def position_words(position, statistics_lines=(), *, evidence_first=False) -> str:
    """One sentence for the assumptions list. ``statistics_lines``: MITA's
    lines whose amount official figures set in this draft."""
    where = country_name(position.country) if position.country else "the country"
    other_lines = "ask for amounts without evidence" if evidence_first else OTHER_LINES
    if getattr(position, "area", None) and position.quintile is not None:
        span = FIFTH_WORDS[position.quintile]
        if position.quintile_high:
            span += f" to {FIFTH_WORDS[position.quintile_high]}"
        text = (
            f"Income position: the {span} fifth of household incomes in "
            f"{position.area_name} (Census ACS {position.income_year}, gross "
            "household income before tax) — a statistical position, not a "
            "judgment; the position itself sets no amount."
        )
        if statistics_lines:
            text += (
                " Estimates from national BLS spending of households in BLS's "
                "income group for the same gross income (2025 lower limits "
                "$32,623 / $60,056 / $99,007 / $160,635 — chosen apart from the "
                f"state position), adjusted to {position.area_name}'s price level "
                "(BEA) and the household's size, set "
                f"{_lines_words(statistics_lines)} (amount_basis "
                "regional_statistics)."
                + (
                    ""
                    if evidence_first
                    else " The other lines keep MITA's generic shares."
                )
            )
        if position.status == position_engine.PROVISIONAL:
            text += (
                " Provisional: "
                + "; ".join(position_engine.REASONS.get(c, c) for c in position.reasons)
                + "."
            )
        return text
    if position.quintile is not None:
        text = (
            f"Income class: {position.tier.replace('_', ' ')} — the "
            f"{FIFTH_WORDS[position.quintile]} fifth of incomes in {where} "
            f"(EU-SILC {position.survey_year}, incomes of {position.income_year}, "
            "per adult equivalent)."
        )
        if statistics_lines:
            text += (
                f" Official spending figures set {_lines_words(statistics_lines)};"
                f" {other_lines}."
            )
        if position.status == position_engine.PROVISIONAL:
            text += (
                " Provisional: "
                + "; ".join(position_engine.REASONS.get(c, c) for c in position.reasons)
                + "."
            )
        if (
            position.distribution_growth is not None
            and position.price_growth is not None
        ):
            text += (
                f" In {where} the distribution's limits rose "
                f"{position.distribution_growth} % in its latest year against "
                f"{position.price_growth} % prices."
            )
        return text
    if position.tier is not None:
        if evidence_first:
            return "A provisional income label does not determine a spending amount."
        return (
            f"Income class: {position.tier.replace('_', ' ')}, provisional — "
            f"{personalization.PROFILE_REASON}; a label only: no class changes an "
            "amount — MITA's lines take the user's history or stated purchases "
            "where amount_basis says so, else MITA's default shares for the "
            "region, the same for every class."
        )
    reason = position.reasons[0] if position.reasons else "no_distribution"
    text = "Not classified: " + position_engine.REASONS.get(reason, reason) + "."
    if statistics_lines:
        text += (
            f" Official national figures for {where} set "
            f"{_lines_words(statistics_lines)}; {other_lines}."
        )
    return text + " Never tell the user they have an income class."


def us_position_out(position) -> IncomePositionOut:
    return IncomePositionOut(
        status=position.status,
        tier=position.tier,
        income_fifth=position.quintile,
        income_fifth_to=position.quintile_high,
        basis="official_statistics",
        reasons=_reasons(position.reasons),
        country="US",
        currency="USD",
        household_size=position.household_size,
        children_under_14=position.children_under_14,
        us_state=position.area,
        us_state_name=position.area_name,
        gross_annual_income=optional_money(position.gross_annual_income),
        gross_annual_income_to=optional_money(position.gross_annual_income_to),
        annual_fifth_upper_limits=[money(Decimal(c)) for c in position.annual_cutoffs],
        survey_year=position.survey_year,
        income_year=position.income_year,
        source=(
            "Source: U.S. Census Bureau, American Community Survey 2025 1-year "
            f"(B19080), {position.area_name}"
        ),
        method=position_engine.METHOD_US,
        limitation=position_engine.LIMITATION_US,
    )


BASIS_DETAIL = {
    personalization.BASIS_PATTERN: (
        "{purchases} purchases this month the user described × their usual " "{typical}"
    ),
    personalization.BASIS_HISTORY: (
        "the user's own average on this line over {months} fully recorded months"
    ),
    personalization.BASIS_DEFAULT: (
        "MITA's generic share of the income — not evidence about the user or "
        "their class; ask what they actually spend"
    ),
}


def adult_equivalents_words(scale: Optional[Decimal]) -> str:
    value = scale if scale is not None else Decimal("1")
    text = format(value.normalize(), "f")
    return f"{text} adult equivalent" + ("" if value == 1 else "s")


def _us_statistics_detail(ref: reference_engine.Reference) -> str:
    """A US reference in words (2.12): whose spending, for what household,
    at which prices — every input named so it can be checked."""
    who = (
        f"consumer units in the {FIFTH_WORDS.get(ref.quintile, '')} BLS income "
        "group (quintile of income before taxes)"
        if ref.scope == "income_quintile"
        else "every consumer unit"
    )
    people = ref.household_size or 1
    text = (
        f"an estimate from official figures: what {who} in the United States "
        f"spent on average (BLS Consumer Expenditure Surveys {ref.survey_year}, "
        f"in {ref.price_year} dollars), for a household "
        f"of {people} (square-root scale against "
        f"{format(ref.cu_persons.normalize(), 'f')} persons per consumer unit), "
        f"at {ref.geography_name}'s price level (BEA "
        f"{'goods' if ref.rpp_line == 'goods' else 'other services'} parity "
        f"{format(ref.rpp.normalize(), 'f')})"
    )
    if ref.category in ("restaurants", "clothing"):
        text += (
            " — an average that includes households that spent nothing on it, "
            "so below what people who do spend; ask what the user spends"
        )
    elif ref.category == "fuel":
        text += (
            " — an average over every consumer unit of the group, including "
            "those that bought no fuel, so below what a household that drives "
            "usually spends; ask what the user spends"
        )
    if us_spending.FLAG_PROVISIONAL in (ref.quality_flags or ()):
        text += (
            f"; provisional: in {ref.price_year} dollars, not carried forward "
            "to this year's prices"
        )
    return text


def _statistics_detail(ref: reference_engine.Reference, position) -> str:
    if ref.provider == us_spending.PROVIDER:
        return _us_statistics_detail(ref)
    if ref.scope == "income_quintile":
        who = f"households in the {FIFTH_WORDS.get(ref.quintile, '')} income fifth"
    elif ref.buying_percent is not None:
        who = "households that buy it"
    else:
        who = "every household"
    where = country_name(position.country) if position.country else "the country"
    text = (
        f"official figures: what {who} in {where} spent a month on average "
        f"(household budget survey {ref.survey_year} at {ref.price_year} prices), "
        f"for {adult_equivalents_words(ref.household_scale)}"
    )
    if ref.buying_percent is None and ref.category in ("restaurants", "clothing"):
        # an average over everyone, buyers or not (the 2.9 reason this was
        # never shown as a reference for one person's line): said with it
        text += (
            " — an average that includes households that spent nothing on it, "
            "so below what people who do spend; ask what the user spends"
        )
    return text


def amount_basis_out(
    *,
    line: str,
    amount: Decimal,
    user_set: bool,
    evidence: Optional[personalization.LineEvidence],
    position,
    requested: Optional[Decimal] = None,
    counted: Optional[MonthCost] = None,
) -> AmountBasisOut:
    """``requested``: what the engine asked for the line before fitting the
    money left (``ProfileAllocation.requested``) — for every MITA line, so a
    generic share cut to fit says so too. ``counted``: the month's purchases a
    line of the user's own is the cost of (``own_amounts``)."""
    if user_set and counted is not None:
        return AmountBasisOut(
            basis=personalization.BASIS_PATTERN,
            requested=money(amount),
            scaled_to_fit=False,
            detail=BASIS_DETAIL[personalization.BASIS_PATTERN].format(
                purchases=counted.purchases, typical=money(counted.price)
            ),
        )
    if user_set:
        return AmountBasisOut(
            basis="user_amount",
            requested=money(amount),
            scaled_to_fit=False,
            detail="the amount the user set (kept exactly)",
        )
    if evidence is None or evidence.amount is None:
        unused = evidence.reference if evidence is not None else None
        return AmountBasisOut(
            basis="mita_default",
            requested=optional_money(requested),
            scaled_to_fit=requested is not None and amount < requested,
            detail=BASIS_DETAIL[personalization.BASIS_DEFAULT],
            # a US figure MITA could not use, with its reason (2.12)
            reference=(
                regional_tools.reference_out(unused) if unused is not None else None
            ),
        )
    requested = requested if requested is not None else evidence.amount
    if evidence.basis == personalization.BASIS_STATISTICS:
        detail = _statistics_detail(evidence.reference, position)
    elif evidence.basis == personalization.BASIS_PATTERN:
        detail = BASIS_DETAIL[evidence.basis].format(
            purchases=evidence.purchases, typical=money(evidence.typical_amount)
        )
    else:
        detail = BASIS_DETAIL[evidence.basis].format(months=evidence.months)
    return AmountBasisOut(
        basis=evidence.basis,
        requested=money(requested),
        scaled_to_fit=amount < requested,
        months=evidence.months or None,
        detail=detail,
        reference=(
            regional_tools.reference_out(evidence.reference)
            if evidence.reference is not None
            else None
        ),
    )


def cadence_out(
    *,
    line: str,
    replaces: Sequence[str],
    pattern: Optional[SpendingPattern],
    purchase_days: Sequence = (),
    history: Optional[rhythm_engine.Cadence] = None,
) -> CadenceOut:
    """A preview line's cadence: the purchases the user described, else
    their own history, else none (with the question to ask)."""
    rhythm = rhythm_engine.rhythm_of(line, replaces)
    if pattern is not None and pattern.kind == KIND_PLANNED and purchase_days:
        cadence = rhythm_engine.Cadence(
            (
                rhythm_engine.STATED
                if dates_are_stated(pattern)
                else rhythm_engine.PROPOSED
            ),
            occasions_per_month=len(purchase_days),
            weekdays=tuple(sorted({d.weekday() for d in purchase_days})),
        )
    else:
        cadence = history if history is not None else rhythm_engine.NO_CADENCE
    return cadence_of(cadence, line, rhythm)

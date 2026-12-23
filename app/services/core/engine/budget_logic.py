from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Optional

from app.config.country_profiles_loader import get_profile
from app.services.core.engine.user_budget_lines import (
    ENGINE_BUCKETS,
    PlanDoesNotFit,
    check_fits,
)
from app.services.core.income_classification_service import (
    IncomeTier,
    classify_income,
    get_budget_weights,
    get_tier_string,
)

_CENT = Decimal("0.01")


def _money(value) -> Decimal:
    """Convert any numeric input to a 2-dp Decimal using financial rounding.

    Money math must not run in binary float: sub-cent inputs broke the
    reconciliation invariant (income == fixed + savings + discretionary to
    the cent) and round() rounds half-to-even ('banker's'), not half-up
    (V2 / INV-6).
    """
    if not isinstance(value, Decimal):
        value = Decimal(str(value))
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def _scale_by_rank(allocations: dict, ranks: dict, available: Decimal) -> dict:
    """``allocations`` fitted into ``available``, strongest evidence first:
    lines of a lower rank number keep their amount while the money lasts; the
    group where it runs out is scaled down proportionally and every weaker
    group gets nothing. Lines without a rank are the weakest."""
    weakest = max(ranks.values(), default=0) + 1
    room = _money(available)
    fitted = {}
    for rank in sorted({ranks.get(k, weakest) for k in allocations}):
        group = {
            k: _money(v)
            for k, v in sorted(allocations.items())
            if ranks.get(k, weakest) == rank
        }
        need = sum(group.values(), Decimal("0.00"))
        if need <= room:
            fitted.update(group)
            room -= need
        else:
            fitted.update(_share_cents(group, room))
            room = Decimal("0.00")
    return fitted


def _share_cents(group: dict, total: Decimal) -> dict:
    """``total`` shared between ``group``'s lines in proportion to their
    amounts, to the cent: floors first, then one cent each to the largest
    remainders (ties to the line name), so the parts add up to ``total``
    exactly — never a cent over the money left."""
    cents = int((_money(total) * 100).to_integral_value())
    whole = sum(group.values(), Decimal("0.00"))
    if whole <= 0 or cents <= 0:
        return {k: Decimal("0.00") for k in group}
    exact = {k: Decimal(cents) * v / whole for k, v in group.items()}
    floors = {k: int(e) for k, e in exact.items()}
    rest = cents - sum(floors.values())
    for k in sorted(group, key=lambda k: (-(exact[k] - floors[k]), k))[:rest]:
        floors[k] += 1
    return {k: Decimal(c) / 100 for k, c in floors.items()}


# The tier whose shares MITA uses for a household it has not classified
# (economic personalization, 2.11): the set the old stub thresholds gave almost
# every income (166.67 to 4,800 a month) — kept so an unclassified budget is
# what it was, but never called a class.
GENERIC_TIER = IncomeTier.LOWER_MIDDLE
NOT_CLASSIFIED = "not_classified"


_RANKS = (1, 2, 3)


def _checked_evidence(evidence: Optional[dict]) -> Optional[dict]:
    """The evidence a caller passes, validated: a known tier or None, amounts
    that are finite and above 0, ranks 1–3. Anything else is dropped, never
    used — the engine never trusts a caller with money it cannot check."""
    if evidence is None:
        return None
    # "income_tier" absent: classify by the region's profile; present: the
    # caller's class (None = generic shares). An unknown value is generic.
    tier = evidence.get("income_tier")
    if tier is not None and tier not in {t.value for t in IncomeTier}:
        tier = None
    amounts = {}
    for line, amount in (evidence.get("line_amounts") or {}).items():
        try:
            value = Decimal(str(amount))
        except (InvalidOperation, ValueError, TypeError):
            continue
        if value.is_finite() and value > 0:
            amounts[str(line)] = _money(value)
    ranks = {
        str(line): rank
        for line, rank in (evidence.get("line_ranks") or {}).items()
        if isinstance(rank, int) and rank in _RANKS and str(line) in amounts
    }
    checked = {"line_amounts": amounts, "line_ranks": ranks}
    if "income_tier" in evidence:
        checked["income_tier"] = tier
    return checked


def generate_budget_from_answers(
    answers: dict, *, evidence: Optional[dict] = None
) -> dict:
    """MITA's budget from onboarding-style answers.

    ``evidence`` (keyword only; from the ChatGPT app's reviewed budget, 2.11
    economic personalization, docs/chatgpt-app/economic-personalization.md —
    never read from ``answers``, which the app's routes take from a client):

    * ``income_tier`` — the household's class decided by the caller from
      official statistics (``app/regional/income_position``), or None for a
      household MITA could not classify, or whose lines without evidence use
      the generic shares. Without ``evidence``, the class comes from the
      region's profile as before (the app's onboarding).
    * ``line_amounts`` — amounts for some of MITA's own lines from evidence
      (the user's stated purchases, their history, official statistics by
      income fifth), replacing the line's share up or down.
    * ``line_ranks`` — how strong each one's evidence is (1–3): when the money
      left is too little, the weakest gives way first, to the cent.

    Every MITA line is only ever scaled DOWN to fit the money left, never up;
    what no line takes stays unallocated.
    """
    evidence = _checked_evidence(evidence)
    region = answers.get("region", "US")
    profile = get_profile(region)
    behavior = profile.get("default_behavior", "balanced")

    income_data = answers.get("income") or {}
    monthly_income = _money(income_data.get("monthly_income") or 0)
    additional_income = _money(income_data.get("additional_income") or 0)
    income = monthly_income + additional_income

    if evidence is not None and "income_tier" in evidence:
        stated = evidence["income_tier"]
        income_tier = IncomeTier(stated) if stated is not None else GENERIC_TIER
        user_class = stated if stated is not None else NOT_CLASSIFIED
    else:
        # Use centralized income classification service (float interface)
        income_tier = classify_income(float(income), region)
        user_class = get_tier_string(income_tier)

    fixed = answers.get("fixed_expenses") or {}
    fixed_total = sum((_money(v) for v in fixed.values()), Decimal("0.00"))

    if fixed_total > income:
        raise ValueError("Fixed expenses exceed income. Cannot generate budget.")

    discretionary = income - fixed_total

    savings_goal = _money(
        (answers.get("goals") or {}).get("savings_goal_amount_per_month") or 0
    )
    # Budget lines the user set themselves (F-11, user_budget_lines): kept
    # exactly; MITA allocates only what is left. Never shrunk to fit, and
    # neither is the savings target — with or without lines of the user's
    # own, a plan whose bills, savings and lines exceed the income is refused
    # (independent review 2026-12-21: 5,200 income, 5,000 of fixed payments
    # and 500 of savings returned savings 200 without a word).
    manual = {
        str(line): _money(amount)
        for line, amount in (answers.get("manual_allocations") or {}).items()
    }
    conflict = check_fits(income, fixed_total, savings_goal, manual)
    if conflict is not None:
        raise PlanDoesNotFit(conflict)
    discretionary -= sum(manual.values(), Decimal("0.00"))
    discretionary -= savings_goal

    # ✅ FIX: Use tier-based budget weights from YAML profiles
    # Get economically optimized weights for user's income tier and location
    tier_weights = get_budget_weights(income_tier, region)

    def weight(name: str, default: float) -> Decimal:
        return Decimal(str(tier_weights.get(name, default)))

    # Map YAML categories to specific spending categories
    # YAML has: housing, food, transport, utilities, healthcare, savings, entertainment, miscellaneous
    # We need: groceries, dining out, transport, entertainment, etc.

    # Calculate base allocations using tier-specific percentages
    base_allocations = {}

    # Food category splits between groceries and dining out
    food_total = weight("food", 0.12) * income
    dining_ratio = Decimal("0.4")  # Default: 40% dining out, 60% groceries
    freq = answers.get("spending_habits") or {}
    dining_freq = freq.get("dining_out_per_month", 0)
    if dining_freq > 0:
        # Adjust ratio based on frequency: high frequency = more dining budget
        dining_ratio = min(
            Decimal("0.6"), Decimal("0.3") + (Decimal(str(dining_freq)) / 30)
        )  # Cap at 60%

    base_allocations["groceries"] = food_total * (1 - dining_ratio)
    base_allocations["dining out"] = food_total * dining_ratio

    # Transport category
    transport_total = weight("transport", 0.15) * income
    base_allocations["transport public"] = transport_total * Decimal(
        "0.7"
    )  # 70% public/regular
    base_allocations["transport gas"] = transport_total * Decimal("0.3")  # 30% gas/car

    # Entertainment
    entertainment_total = weight("entertainment", 0.08) * income
    base_allocations["entertainment events"] = entertainment_total

    # Shopping/Clothing
    misc_total = weight("miscellaneous", 0.05) * income
    base_allocations["clothing"] = misc_total * Decimal("0.6")
    base_allocations["hobbies"] = misc_total * Decimal("0.4")

    # Travel/Vacation (from miscellaneous or entertainment)
    travel_freq = freq.get("travel_per_year", 0)
    if travel_freq > 0:
        # Allocate from entertainment/misc budget
        travel_monthly = min(
            entertainment_total * Decimal("0.3"), misc_total * Decimal("0.5")
        )
        base_allocations["flights"] = travel_monthly

    # Healthcare (if not in fixed expenses)
    healthcare_total = weight("healthcare", 0.06) * income
    base_allocations["insurance medical"] = healthcare_total * Decimal("0.6")
    base_allocations["out of pocket medical"] = healthcare_total * Decimal("0.4")

    # Coffee/Daily treats (SPREAD pattern - daily habit)
    coffee_freq = freq.get("coffee_per_week", 0)
    if coffee_freq > 0:
        # ✅ TIER & LOCATION AWARE: Coffee price varies by income tier and regional cost of living
        # Base coffee prices per tier (per visit, US national average)
        COFFEE_PRICE_BY_TIER = {
            IncomeTier.LOW: Decimal("3.5"),  # Budget coffee (e.g., McDonald's, 7-11)
            IncomeTier.LOWER_MIDDLE: Decimal("4.5"),  # Chain coffee (e.g., Dunkin')
            IncomeTier.MIDDLE: Decimal("5.5"),  # Standard Starbucks latte
            IncomeTier.UPPER_MIDDLE: Decimal("7.0"),  # Premium coffee (specialty)
            IncomeTier.HIGH: Decimal("10.0"),  # Artisan/specialty coffee shops
        }

        # Get base price for user's income tier
        base_coffee_price = COFFEE_PRICE_BY_TIER.get(income_tier, Decimal("5.5"))

        # Adjust for regional cost of living (CA: 1.25x, TX: 0.92x, NY: 1.35x)
        regional_adjustment = Decimal(
            str(profile.get("cost_of_living_adjustment", 1.0))
        )
        coffee_price_per_visit = base_coffee_price * regional_adjustment

        # Calculate monthly budget: (price per visit) × (visits per week) × 4 weeks
        # Cap at 15% of food budget to prevent over-allocation
        coffee_monthly = min(
            coffee_price_per_visit * Decimal(str(coffee_freq)) * 4,
            food_total * Decimal("0.15"),
        )
        base_allocations["coffee"] = coffee_monthly

        # Reduce dining out accordingly
        base_allocations["dining out"] = max(
            Decimal("0.00"), base_allocations["dining out"] - coffee_monthly
        )

    # Evidence for MITA's own lines (2.11): an amount from what the user said,
    # their history or official statistics takes the place of the tier share.
    # Only MITA's lines (ENGINE_BUCKETS), never a line of the user's own.
    # Coffee and flights are among them without a share of their own: only the
    # onboarding answers above give them one, so until 2.13.2 an amount the
    # user described for them was dropped here, from the budget and from what
    # no money was left for alike.
    for bucket, amount in ((evidence or {}).get("line_amounts") or {}).items():
        if bucket in ENGINE_BUCKETS:
            base_allocations[bucket] = amount

    # MITA's own lines that a line of the user's takes the place of.
    for bucket in answers.get("replaced_buckets") or ():
        base_allocations.pop(bucket, None)

    # Each line to the cent BEFORE the fit test (V2 / INV-6): the test and the
    # saved lines use the same figures, so MITA's lines + savings + fixed
    # never exceed the income by a cent (independent review 2026-12-02: the
    # unrounded test let rounded lines go 0.01–0.02 over).
    base_allocations = {k: _money(v) for k, v in base_allocations.items()}
    # Calculate total allocated
    total_allocated = sum(base_allocations.values(), Decimal("0.00"))
    requested = {k: v for k, v in base_allocations.items() if v > 0}

    # ✅ FIX: Only DOWNSCALE if allocations exceed discretionary
    # Don't UPSCALE when discretionary > allocations (happens when no fixed expenses)
    # This preserves tier-based coffee prices instead of inflating them
    ranks = (evidence or {}).get("line_ranks") or {}
    if total_allocated > discretionary and total_allocated > 0:
        if ranks:
            # 2.11: the weakest evidence gives way first — MITA's own tier
            # shares (no rank), then statistics, then the user's history,
            # then what the user said — each group scaled down proportionally
            # only when the money left after the stronger ones is too little.
            base_allocations = _scale_by_rank(base_allocations, ranks, discretionary)
        else:
            # Overspent - scale down proportionally, to the cent: the parts
            # add up to the money left exactly (largest remainder).
            base_allocations = _share_cents(
                {k: v for k, v in sorted(base_allocations.items()) if v > 0},
                discretionary,
            )
    # If total_allocated < discretionary: leave unallocated (user can spend freely)

    # Remove zero or negative allocations.
    # JSON contract stays numeric (floats of 2-dp values) for the mobile app.
    discretionary_breakdown = {
        k: float(_money(v)) for k, v in base_allocations.items() if v > 0
    }

    result = {
        "savings_goal": float(_money(savings_goal)),
        "user_class": user_class,
        "behavior": behavior,
        "total_income": float(_money(income)),
        "fixed_expenses_total": float(_money(fixed_total)),
        "discretionary_total": float(_money(discretionary)),
        "discretionary_breakdown": discretionary_breakdown,
        # The class, or "not_classified" when the caller had no evidence for
        # one (its shares are then GENERIC_TIER's, said nowhere to be a class).
        "income_tier": (
            user_class
            if evidence is not None and "income_tier" in evidence
            else income_tier.value
        ),
        "tier_weights_used": tier_weights,  # Include original tier weights for debugging
    }
    if manual:
        # Only with user lines, so every existing consumer sees the same keys.
        result["manual_allocations"] = {k: float(v) for k, v in manual.items()}
    if evidence is not None:
        # Only for the callers that pass evidence (2.11): what each MITA line
        # asked for before any scaling down to fit the money left.
        result["discretionary_requested"] = {k: str(v) for k, v in requested.items()}
    return result

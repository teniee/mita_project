"""What a month's plan asks of the income on file, and what gives way.

An income can fall and payments can grow after a plan was made, so a plan can
ask for more than there is. The owner's rule (2026-12-23):

* MITA never shows more to spend than the income leaves
  (``budget_forecast_engine.compute_forecast``);
* a payment, the savings and an amount the user set are never lowered by MITA;
* what MITA suggested itself gives way first, and only in a month MITA opens
  by itself (``lower_suggestions``): a saved month is never changed;
* what is still missing is said to the cent (``shortfall_of``): a plan that
  asks for more than the income is never shown as one that works.

Pure: exact ``Decimal`` cents, no clock, no database.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Collection, Dict, Iterable, Mapping, Optional

from app.core.category_priority import is_set_aside
from app.services.core.engine.budget_logic import scale_by_rank
from app.services.core.engine.user_budget_lines import ENGINE_BUCKETS

ZERO = Decimal("0.00")

# On one plan row of a month MITA opened: what it lowered there.
LOWERED_KEY = "_mita_lowered_v1"


def income_on_file(amount: Optional[object], stated: bool) -> Optional[Decimal]:
    """The monthly income a plan is held against, or None when nobody gave
    one: then MITA can neither limit a plan by it nor call one too big.

    ``users.monthly_income`` starts at 0, so a 0 is an income of nothing only
    once somebody has ``stated`` an income: in the app's onboarding, which
    takes no 0 (a 0 there was set later), or in ChatGPT."""
    if amount is None:
        return None
    income = Decimal(str(amount))
    if income > ZERO:
        return income
    return ZERO if stated else None


@dataclass(frozen=True)
class IncomeShortfall:
    """A month's plan that asks for more than the income."""

    income: Decimal
    bills: Decimal  # what the month's payments need, or the plan holds for them
    savings: Decimal  # the savings target and what goals reserve
    own: Decimal  # every other amount the user set
    suggested: Decimal  # MITA's own lines
    # of ``bills``: what the plan holds for payments and none asks for any more
    spare: Decimal = ZERO

    @property
    def asked(self) -> Decimal:
        return self.bills + self.savings + self.own + self.suggested

    @property
    def missing(self) -> Decimal:
        return self.asked - self.income

    @property
    def covered_by_new_plan(self) -> Decimal:
        """What a plan made now covers by itself: it lowers only what MITA
        suggested, and holds for a payment only what it asks."""
        return min(self.missing, self.suggested + self.spare)

    @property
    def for_user_to_decide(self) -> Decimal:
        """What is missing after that. Only the user can find it: in a limit,
        a payment, the savings or the income."""
        return self.missing - self.covered_by_new_plan

    def to_dict(self) -> Dict[str, float]:
        """For the mobile API, whose money is JSON numbers."""
        return {
            "monthly_income": float(self.income),
            "plan_asks_for": float(self.asked),
            "missing": float(self.missing),
            "bills": float(self.bills),
            "savings": float(self.savings),
            "budgets_set_by_user": float(self.own),
            "budgets_suggested_by_mita": float(self.suggested),
            "covered_by_new_plan": float(self.covered_by_new_plan),
            "for_user_to_decide": float(self.for_user_to_decide),
        }


def shortfall_of(
    budgets: Mapping[str, Decimal],
    *,
    bills: Decimal,
    goals: Decimal,
    income: Optional[Decimal],
    spare: Decimal = ZERO,
) -> Optional[IncomeShortfall]:
    """What a month lacks, or None when the income covers it or is unknown.
    ``budgets``: every amount of the plan that is no payment, by line."""
    if income is None:
        return None
    savings, own, suggested = goals, ZERO, ZERO
    for line, amount in budgets.items():
        if is_set_aside(line):
            savings += amount
        elif line in ENGINE_BUCKETS:
            suggested += amount
        else:
            own += amount
    found = IncomeShortfall(income, bills, savings, own, suggested, spare)
    return found if found.missing > ZERO else None


def lower_suggestions(
    amounts: Mapping[str, Decimal],
    room: Decimal,
    *,
    counted: Collection[str] = (),
    due: Optional[Mapping[str, Decimal]] = None,
) -> Dict[str, Decimal]:
    """``amounts`` (a whole month: payments, savings, every budget) with
    MITA's own lines lowered until the month fits into ``room``; one that
    fits is returned as it is.

    Only MITA's lines are lowered, down to 0 and no further than needed; when
    that is not enough, the month stays over by exactly the rest. Two of them
    are not all MITA's: a line that costs what the user's own price and days
    come to (``counted``) gives way last, as in a reviewed budget; what a
    saved payment asks of a line (``due``) is a payment, and stays."""
    due = due or {}
    may_give = {
        line: amount - due.get(line, ZERO)
        for line, amount in amounts.items()
        if line in ENGINE_BUCKETS and amount > due.get(line, ZERO)
    }
    over = sum(amounts.values(), ZERO) - room
    if over <= ZERO or not may_give:
        return dict(amounts)
    kept = scale_by_rank(
        may_give,
        {line: 1 for line in may_give if line in counted},
        max(ZERO, sum(may_give.values(), ZERO) - over),
    )
    return {
        line: kept[line] + due.get(line, ZERO) if line in kept else amount
        for line, amount in amounts.items()
    }


@dataclass(frozen=True)
class Lowered:
    """One line MITA lowered when it opened a month."""

    before: Decimal
    after: Decimal
    # on how many days the line is laid out, when it says so itself (a month
    # of the app's own layout): a few cents left cover fewer days, 0 none
    days: Optional[int] = None


def lowered_json(lowered: Mapping[str, Lowered]) -> Dict[str, Dict[str, object]]:
    found: Dict[str, Dict[str, object]] = {}
    for line, x in sorted(lowered.items()):
        found[line] = {"before": format(x.before, "f"), "after": format(x.after, "f")}
        if x.days is not None:
            found[line]["days"] = x.days
    return found


def lowered_of(rows: Iterable) -> Dict[str, Lowered]:
    """``{line: Lowered}`` of a month's plan rows; {} for a month the user
    saved, one that had room, or a malformed stamp."""
    for row in rows:
        metadata = row.plan_json if isinstance(row.plan_json, dict) else {}
        raw = metadata.get(LOWERED_KEY)
        if not isinstance(raw, dict):
            continue
        try:
            return {
                str(line): Lowered(
                    Decimal(x["before"]), Decimal(x["after"]), x.get("days")
                )
                for line, x in raw.items()
            }
        except (AttributeError, InvalidOperation, KeyError, TypeError):
            return {}
    return {}


def still_lowered(
    amounts: Mapping[str, Decimal], lowered: Mapping[str, Lowered]
) -> Dict[str, Lowered]:
    """The lines that still hold what MITA lowered them to (a line lowered to
    0 has no rows). The next month starts from what they asked for: one month
    short of income never shrinks a budget for good."""
    return {
        line: x for line, x in lowered.items() if amounts.get(line, ZERO) == x.after
    }

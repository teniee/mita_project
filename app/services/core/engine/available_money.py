"""What a person can still spend on each budget: one amount, and why.

A budget's own rest (its limit minus what was spent on it) is money to spend
only as far as the month still has it (``ForecastResult.left_to_spend``): an
easel that cost more than its budget, a tire nobody planned, a bill that grew
and an income that covers less are all paid out of the same month. So every
everyday budget has ONE amount that can still be spent (``available``). What it
lacks of its own rest is not a second amount beside it: it is an
``adjustment`` with a cause, said once for the month (``Cause``).

    limit - spent + adjustment = available                    every budget
    the budgets' own rests - what the month has = the causes  the month

``share_out`` is the one rule for who gives how much: when the budgets hold
more than the month has, each keeps its part in proportion to its own rest, to
the cent. The suggestions and the periods follow it (``spending_rhythm.cap``),
so no surface has a figure of its own. MITA's automatic redistribution may
have moved money between its own lines before that (``planned`` is what a line
holds now, ``limit`` what the budget said): to the person both are the same
thing, one adjustment.

Before 2.14.0 a budget had two amounts, its own rest and its part, and each
surface chose one: Groceries were 18.70 in one place and 18.42 in another, and
an average made from the first went above what the month had.

Pure: exact ``Decimal`` cents, no clock, no database.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

ZERO = Decimal("0.00")

# Why the budgets have less to spend than their own amounts.
OVER_BUDGET = "over_budget"  # a budget was overspent
NO_BUDGET = "no_budget"  # spending the budget has no line for
BILLS = "bills"  # payments need more than the plan holds for them
# MITA's redistribution moved it to a line that also holds a payment (months
# laid out before a payment had a line of its own)
MOVED = "moved"
SAVINGS = "savings"  # more was put aside than the plan said
INCOME = "income"  # the plan holds money the income does not cover
CAUSES = (OVER_BUDGET, NO_BUDGET, BILLS, MOVED, SAVINGS, INCOME)


def allocate_cents(total: Decimal, weights: Sequence[Decimal]) -> List[Decimal]:
    """``total`` shared in proportion to ``weights`` to the cent (largest
    remainder, ties to the earlier weight); the parts add up to ``total``."""
    cents = int((total * 100).quantize(Decimal("1"), ROUND_HALF_UP))
    whole = sum(weights, ZERO)
    if whole <= ZERO:
        return [ZERO for _ in weights]
    exact = [Decimal(cents) * w / whole for w in weights]
    floors = [int(e.to_integral_value(ROUND_FLOOR)) for e in exact]
    rest = cents - sum(floors)
    order = sorted(range(len(weights)), key=lambda i: (-(exact[i] - floors[i]), i))
    for i in order[:rest]:
        floors[i] += 1
    return [Decimal(c) / 100 for c in floors]


def share_out(rests: Sequence[Decimal], limit: Optional[Decimal]) -> List[Decimal]:
    """What each budget can still spend of its own rest: all of it while the
    month (``limit``) has it, else its part of what the month has. ``None``:
    nobody knows what the month has, so nothing is lowered."""
    if limit is None or sum(rests, ZERO) <= max(ZERO, limit):
        return list(rests)
    return allocate_cents(max(ZERO, limit), rests)


@dataclass(frozen=True)
class Budget:
    """One line of the month that is neither a bill nor money set aside."""

    line: str
    limit: Decimal  # what the budget said; 0 for spending it has no line for
    planned: Decimal  # what the line holds now, with what MITA moved
    spent: Decimal
    budgeted: bool = True  # False: spending the budget has no line for

    @property
    def rest(self) -> Decimal:
        """What the line itself still holds, never below 0."""
        return max(ZERO, self.planned - self.spent) if self.budgeted else ZERO


@dataclass(frozen=True)
class LineMoney:
    line: str
    limit: Decimal
    spent: Decimal
    available: Decimal

    @property
    def adjustment(self) -> Decimal:
        """What other spending, the bills and the income took from this budget
        (below 0), or what other budgets cover for it (above 0)."""
        return self.available - (self.limit - self.spent)

    @property
    def over(self) -> Decimal:
        """Spent beyond the budget's own limit."""
        return max(ZERO, self.spent - self.limit)


@dataclass(frozen=True)
class Cause:
    """One reason the budgets have less, and how much of it. Below 0: payments
    or savings that needed less than planned, which covers a part of the rest."""

    code: str
    amount: Decimal
    # the budgets, the payments or the spending with no budget behind it, the
    # largest first
    lines: Tuple[Tuple[str, Decimal], ...] = ()


@dataclass(frozen=True)
class MonthMoney:
    """Every everyday line of a month that has not ended."""

    # what the month has left to spend; below 0 when the bills, the savings and
    # what was spent need more than there is. None: not known
    left: Optional[Decimal]
    lines: Mapping[str, LineMoney] = field(default_factory=dict)
    causes: Tuple[Cause, ...] = ()
    names: Mapping[str, str] = field(default_factory=dict)  # of the payments

    @property
    def available(self) -> Decimal:
        return sum((x.available for x in self.lines.values()), ZERO)

    @property
    def used_elsewhere(self) -> Decimal:
        """How much less the budgets can spend than their own amounts."""
        return sum(
            (max(ZERO, x.limit - x.spent) - x.available for x in self.lines.values()),
            ZERO,
        )

    @property
    def missing(self) -> Decimal:
        """What no budget can cover any more: the month is over by it."""
        return max(ZERO, -self.left) if self.left is not None else ZERO

    @property
    def in_no_budget(self) -> Decimal:
        """Left to spend, and on no budget: a bill that needed less than the
        plan held for it, or one paid out of the month before."""
        if self.left is None:
            return ZERO
        return max(ZERO, self.left - self.available)


def month_money(
    budgets: Iterable[Budget],
    left: Optional[Decimal],
    *,
    bills: Optional[Mapping[str, Decimal]] = None,
    moved: Optional[Mapping[str, Decimal]] = None,
    savings: Decimal = ZERO,
    income: Decimal = ZERO,
    names: Optional[Mapping[str, str]] = None,
) -> MonthMoney:
    """The one amount of every everyday budget, and why it is less than its own
    rest when it is. ``left``: what the month has left to spend. ``bills`` (by
    payment), ``savings`` and ``income``: how much more than planned each of
    them needs, below 0 for less. ``moved``: what MITA moved to a line that
    also holds a payment, which did not need it."""
    budgets = list(budgets)
    shares = share_out([b.rest for b in budgets], left)
    lines: Dict[str, LineMoney] = {
        b.line: LineMoney(b.line, b.limit, b.spent, share)
        for b, share in zip(budgets, shares)
    }
    over = [(b.line, b.spent - b.limit) for b in budgets if b.spent > b.limit]
    known = {b.line for b in budgets if b.budgeted}

    def because(code: str, amounts: Iterable[Tuple[str, Decimal]]) -> Cause:
        found = sorted(amounts, key=lambda item: (-abs(item[1]), item[0]))
        return Cause(code, sum((a for _, a in found), ZERO), tuple(found))

    asked = list((bills or {}).items())
    causes = [
        because(OVER_BUDGET, (x for x in over if x[0] in known)),
        because(NO_BUDGET, (x for x in over if x[0] not in known)),
        because(BILLS, (x for x in asked if x[1] > ZERO)),
        because(MOVED, (moved or {}).items()),
        Cause(SAVINGS, max(ZERO, savings)),
        Cause(INCOME, income),
        because(BILLS, (x for x in asked if x[1] < ZERO)),
        Cause(SAVINGS, min(ZERO, savings)),
    ]
    month = MonthMoney(left, lines, names=dict(names or {}))
    if month.used_elsewhere <= ZERO and month.missing <= ZERO:
        return month  # nobody has less: there is nothing to explain
    return replace(month, causes=tuple(c for c in causes if c.amount != ZERO))


__all__ = [
    "BILLS",
    "Budget",
    "CAUSES",
    "Cause",
    "INCOME",
    "LineMoney",
    "MOVED",
    "MonthMoney",
    "NO_BUDGET",
    "OVER_BUDGET",
    "SAVINGS",
    "allocate_cents",
    "month_money",
    "share_out",
]

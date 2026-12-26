"""Pure projections. Never infer repeatability from a merchant or a category."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Optional

ZERO = Decimal("0.00")
CENT = Decimal("0.01")


@dataclass(frozen=True)
class Outflow:
    day: date
    line: str
    amount: Decimal
    # True = expressly one-off, False = expressly repeating, None = unknown.
    one_off: Optional[bool] = None
    payment: bool = False


@dataclass(frozen=True)
class Purchase:
    day: date
    line: str
    price: Decimal
    outstanding: Decimal
    funded: Decimal
    once: bool = False


@dataclass(frozen=True)
class Evidence:
    start: date
    today: date
    expenses: tuple[Outflow, ...]
    purchases: tuple[Purchase, ...]
    scheduled: frozenset[str]
    uncertain_currency: bool = False


@dataclass(frozen=True)
class Projection:
    observed_days: int
    daily: Decimal
    scheduled: Decimal
    future: Decimal
    uncertain: Decimal
    scenario_balance: Decimal
    insufficient: bool
    repeating: frozenset[str]
    causes: tuple[str, ...]


def project(data: Evidence, left: Decimal, remaining: int) -> Projection:
    days = max(0, (data.today - data.start).days + 1)
    routine = defaultdict(lambda: ZERO)
    unclassified = ZERO
    for item in data.expenses:
        if not (data.start <= item.day <= data.today):
            continue
        if item.payment or item.line in data.scheduled or item.one_off is True:
            continue
        if item.one_off is False:
            routine[item.line] += item.amount
        else:
            unclassified += item.amount
    # Every category has the same observation window, including zero days.
    # Multiply before division to avoid accumulating rounded daily amounts.
    total = sum(routine.values(), ZERO)
    scheduled = sum((p.outstanding for p in data.purchases), ZERO)

    def cents(v):
        return v.quantize(CENT, ROUND_HALF_UP)

    future = cents(scheduled + total * remaining / max(1, days))
    scenario = cents(
        left - scheduled - (total + unclassified) * remaining / max(1, days)
    )
    causes = []
    if remaining:
        if days <= 3:
            causes.append("short_observation")
        if unclassified:
            causes.append("confirm_repeat")
        if not routine and not data.scheduled:
            causes.append("no_routine_history")
    if data.uncertain_currency:
        causes.append("currency_changed")
    return Projection(
        days,
        cents(total / max(1, days)),
        scheduled,
        future,
        unclassified,
        scenario,
        bool(causes),
        frozenset(routine),
        tuple(causes),
    )


def outstanding_purchases(
    orders: Iterable[tuple[date, str, Decimal, Decimal, bool]],
    expenses: Iterable[Outflow],
    today: date,
) -> tuple[Purchase, ...]:
    """A dated price is distinct from its coverage. Do not invent missed habits.

    Settle against the same date first. On a single one-time order a late or
    partial payment still belongs to that order. Never carry skipped coffee
    forward or let an extra purchase silently pay for a future habit.
    """
    by_day = defaultdict(lambda: ZERO)
    by_line = defaultdict(lambda: ZERO)
    for txn in expenses:
        if not txn.payment:
            by_day[txn.day, txn.line] += txn.amount
            by_line[txn.line] += txn.amount
    result = []
    for day, line, price, coverage, once in sorted(orders):
        if not once and day < today:
            continue
        paid = min(price, by_line[line] if once else by_day[day, line])
        if once:
            by_line[line] -= paid
        if price > paid:
            result.append(
                Purchase(
                    day,
                    line,
                    price,
                    price - paid,
                    max(ZERO, min(coverage, price) - paid),
                    once,
                )
            )
    return tuple(result)

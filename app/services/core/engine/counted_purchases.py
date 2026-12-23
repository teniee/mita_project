"""What a line's monthly amount is: the user's limit, or what its purchases cost.

"A $5 coffee every working day" is 23 purchases in December 2026, 21 in
January 2027 and 20 in February. Until 2.13.2 the month MITA opens by itself
copied December's $115.00 for ever, while the budget reviewed in ChatGPT
counted the month's own days (owner brief 2026-12-23). An amount is one of:

* **purchases** — the user gave a price and days: the amount is the price x
  the month's own purchases, counted again for every new month. MITA's own
  lines the user described with a price always are; a line of the user's own
  is when they said so;
* **monthly_limit** — the user's amount for every month, whatever the days
  add up to;
* **not_said** — the amount is what that month's purchases cost and may as
  well be a limit. MITA picks neither: the amount stays, and ChatGPT asks.

The answer is kept with the month's plan rows (``AMOUNT_KEY``), so it belongs
to that plan: a saved month is never counted again, only a new one is.

Pure: exact ``Decimal`` cents, no clock, no database.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Dict, Iterable, Mapping, Optional, Tuple

from app.services.core.engine.budget_logic import share_cents
from app.services.core.engine.spending_schedule import (
    KIND_PLANNED,
    SpendingPattern,
    purchase_dates,
)
from app.services.core.engine.user_budget_lines import is_user_line

ZERO = Decimal("0.00")
CENT = Decimal("0.01")

# Stamped in the ``plan_json`` of a line's plan rows.
AMOUNT_KEY = "_mita_amount_v1"
IS_PURCHASES = "purchases"
IS_LIMIT = "monthly_limit"
IS_NOT_SAID = "not_said"
MEANINGS = (IS_PURCHASES, IS_LIMIT, IS_NOT_SAID)

YearMonth = Tuple[int, int]


@dataclass(frozen=True)
class AmountMark:
    """What a plan says a line's amount is."""

    meaning: str
    # purchases: the amount MITA put on the line. A line that holds another
    # one was changed since, and is no longer MITA's count.
    counted: Optional[Decimal] = None

    def json(self) -> Dict[str, str]:
        out = {"is": self.meaning}
        if self.counted is not None:
            out["counted"] = format(self.counted, "f")
        return out


def counted_mark(amount: Decimal) -> AmountMark:
    return AmountMark(IS_PURCHASES, Decimal(amount).quantize(CENT, ROUND_HALF_UP))


def amount_marks_of(rows: Iterable) -> Dict[str, AmountMark]:
    """``{line: AmountMark}`` stamped on a month's plan rows; a malformed
    stamp says nothing."""
    found: Dict[str, AmountMark] = {}
    for row in rows:
        metadata = row.plan_json if isinstance(row.plan_json, dict) else {}
        raw = metadata.get(AMOUNT_KEY)
        if not isinstance(raw, dict) or not row.category:
            continue
        meaning, counted = raw.get("is"), None
        if meaning not in MEANINGS:
            continue
        if meaning == IS_PURCHASES:
            try:
                counted = Decimal(str(raw.get("counted")))
            except InvalidOperation:
                continue
        found[row.category] = AmountMark(meaning, counted)
    return found


@dataclass(frozen=True)
class MonthCost:
    """The purchases of one month at the price the user gave."""

    purchases: int
    price: Decimal

    @property
    def amount(self) -> Decimal:
        return (self.price * self.purchases).quantize(CENT, ROUND_HALF_UP)


def has_price_and_days(pattern: Optional[SpendingPattern]) -> bool:
    """What it takes to count: when the purchases are, and what one costs."""
    return (
        pattern is not None
        and pattern.kind == KIND_PLANNED
        and pattern.typical_amount is not None
    )


def cost_of(
    pattern: Optional[SpendingPattern], year: int, month: int
) -> Optional[MonthCost]:
    """What the month's own purchases cost; None without a price and days, or
    without a purchase in the month (every two weeks from a later date)."""
    if pattern is None or not has_price_and_days(pattern):
        return None
    dates = purchase_dates(pattern, year, month)
    price = pattern.typical_amount
    return MonthCost(len(dates), price) if dates and price is not None else None


def another_cost(
    pattern: Optional[SpendingPattern], year: int, month: int
) -> Optional[Tuple[YearMonth, MonthCost]]:
    """The next month whose purchases cost something else, within a year. None
    when every month costs the same — four times a month, on the 15th: a limit
    and a price are the same money, so there is nothing to ask."""
    here = cost_of(pattern, year, month)
    if here is None:
        return None
    for ahead in range(1, 13):
        index = year * 12 + (month - 1) + ahead
        there = index // 12, index % 12 + 1
        cost = cost_of(pattern, *there)
        if cost is not None and cost.purchases != here.purchases:
            return there, cost
    return None


def meaning_of(
    mark: Optional[AmountMark],
    amount: Decimal,
    pattern: Optional[SpendingPattern],
    year: int,
    month: int,
) -> Optional[str]:
    """What ``amount`` is in a plan of ``(year, month)``: what the plan says,
    else what the figures leave open. None: the user's amount, and nothing
    about it is in doubt."""
    if mark is not None:
        if mark.meaning == IS_PURCHASES and mark.counted != amount:
            return IS_NOT_SAID
        return mark.meaning
    cost = cost_of(pattern, year, month)
    if cost is None or cost.amount != amount:
        return None
    return IS_NOT_SAID if another_cost(pattern, year, month) is not None else None


def count_again(
    carried: Mapping[str, Decimal],
    patterns: Mapping[str, SpendingPattern],
    marks: Mapping[str, AmountMark],
    template: YearMonth,
    target: YearMonth,
    money: Optional[Decimal],
) -> Tuple[Dict[str, Decimal], Dict[str, AmountMark]]:
    """The spending lines of a month MITA opens by itself, from the lines of
    the month before: ``({line: amount}, {line: AmountMark})``.

    Nobody reviews such a month, so it stays inside what they did review:

    * only what was MITA's count is counted again: a line of MITA's own with a
      price and days, and a line of the user's own they said it for — neither
      when somebody changed its amount since;
    * a limit, an amount nobody explained and every line without a price stay
      to the cent, and no line appears or goes;
    * fewer purchases free money (it stays unassigned); more take only money
      no line, bill or saving has — the user's own lines first. ``money``: what
      the income leaves for these lines after bills and savings; None when the
      income is not known, and then no line grows.
    """
    amounts = {line: Decimal(amount) for line, amount in carried.items()}
    found: Dict[str, AmountMark] = {}
    wanted: Dict[str, Decimal] = {}
    for line, amount in amounts.items():
        mark, pattern = marks.get(line), patterns.get(line)
        if is_user_line(line):
            meaning = meaning_of(mark, amount, pattern, *template)
        elif mark is not None and mark.counted != amount:
            found[line] = mark  # changed since MITA counted it: carried as it is
            continue
        else:
            meaning = IS_PURCHASES if has_price_and_days(pattern) else None
        if meaning == IS_PURCHASES and has_price_and_days(pattern):
            cost = cost_of(pattern, *target)
            # no purchase in the month: the line waits with the money it has
            wanted[line] = cost.amount if cost is not None else amount
        elif meaning in (IS_LIMIT, IS_NOT_SAID):
            found[line] = AmountMark(meaning)
    more = {
        line: amount - amounts[line]
        for line, amount in wanted.items()
        if amount > amounts[line]
    }
    for line, amount in wanted.items():
        amounts[line] = min(amount, amounts[line])
    free = ZERO if money is None else money - sum(amounts.values(), ZERO)
    for users in (True, False):
        group = {k: v for k, v in sorted(more.items()) if is_user_line(k) is users}
        if not group or free <= ZERO:
            continue
        given = group
        if sum(group.values(), ZERO) > free:
            given = share_cents(group, free)
        for line, amount in given.items():
            amounts[line] += amount
            free -= amount
    found.update({line: counted_mark(amounts[line]) for line in wanted})
    return amounts, found

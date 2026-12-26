"""What the amount of a line of the user's own is (2.13.2, owner brief 2026-12-23).

"Matcha, $5 every working day" is $115.00 in December 2026 and $105.00 in
January 2027. "Matcha, $115 a month" is $115.00 in both. When the user gave a
price, days and an amount that is exactly what December's purchases cost,
nobody can tell which they meant: the amount stays, and ChatGPT asks once.

The rule and its words for the reviewed budget; the month MITA opens by itself
keeps the same one (``counted_purchases.count_again``). An answer is saved
with the month's plan and carried on with the line, so it is asked for once.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Collection, Dict, List, Mapping, Optional, Sequence, Tuple

from app.mcp.categories import label
from app.mcp.errors import ValidationError
from app.mcp.today_words import say_day, say_money
from app.services.core.engine.counted_purchases import (
    IS_LIMIT,
    IS_NOT_SAID,
    IS_PURCHASES,
    AmountMark,
    MonthCost,
    YearMonth,
    another_cost,
    cost_of,
    counted_mark,
    has_price_and_days,
    meaning_of,
)
from app.services.core.engine.spending_schedule import SpendingPattern

# What the user can answer; ``IS_NOT_SAID`` is MITA's doubt, never an answer.
ANSWERS = (IS_LIMIT, IS_PURCHASES)

COUNT_INSTEAD = (
    " It stays as the user set it; to count each month's purchases instead, "
    "send amount_is purchases (budget_lines)."
)


@dataclass(frozen=True)
class Known:
    """A line as an earlier plan has it: this month's saved plan, or the month
    the line continues from."""

    amount: Decimal
    meaning: Optional[str]
    # its price and days were known then: an amount that is not what its
    # purchases cost is the user's limit, and no later month brings a doubt
    compared: bool = False


@dataclass(frozen=True)
class OwnAmount:
    """One line of the user's own in the month's budget."""

    amount: Decimal
    # IS_PURCHASES | IS_LIMIT (the user's words) | IS_NOT_SAID | None: the
    # user's amount, with nothing in doubt about it
    meaning: Optional[str] = None
    cost: Optional[MonthCost] = None  # what the month's own purchases cost
    another: Optional[Tuple[YearMonth, MonthCost]] = None  # a month that differs

    @property
    def mark(self) -> Optional[AmountMark]:
        """What the plan's rows keep of it."""
        if self.meaning is None:
            return None
        if self.meaning == IS_PURCHASES:
            return counted_mark(self.amount)
        return AmountMark(self.meaning)

    @property
    def purchases(self) -> Optional[MonthCost]:
        """What its amount rests on, when it is what the purchases cost."""
        counted = self.meaning == IS_PURCHASES and self.cost is not None
        return self.cost if counted else None


def known_lines(
    amounts: Mapping[str, Decimal],
    marks: Mapping[str, AmountMark],
    patterns: Mapping[str, SpendingPattern],
    year: int,
    month: int,
) -> Dict[str, Known]:
    """``amounts``: the user's own lines of an earlier plan of ``(year,
    month)``; ``patterns``: what they had said about each until now."""
    return {
        line: Known(
            amount,
            meaning_of(marks.get(line), amount, patterns.get(line), year, month),
            has_price_and_days(patterns.get(line)),
        )
        for line, amount in amounts.items()
    }


def settle(
    lines: Collection[str],
    given: Mapping[str, Decimal],
    said: Mapping[str, str],
    known: Mapping[str, Known],
    patterns: Mapping[str, SpendingPattern],
    once: Collection[str],
    year: int,
    month: int,
    currency: str,
) -> Dict[str, OwnAmount]:
    """Every line of the user's own with its amount in the month.

    ``given``: the amounts this request sends; ``said``: its answers
    (``ANSWERS``); ``once``: the lines for this month only — no month follows,
    so there is nothing to ask about them. Refuses what cannot be counted or
    contradicts itself: MITA chooses neither figure."""
    found: Dict[str, OwnAmount] = {}
    for line in sorted(lines):
        pattern = patterns.get(line)
        cost = cost_of(pattern, year, month)
        was, sent = known.get(line), given.get(line)
        meaning = said.get(line)
        if meaning == IS_PURCHASES:
            amount = _counted(line, sent, pattern, cost, year, month, currency)
        elif sent is None and was is None:
            raise ValidationError(
                (
                    f"{label(line)} is for this month only and has no amount yet. "
                    "Ask the user how much it is (MITA never makes one up), then "
                    "preview again with that amount, only_this_month and its day."
                    if line in once
                    else f"{label(line)} needs its monthly amount: send amount as "
                    "the user said it. If they gave the price of one purchase and "
                    "its days instead, send amount_is purchases, and MITA counts "
                    "the month."
                ),
                details={"reason": "amount_missing", "line": line},
            )
        else:
            if sent is None and meaning == IS_LIMIT:
                _one_limit(line, was, cost, year, month, currency)
            amount = sent if sent is not None else was.amount
            if meaning is None:
                amount, meaning = _goes_on(
                    amount, sent, was, pattern, cost, year, month
                )
        if meaning == IS_NOT_SAID and line in once:
            meaning = None
        found[line] = OwnAmount(
            amount, meaning, cost, another_cost(pattern, year, month)
        )
    return found


def _goes_on(
    amount: Decimal,
    sent: Optional[Decimal],
    was: Optional[Known],
    pattern: Optional[SpendingPattern],
    cost: Optional[MonthCost],
    year: int,
    month: int,
) -> Tuple[Decimal, Optional[str]]:
    """A line nobody said anything new about: what its amount is, by the
    plan it comes from. An amount that is only repeated is no new word."""
    meaning = was.meaning if was is not None else None
    if meaning == IS_LIMIT:
        return amount, meaning
    if not has_price_and_days(pattern):
        return amount, None  # an amount a month, with nothing to count
    if meaning == IS_PURCHASES:
        now = cost.amount if cost is not None else was.amount
        if sent is None or sent == now:
            return now, meaning
        return amount, IS_NOT_SAID
    repeated = was is not None and amount == was.amount
    if not (repeated and (meaning == IS_NOT_SAID or was.compared)):
        meaning = meaning_of(None, amount, pattern, year, month)
    if cost is not None and amount == cost.amount:
        if another_cost(pattern, year, month) is None:
            return amount, None  # every month costs this: nothing to choose
    return amount, meaning


def _one_limit(
    line: str,
    was: Known,
    cost: Optional[MonthCost],
    year: int,
    month: int,
    currency: str,
) -> None:
    """ "Make it a limit", said of a line that counted its purchases and costs
    something else now: which of the two amounts is not MITA's to pick."""
    if was.meaning != IS_PURCHASES or cost is None or cost.amount == was.amount:
        return
    raise ValidationError(
        f"{label(line)} counted its purchases: {say_money(was.amount, currency)} in "
        f"the plan it comes from, and {_cost_words(cost, currency)} in "
        f"{date(year, month, 1):%B} make {say_money(cost.amount, currency)}. Ask "
        "which amount is the limit for every month and send it (amount, with "
        "amount_is monthly_limit).",
        details={"reason": "limit_amount_missing", "line": line},
    )


def _counted(
    line: str,
    sent: Optional[Decimal],
    pattern: Optional[SpendingPattern],
    cost: Optional[MonthCost],
    year: int,
    month: int,
    currency: str,
) -> Decimal:
    """What the month's purchases cost, or the one thing that is missing."""
    name, when = label(line), f"{date(year, month, 1):%B}"
    if pattern is None or not has_price_and_days(pattern):
        raise ValidationError(
            f"{name}: to count its purchases MITA needs their days and the price "
            "of one. Ask the user for what is missing and send it with this "
            "preview (spending_patterns: kind planned, its days, typical_amount), "
            "or send the monthly amount they set (amount).",
            details={"reason": "price_and_days_missing", "line": line},
        )
    if cost is None:
        after = pattern.anchor_date
        raise ValidationError(
            f"{name}: no purchase falls in {when}, so there is nothing to count: "
            "the next one the user gave is "
            + (say_day(after) if after is not None else "after it")
            + ". Leave the line out of this month, or ask whether they want to "
            "set an amount aside for it now (amount).",
            details={"reason": "no_purchase_this_month", "line": line},
        )
    if sent is not None and sent != cost.amount:
        raise ValidationError(
            f"{name}: {_cost_words(cost, currency)} in {when} make "
            f"{say_money(cost.amount, currency)}, not {say_money(sent, currency)}. "
            "Ask the user which is right: what the purchases cost (amount_is "
            "purchases, without an amount) or a limit of "
            f"{say_money(sent, currency)} a month (amount_is monthly_limit).",
            details={"reason": "amount_is_not_the_purchases", "line": line},
        )
    return cost.amount


def _cost_words(cost: MonthCost, currency: str) -> str:
    return (
        f"{cost.purchases} purchase{'' if cost.purchases == 1 else 's'} at "
        f"{say_money(cost.price, currency)}"
    )


def counted_words(amounts: Mapping[str, OwnAmount], currency: str) -> str:
    """The lines that are this month's purchases, for a month they do not fit
    in: the user never set those figures themselves. "" without any."""
    counted = [
        f"{label(line)} {say_money(own.amount, currency)} "
        f"({_cost_words(own.purchases, currency)})"
        for line, own in sorted(amounts.items())
        if own.purchases is not None
    ]
    return f" Counted for this month: {', '.join(counted)}." if counted else ""


def question(
    lines: Sequence[Tuple[str, OwnAmount]], year: int, month: int, currency: str
) -> Optional[str]:
    """The one question about the lines whose amount can be either."""
    if not lines:
        return None
    when = f"{date(year, month, 1):%B}"
    facts: List[str] = []
    for line, own in lines:
        amount = say_money(own.amount, currency)
        fact = f"{label(line)} {amount}"
        if own.cost is not None and own.cost.amount == own.amount:
            fact += f" is what {_cost_words(own.cost, currency)} cost in {when}"
            if own.another is not None:
                (y, m), there = own.another
                fact += (
                    f" ({date(y, m, 1):%B} has {there.purchases}, "
                    f"{say_money(there.amount, currency)})"
                )
        elif own.cost is not None:
            fact += (
                f" stays, while {_cost_words(own.cost, currency)} in {when} cost "
                f"{say_money(own.cost.amount, currency)}"
            )
        facts.append(fact)
    one = len(facts) == 1
    return (
        "; ".join(facts)
        + f". Ask once: is {'it' if one else 'each'} the user's limit for every "
        "month, or should MITA count each month's own purchases? Preview again "
        "with the answer (budget_lines amount_is monthly_limit or purchases); "
        f"until they say, the amount{' stays' if one else 's stay'}."
    )

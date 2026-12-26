"""What the user described that a budget does not hold (2.13.2).

Nothing the user says they buy may leave their budget without a word (owner
brief 2026-12-23). A described line is in the reviewed plan, or among what no
money was left for (``ProfileAllocation.requested``), or here: named with the
one thing MITA needs to know. MITA invents no price, and a line of the user's
own gets its monthly amount only from them — MITA works out what their days
and price add up to and asks.

One rule and one wording for the preview, the notes after a save,
``save_spending_patterns`` and ``get_setup_status``. Nothing here is stored
and nothing here is part of a draft's digest.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Collection, Dict, Mapping, Optional, Sequence, Tuple

from sqlalchemy.orm import Session

from app.mcp.categories import EXPENSE_LABELS, label
from app.mcp.queries import budget_lines
from app.mcp.queries.periods import UserContext
from app.mcp.queries.same_spending import payments_called, saved_payments
from app.mcp.today_words import say_day, say_money
from app.services.core.engine.counted_purchases import another_cost
from app.services.core.engine.spending_schedule import (
    DATES,
    KIND_NOT_APPLICABLE,
    KIND_PLANNED,
    MONTHLY,
    SpendingPattern,
    describe,
    purchase_dates,
    say_dates,
)
from app.services.core.engine.user_budget_lines import is_user_line
from app.services.obligation_lines import is_bill_key
from app.services.spending_patterns import Statement

# Why a described line has no money in the month's budget.
NO_AMOUNT = "no_amount"  # one of MITA's lines it has no figure of its own for
OWN_LINE_WITHOUT_AMOUNT = "own_line_without_amount"
NO_PURCHASE_THIS_MONTH = "no_purchase_this_month"

CATEGORY_NAMES = frozenset(name.casefold() for name in EXPENSE_LABELS.values())

THEN_AMOUNT = " Then preview the month with the answer (budget_lines)."
THEN_ONCE = (
    " Then preview the month with the answer (budget_lines: the amount, and "
    "only_this_month true when it is for this month alone)."
)
THEN_WHICH = (
    " Then preview the month with the answer in budget_lines: amount_is purchases, "
    "or their amount with amount_is monthly_limit."
)


@dataclass(frozen=True)
class DescribedLine:
    line: str
    pattern: SpendingPattern
    month: date  # its first day
    purchases: int  # what the pattern gives in the month; 0 without days

    @property
    def reason(self) -> str:
        if self.pattern.kind == KIND_PLANNED and not self.purchases:
            return NO_PURCHASE_THIS_MONTH
        return OWN_LINE_WITHOUT_AMOUNT if is_user_line(self.line) else NO_AMOUNT

    @property
    def proposed_amount(self) -> Optional[Decimal]:
        """What the days and the price the user gave add up to this month:
        theirs to confirm, never added to the budget by MITA."""
        price = self.pattern.typical_amount
        return price * self.purchases if price is not None and self.purchases else None

    def question(self, currency: str) -> str:
        """What to say and ask, once."""
        name, month = label(self.line), f"{self.month:%B}"
        if self.reason == NO_PURCHASE_THIS_MONTH:
            after = self.pattern.anchor_date
            return (
                f"{name}: the next purchase the user gave is "
                + (say_day(after) if after is not None else "after this month")
                + f", so no money is budgeted for it in {month}. Ask only whether "
                f"they want to set some aside in {month} (budget_lines)."
            )
        planned = self.pattern.kind == KIND_PLANNED
        said = f"{name} ({describe(self.pattern)})" if planned else name
        total = self.proposed_amount
        if is_user_line(self.line) and self.pattern.frequency in (MONTHLY, DATES):
            return self._question_about_a_day(name, month, total, currency)
        if not is_user_line(self.line):
            one = (
                "the purchase"
                if self.purchases == 1
                else f"one of the {self.purchases} purchases"
            )
            return (
                f"{said} is not budgeted: the user gave no "
                + ("price" if planned else "monthly amount")
                + " for it, and MITA invents none. Ask once: about how much "
                + (f"is {one} in {month}?" if planned else "a month?")
                + " Then preview the month with the answer ("
                + (
                    "spending_patterns typical_amount"
                    if planned
                    else f"budget_lines, replaces ['{self.line}']"
                )
                + ")."
            )
        lead = f"{said} is not budgeted: a line of the user's own needs its amount. "
        if total is None:
            ask = "Ask once: about how much a month?"
        else:
            price = say_money(self.pattern.typical_amount, currency)
            total = say_money(total, currency)
            buys = (
                f"1 purchase in {month} at {price} makes"
                if self.purchases == 1
                else f"{self.purchases} purchases in {month} at {price} make"
            )
            ask = f"{buys} {total}. Ask once: "
            if another_cost(self.pattern, self.month.year, self.month.month):
                ask += (
                    "should MITA count each month's own purchases this way, or is "
                    "there a limit for every month?"
                )
                return f"{lead}{ask}{THEN_WHICH}{self._payment_hint()}"
            ask += f"is {total} right?"
        return f"{lead}{ask}{THEN_AMOUNT}{self._payment_hint()}"

    def _question_about_a_day(
        self, name: str, month: str, total: Optional[Decimal], currency: str
    ) -> str:
        """A line of the user's own on a day of the month is one occasion
        ("money for a colleague on the 28th") or every month's: only they know,
        and MITA never calls it monthly by itself."""
        days = purchase_dates(self.pattern, self.month.year, self.month.month)
        lead = f"{name} (on {say_dates(days)}) is not budgeted: "
        ask = (
            "MITA does not know the amount. Ask once: how much is it, and is it "
            if total is None
            else f"it comes to {say_money(total, currency)} in {month}. Ask once: is it "
        )
        return (
            f"{lead}{ask}for {month} only or for every month?"
            f"{THEN_ONCE}{self._payment_hint()}"
        )

    def _payment_hint(self) -> str:
        if label(self.line).casefold() not in CATEGORY_NAMES:
            return ""
        return (
            " If one of their saved regular payments is this money already, it is "
            "budgeted there: leave this line out instead (remove_lines)."
        )


def described_line(
    line: str, pattern: SpendingPattern, year: int, month: int
) -> DescribedLine:
    dates = purchase_dates(pattern, year, month) if pattern.kind == KIND_PLANNED else ()
    return DescribedLine(line, pattern, date(year, month, 1), len(dates))


def not_budgeted(
    patterns: Mapping[str, SpendingPattern],
    held: Collection[str],
    year: int,
    month: int,
) -> Tuple[DescribedLine, ...]:
    """The described lines a budget says nothing of. ``held``: the lines it
    has money for or names as left without any. A line that does not apply to
    the user is their answer, not a loss; one of MITA's lines with the name of
    a line of theirs in the budget ("Coffee") is budgeted there — asking for
    it again would budget it twice."""
    theirs = {label(line).casefold() for line in held if is_user_line(line)}
    return tuple(
        described_line(line, pattern, year, month)
        for line, pattern in sorted(patterns.items())
        if pattern.kind != KIND_NOT_APPLICABLE
        and line not in held
        and (is_user_line(line) or label(line).casefold() not in theirs)
    )


@dataclass(frozen=True)
class OwnLines:
    """The user's own lines they described that a month's budget does not have."""

    waiting: Dict[str, SpendingPattern]  # MITA asks about them
    payments: Dict[str, Tuple[str, ...]]  # they are saved payments: these


def own_lines(
    db: Session,
    ctx: UserContext,
    statements: Mapping[str, Statement],
    lines: Collection[str],
    year: int,
    month: int,
) -> OwnLines:
    """What becomes of the user's own lines they described that ``lines`` — the
    lines of the month's budget — does not have. A line that had an amount once
    and is gone was taken out by the user: it waits again only when they
    describe it again after that (``budget_lines.changed_at``). One name is one
    line: a fixed line of the budget ("Utilities" of the mobile app's
    onboarding) or a saved payment called the same is where that money is."""
    out = {
        line: said
        for line, said in statements.items()
        if is_user_line(line) and line not in lines
    }
    if out:
        changed = budget_lines.changed_at(db, ctx)
        fixed = {label(line).casefold() for line in lines if not is_bill_key(line)}
        out = {
            line: said
            for line, said in out.items()
            if (line not in changed or said.said_at > changed[line])
            and label(line).casefold() not in fixed
        }
    if not out:
        return OwnLines({}, {})
    saved = saved_payments(db, ctx, year, month)
    waiting, payments = {}, {}
    for line, said in out.items():
        name = label(line)
        if found := payments_called(saved, name):
            payments[line] = tuple(
                (
                    payment.terms
                    if payment.name.casefold() == name.casefold()
                    else f"{payment.name}, {payment.terms}"
                )
                for payment in found
            )
        else:
            waiting[line] = said.pattern
    return OwnLines(waiting, payments)


def say_payments(payments: Mapping[str, Sequence[str]]) -> str:
    """Described lines that are saved payments (``OwnLines.payments``)."""
    listed = ", ".join(
        f"{label(line)} ({'; '.join(terms)})"
        for line, terms in sorted(payments.items())
    )
    return (
        f"Already saved as payments, and budgeted as those: {listed}. How the user "
        "described them as spending changes neither the amount nor the dates (that "
        "is review_recurring_expense). If they mean another expense, it needs a "
        "name and a monthly amount of its own (budget_lines)."
    )

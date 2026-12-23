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
from typing import Collection, Dict, List, Mapping, Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ScheduledExpense
from app.mcp.categories import EXPENSE_LABELS, label
from app.mcp.queries import budget_lines
from app.mcp.queries.periods import UserContext, month_days
from app.mcp.today_words import say_day, say_money
from app.services.core.engine.spending_schedule import (
    KIND_NOT_APPLICABLE,
    KIND_PLANNED,
    SpendingPattern,
    describe,
    purchase_dates,
)
from app.services.core.engine.user_budget_lines import is_user_line
from app.services.monthly_obligations import MONTHLY, WEEKLY, due_dates_in_month
from app.services.obligation_lines import is_bill_key
from app.services.spending_patterns import Statement

# Why a described line has no money in the month's budget.
NO_AMOUNT = "no_amount"  # one of MITA's lines it has no figure of its own for
OWN_LINE_WITHOUT_AMOUNT = "own_line_without_amount"
NO_PURCHASE_THIS_MONTH = "no_purchase_this_month"

# The categories a person has one payment in: "Rent" is the saved payment kept
# there whatever it is called ("Maple Apartments"). "Subscriptions" beside a
# saved Netflix, or "Utilities" beside Electricity, may be another expense:
# only a payment of the very same name is it, otherwise MITA asks.
ONE_PAYMENT = frozenset({"rent", "mortgage"})
CATEGORY_NAMES = frozenset(name.casefold() for name in EXPENSE_LABELS.values())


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
        total = self.proposed_amount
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
            ask = f"{buys} {total}. Ask once: is {total} right?"
        then = " Then preview the month with the answer (budget_lines)."
        if name.casefold() in CATEGORY_NAMES:
            then += (
                " If one of their saved regular payments is this money already, it "
                "is budgeted there: leave this line out instead (remove_lines)."
            )
        return f"{lead}{ask}{then}"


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
    called = _payments(db, ctx, year, month)
    waiting, payments = {}, {}
    for line, said in out.items():
        name = label(line).casefold()
        if name in called:
            payments[line] = tuple(
                terms if payment.casefold() == name else f"{payment}, {terms}"
                for payment, terms in called[name]
            )
        else:
            waiting[line] = said.pattern
    return OwnLines(waiting, payments)


def _payments(
    db: Session, ctx: UserContext, year: int, month: int
) -> Dict[str, List[Tuple[str, str]]]:
    """The saved payments a budget of the month holds, or names as first due
    later, by what they are called — their name, and the category of those in
    ``ONE_PAYMENT`` — each as (name, terms). One that is over, or a single one
    of another month, is nothing the user described."""
    rows = db.execute(
        select(
            ScheduledExpense.merchant,
            ScheduledExpense.category,
            ScheduledExpense.amount,
            ScheduledExpense.scheduled_date,
            ScheduledExpense.recurrence,
            ScheduledExpense.day_of_month,
            ScheduledExpense.origin,
            ScheduledExpense.ends_on,
        )
        .where(
            ScheduledExpense.user_id == ctx.user_id,
            ScheduledExpense.deleted_at.is_(None),
            ScheduledExpense.status == "pending",
        )
        .order_by(ScheduledExpense.scheduled_date, ScheduledExpense.id)
    ).all()
    _first, last = month_days(year, month)
    found: Dict[str, List[Tuple[str, str]]] = {}
    for merchant, category, amount, begins, recurrence, *rule in rows:
        begins_later = recurrence in (MONTHLY, WEEKLY) and begins > last
        if not begins_later and not due_dates_in_month(
            begins, recurrence, year, month, *rule
        ):
            continue
        name = (merchant or "").strip() or label(category)
        terms = (
            say_money(amount, ctx.currency)
            + {MONTHLY: " a month", WEEKLY: " a week"}.get(recurrence, "")
            + (f" from {say_day(begins)}" if begins_later else "")
        )
        called = {name.casefold()}
        if category in ONE_PAYMENT:
            called.add(label(category).casefold())
        for one in called:
            found.setdefault(one, []).append((name, terms))
    return found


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

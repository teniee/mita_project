"""One spending is budgeted once (2.13.2, owner brief 2026-12-23).

The same money could stand in a plan twice without a word: the user's own
"Fuel" beside MITA's Fuel, their "Rent" beside the saved payment Rent, MITA's
suggested Groceries beside a saved payment called Groceries. MITA settles by
itself only what has one name:

* a line of the user's own with exactly the name of one of MITA's lines IS
  that line: it takes its place at the user's amount, expenses recorded under
  its category count on it, and the preview says so once. Two different things
  need two names;
* a line of MITA's own the user never mentioned, with exactly the name of a
  regular payment they saved, is left out: the payment is their word, the
  suggestion is MITA's guess;
* a line sent with exactly the name of a regular payment due this month, or
  called "Savings" beside the savings target, is not budgeted beside it: the
  user says which of the two it is.

Everything else is a question, never a merge: a word that covers several of
MITA's lines ("Food", "Transport", "Gas"), a line called like a kind of
payment ("Subscriptions") beside the payments of that kind, a payment beside
spending the user described. Names are compared as words; what they mean in
another language is for ChatGPT (``replaces``). A saved month never changes by
itself: all of this happens in a preview.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from typing import Collection, Dict, FrozenSet, List, Mapping, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.category_aliases import CATEGORY_ALIASES
from app.db.models import ScheduledExpense
from app.mcp.categories import EXPENSE_LABELS, PLAN_LABELS, label
from app.mcp.errors import ValidationError
from app.mcp.queries.periods import UserContext, month_days
from app.mcp.today_words import say_day, say_money
from app.services.core.engine.user_budget_lines import ENGINE_BUCKETS
from app.services.expense_lines import mita_line_of
from app.services.monthly_obligations import MONTHLY, WEEKLY, due_dates_in_month

# The categories a person has one payment in: "Rent" is the saved payment kept
# there whatever it is called ("Maple Apartments"). "Subscriptions" beside a
# saved Netflix, or "Utilities" beside Electricity, may be another expense:
# only a payment of the very same name is it, otherwise MITA asks.
ONE_PAYMENT = frozenset({"rent", "mortgage"})

# MITA's own line that is a payment itself: no expense category counts on it.
MEDICAL_INSURANCE = {"insurance": "insurance medical"}

SAVINGS_LINE = "savings goal based"  # what the savings target is budgeted on


def _words(text: str) -> str:
    return " ".join(str(text or "").replace("_", " ").split()).casefold()


# --- names -----------------------------------------------------------------------


def mita_line_called(name: str) -> str:
    """The line of MITA's own with exactly this name or code, or ""."""
    found = _words(name)
    for code in sorted(ENGINE_BUCKETS):
        if found in (_words(code), _words(PLAN_LABELS[code])):
            return code
    return ""


def lines_a_word_covers(name: str) -> FrozenSet[str]:
    """MITA's own lines that the name of a kind of spending may stand for:
    "Food" is groceries, dining out and coffee. Empty for the name of a line
    (it is that line) and for a word MITA does not know."""
    if mita_line_called(name):
        return frozenset()
    found = _words(name)
    return ENGINE_BUCKETS.intersection(
        line
        for category, lines in CATEGORY_ALIASES.items()
        if found in (_words(category), _words(EXPENSE_LABELS.get(category, "")))
        for line in lines
    )


def of_another_name(line: str, codes: Sequence[str]) -> Tuple[str, ...]:
    """Which of MITA's lines that the user's own ``line`` takes the place of
    its name does not say. "Fuel" says it for Fuel, and "Food" for groceries;
    "Art fair" does not for Entertainment, so MITA does: an evening at a museum
    came out of the Art fair budget without a word (synthetic example)."""
    name = label(line)
    said = {mita_line_called(name), *lines_a_word_covers(name)}
    return tuple(code for code in codes if code not in said)


def takes_words(line: str, codes: Sequence[str]) -> str:
    """ "Art fair (Entertainment)"."""
    return f"{label(line)} ({', '.join(PLAN_LABELS[code] for code in codes)})"


def joined_by_name(
    lines: Collection[str], replaces: Mapping[str, Sequence[str]]
) -> Dict[str, str]:
    """``{the user's own line: MITA's line of the same name}`` for the lines
    that take the place of none. A line of MITA's another of their lines takes
    the place of already, or that two of them are called, joins neither."""
    taken = {code for line in lines for code in replaces.get(line, ())}
    called = {
        line: code
        for line in lines
        if not replaces.get(line) and (code := mita_line_called(label(line)))
    }
    once = Counter(called.values())
    return {
        line: code
        for line, code in called.items()
        if code not in taken and once[code] == 1
    }


# --- saved payments ----------------------------------------------------------------


@dataclass(frozen=True)
class SavedPayment:
    """One saved payment a month's budget holds, or names as first due later."""

    name: str
    category: str
    terms: str  # "$1,250.00 a month"
    due: bool  # money of this month
    repeats: bool

    @property
    def called(self) -> FrozenSet[str]:
        names = {_words(self.name)}
        if self.category in ONE_PAYMENT:
            names.add(_words(label(self.category)))
        return frozenset(names)

    @property
    def spends_from(self) -> str:
        """The line of MITA's own an expense of its category counts on by the
        ledger's rule, or the one that is a payment itself; "" for none."""
        return MEDICAL_INSURANCE.get(self.category) or mita_line_of(self.category) or ""

    def may_be_in(self, name: str) -> bool:
        """A line called ``name`` may hold this payment's money too: it has
        the name of its kind ("Subscriptions" and Netflix), or its own name
        though it is due once."""
        asked = _words(name)
        kind = self.category not in ONE_PAYMENT and asked == _words(
            label(self.category)
        )
        return kind or (asked in self.called and not self.repeats)

    def words(self) -> str:
        return f"{self.name} ({self.terms})"


def saved_payments(
    db: Session, ctx: UserContext, year: int, month: int
) -> Tuple[SavedPayment, ...]:
    """One that is over, or a single one of another month, is not among them."""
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
    found: List[SavedPayment] = []
    for merchant, category, amount, begins, recurrence, *rule in rows:
        repeats = recurrence in (MONTHLY, WEEKLY)
        begins_later = repeats and begins > last
        due = bool(due_dates_in_month(begins, recurrence, year, month, *rule))
        if not (due or begins_later):
            continue
        found.append(
            SavedPayment(
                name=(merchant or "").strip() or label(category),
                category=category,
                terms=say_money(amount, ctx.currency)
                + {MONTHLY: " a month", WEEKLY: " a week"}.get(recurrence, "")
                + (f" from {say_day(begins)}" if begins_later else ""),
                due=due,
                repeats=repeats,
            )
        )
    return tuple(found)


def payments_called(
    payments: Sequence[SavedPayment], name: str
) -> Tuple[SavedPayment, ...]:
    """The saved payments with exactly this name — or, for rent and mortgage,
    the one payment of that kind."""
    asked = _words(name)
    return tuple(payment for payment in payments if asked in payment.called)


def _reserved(payments: Sequence[SavedPayment], name: str) -> Tuple[SavedPayment, ...]:
    """Those whose money this month's budget holds month after month: what a
    line of the same name would budget again."""
    return tuple(
        payment
        for payment in payments_called(payments, name)
        if payment.due and payment.repeats
    )


def _listed(items: Sequence[str]) -> str:
    items = list(items)
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _payments_words(payments: Sequence[SavedPayment]) -> str:
    return _listed([payment.words() for payment in payments])


def is_called_savings(line: str) -> bool:
    return _words(label(line)) in (_words(SAVINGS_LINE), _words(label(SAVINGS_LINE)))


def refuse_reserved_twice(
    asked: Collection[str],
    payments: Sequence[SavedPayment],
    savings: Decimal,
    currency: str,
) -> None:
    """A line this request names, called exactly like money the budget holds
    already — a regular payment, the savings target: it would be reserved
    twice."""
    for line in asked:
        if savings > 0 and is_called_savings(line):
            raise ValidationError(
                f"{label(line)}: the budget already sets aside the user's monthly "
                f"savings target, {say_money(savings, currency)}. A line with that "
                "name would set it aside twice, so MITA prepared nothing. Leave the "
                "line out (remove_lines, if the plan has it) and change the target "
                "if it is another amount (update_financial_profile "
                "monthly_savings_target). If they put money aside for something "
                "else as well, ask for a name that tells the two apart.",
                details={"reason": "saved_as_target", "line": line},
            )
        same = _reserved(payments, label(line))
        if not same:
            continue
        raise ValidationError(
            f"{label(line)} is already budgeted as a saved payment: "
            f"{_payments_words(same)}. A line with that name would "
            "reserve the money twice, so MITA prepared nothing. If it is that "
            "payment, leave the line out (remove_lines, if the plan has it). If "
            "the payment is wrong, or is everyday spending instead, correct or "
            "end it first (review_recurring_expense). If the line is something "
            "else, ask the user for a name that tells the two apart.",
            details={"reason": "saved_as_payment", "line": line},
        )


def suggested_as_payment(
    lines: Collection[str], payments: Sequence[SavedPayment]
) -> Dict[str, Tuple[SavedPayment, ...]]:
    """``{MITA's line: the regular payments of the same name}`` among
    ``lines``, MITA's own the user never mentioned."""
    found = {}
    for line in sorted(lines):
        same = _reserved(payments, PLAN_LABELS[line])
        if same:
            found[line] = same
    return found


# --- what to say and ask -------------------------------------------------------------


def joined_words(line: str, code: str) -> str:
    return (
        f"{label(line)}: the user's own line has the name of MITA's "
        f"{PLAN_LABELS[code]} line ({code}), so the plan has it once, at the "
        "user's amount, and expenses recorded for it count on their line. If "
        "they mean two different things, ask for another name for theirs and "
        "preview again."
    )


def left_out_words(line: str, payments: Sequence[SavedPayment]) -> str:
    return (
        f"{PLAN_LABELS[line]} is budgeted as the user's saved payment "
        f"{_payments_words(payments)}, so MITA's own suggestion for "
        "it is left out."
    )


def questions(
    own: Mapping[str, Decimal],
    replaces: Mapping[str, Sequence[str]],
    mita: Mapping[str, Decimal],
    confirmed: Collection[str],
    payments: Sequence[SavedPayment],
    savings: Decimal,
    currency: str,
) -> List[str]:
    """What may be budgeted twice and MITA cannot decide, each asked once.
    ``own``: the plan's lines of the user's; ``mita``: MITA's own lines in it,
    ``confirmed`` the ones the user described; ``payments``: the saved ones;
    ``savings``: what the plan sets aside."""

    def money_of(line: str, amount: Decimal) -> str:
        return f"{label(line)} {say_money(amount, currency)}"

    due = [payment for payment in payments if payment.due]
    found: List[str] = []
    for line, amount in sorted(own.items()):
        if savings > 0 and is_called_savings(line):
            found.append(
                f"{label(line)} is in the plan twice: as the user's own line of "
                f"{say_money(amount, currency)} and as their savings target of "
                f"{say_money(savings, currency)}. Ask once: is it the same money? "
                "If it is, take the line out (remove_lines); if not, ask for "
                "another name for the line."
            )
            continue
        same = _reserved(payments, label(line))
        if same:
            found.append(
                f"{label(line)} is in the plan twice: as the user's own line of "
                f"{say_money(amount, currency)} and as the saved payment "
                f"{_payments_words(same)}. Ask once: is it the same money? If it "
                "is, take the line out (remove_lines) or end the payment "
                "(review_recurring_expense); if not, ask for another name for the "
                "line."
            )
            continue
        beside = [payment for payment in due if payment.may_be_in(label(line))]
        if beside:
            one = len(beside) == 1
            found.append(
                f"{money_of(line, amount)} is a line of the user's own; the saved "
                f"payment{'' if one else 's'} {_payments_words(beside)} "
                f"{'is' if one else 'are'} budgeted besides it. Ask once: does the "
                f"line include {'it' if one else 'them'}? If it does, preview again "
                "with the line's amount without "
                f"{'that payment' if one else 'those payments'}."
            )
        covered = sorted(
            lines_a_word_covers(label(line)).intersection(mita)
            - set(replaces.get(line, ()))
        )
        if covered:
            found.append(
                f"{money_of(line, amount)} may be the same spending as MITA's "
                f"{_listed([money_of(code, mita[code]) for code in covered])}, also "
                "in the plan. Ask once which of them the user's line is for, and "
                "preview again with those in its replaces ("
                + ", ".join(f"'{code}'" for code in covered)
                + "), so nothing is budgeted twice. MITA joins no lines by itself."
            )
    pairs: List[str] = []
    for line, amount in sorted(mita.items()):
        same = _reserved(payments, PLAN_LABELS[line])
        if line in confirmed:
            if same:
                found.append(
                    f"{PLAN_LABELS[line]} is in the plan twice: as the spending "
                    f"the user described, {say_money(amount, currency)}, and as "
                    f"the saved payment {_payments_words(same)}. Ask once: is it "
                    "the same money? If it is, say the line does not apply "
                    "(spending_patterns not_applicable) or end the payment "
                    "(review_recurring_expense)."
                )
            continue
        pairs.extend(
            f"{payment.words()} and {money_of(line, amount)}"
            for payment in due
            if payment.repeats and payment not in same and payment.spends_from == line
        )
    if pairs:
        found.append(
            "A saved payment and a line MITA suggests may be the same spending: "
            + "; ".join(pairs)
            + ". Where the payment is all the user spends on it, preview again "
            "with MITA's line as not_applicable (spending_patterns), so it is not "
            "budgeted twice."
        )
    return found


def assumed_apart(
    own: Collection[str],
    replaces: Mapping[str, Sequence[str]],
    mita: Collection[str],
) -> str:
    """What MITA takes for granted about the user's own lines whose names say
    nothing to it; "" when there is nothing of its own left to mix them with."""
    unknown = [
        label(line)
        for line in sorted(own)
        if not replaces.get(line)
        and not lines_a_word_covers(label(line)).intersection(mita)
    ]
    if not unknown or not mita:
        return ""
    return (
        f"{_listed(unknown)}: counted as other spending than MITA's own lines in "
        "this plan. If one of them is the same spending under another name, send "
        "it again with replaces, so it is not budgeted twice."
    )

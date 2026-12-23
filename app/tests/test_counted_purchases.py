"""What a new month's lines cost, without a database (2.13.2).

``count_again`` decides the amounts of a month nobody reviews: the one the app
opens by itself. The same through the app and ChatGPT, with real plans:
``tests_mcp/test_purchases_month_to_month.py``.
"""

import random
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.services.core.engine.counted_purchases import (
    AMOUNT_KEY,
    IS_LIMIT,
    IS_NOT_SAID,
    IS_PURCHASES,
    AmountMark,
    amount_marks_of,
    another_cost,
    cost_of,
    count_again,
    counted_mark,
    meaning_of,
)
from app.services.core.engine.spending_schedule import SpendingPattern
from app.services.core.engine.user_budget_lines import is_user_line

D = Decimal
WORKING_DAYS = SpendingPattern(
    "planned", "weekdays", weekdays=(0, 1, 2, 3, 4), typical_amount=D("5.00")
).validated()
SATURDAYS = SpendingPattern(
    "planned", "weekly", weekdays=(5,), typical_amount=D("50.00")
).validated()
FOUR_TIMES = SpendingPattern(
    "planned", "times_per_month", times_per_month=4, typical_amount=D("50.00")
).validated()
FORTNIGHTLY = SpendingPattern(
    "planned", "biweekly", anchor_date=date(2027, 2, 5), typical_amount=D("30.00")
).validated()
DECEMBER, JANUARY, FEBRUARY = (2026, 12), (2027, 1), (2027, 2)
PLENTY = D("5000.00")


def opened(line, amount, pattern=WORKING_DAYS, mark=None, target=JANUARY, money=PLENTY):
    amounts, marks = count_again(
        {line: D(amount)},
        {line: pattern} if pattern is not None else {},
        {line: mark} if mark is not None else {},
        DECEMBER,
        target,
        money,
    )
    return amounts[line], marks.get(line)


@pytest.mark.parametrize(
    "target, amount",
    [(JANUARY, "105.00"), (FEBRUARY, "100.00"), ((2028, 2), "105.00")],
)
def test_a_five_dollar_coffee_on_every_working_day(target, amount):
    assert cost_of(WORKING_DAYS, *DECEMBER).amount == D("115.00")
    # MITA's own line, saved by 2.13.1 (no mark) and since
    for mark in (None, counted_mark(D("115.00"))):
        found = opened("coffee", "115.00", mark=mark, target=target)
        assert found == (D(amount), counted_mark(D(amount)))
    said = opened("my:Coffee", "115.00", mark=counted_mark(D("115.00")), target=target)
    assert said == (D(amount), counted_mark(D(amount)))


def test_a_limit_and_an_amount_nobody_explained_stay():
    limit = AmountMark(IS_LIMIT)
    assert opened("my:Coffee", "115.00", mark=limit) == (D("115.00"), limit)
    # it is what December's purchases cost, and may as well be a limit
    assert opened("my:Coffee", "115.00") == (D("115.00"), AmountMark(IS_NOT_SAID))
    # it is not: the user's own figure, nothing to keep about it
    assert opened("my:Coffee", "120.00") == (D("120.00"), None)
    assert opened("my:Coffee", "115.00", pattern=None) == (D("115.00"), None)


def test_a_count_somebody_changed_is_no_longer_mitas():
    mark = counted_mark(D("115.00"))
    assert opened("coffee", "130.00", mark=mark) == (D("130.00"), mark)
    changed = opened("my:Coffee", "130.00", mark=mark)
    assert changed == (D("130.00"), AmountMark(IS_NOT_SAID))


def test_there_is_nothing_to_ask_when_every_month_costs_the_same():
    assert another_cost(FOUR_TIMES, *DECEMBER) is None
    assert meaning_of(None, D("200.00"), FOUR_TIMES, *DECEMBER) is None
    (month, there) = another_cost(SATURDAYS, *DECEMBER)
    assert (month, there.purchases, there.amount) == (JANUARY, 5, D("250.00"))
    assert meaning_of(None, D("200.00"), SATURDAYS, *DECEMBER) == IS_NOT_SAID


def test_a_month_without_a_purchase_keeps_the_money():
    mark = counted_mark(D("60.00"))
    assert cost_of(FORTNIGHTLY, *JANUARY) is None
    assert opened("my:Barber", "60.00", FORTNIGHTLY, mark) == (D("60.00"), mark)
    # April 2, 16 and 30
    april = opened("my:Barber", "60.00", FORTNIGHTLY, mark, target=(2027, 4))
    assert april == (D("90.00"), counted_mark(D("90.00")))


def test_a_stamp_that_cannot_be_read_says_nothing():
    good = {"is": IS_PURCHASES, "counted": "115.00"}
    stamps = {
        "coffee": good,
        "my:a": {"is": IS_LIMIT},
        "my:b": {"is": "sometimes"},
        "my:c": {"is": IS_PURCHASES},
        "my:d": {"is": IS_PURCHASES, "counted": "many"},
        "my:e": "monthly_limit",
        None: good,
    }
    rows = [
        SimpleNamespace(category=line, plan_json={AMOUNT_KEY: stamp})
        for line, stamp in stamps.items()
    ]
    rows += [SimpleNamespace(category="my:f", plan_json=x) for x in (None, [], {})]
    marks = amount_marks_of(rows)
    assert marks == {"coffee": counted_mark(D("115")), "my:a": AmountMark(IS_LIMIT)}
    assert {line: mark.json() for line, mark in marks.items()} == {
        "coffee": good,
        "my:a": {"is": IS_LIMIT},
    }


def test_months_of_every_kind_keep_the_rules():
    """5,000 made-up months: how much money there is, which lines, what was
    said about them. A line only changes when it counts its purchases, and it
    grows only by money nobody has: the user's own lines first, to the cent."""
    rng = random.Random(20261223)
    patterns = (WORKING_DAYS, SATURDAYS, FOUR_TIMES, FORTNIGHTLY, None)
    grown = shared = 0
    for _ in range(5000):
        template = (2026 + rng.randrange(3), rng.randint(1, 12))
        target = template[0] + template[1] // 12, template[1] % 12 + 1
        lines, said, marks = {}, {}, {}
        for name in rng.sample(
            ["coffee", "groceries", "clothing", "my:a", "my:b", "my:c"],
            rng.randint(1, 6),
        ):
            pattern = rng.choice(patterns)
            cost = cost_of(pattern, *template)
            counted = cost is not None and rng.random() < 0.7
            amount = cost.amount if counted else D(rng.randint(1, 40000)) / 100
            lines[name] = amount
            if pattern is not None:
                said[name] = pattern
            mark = rng.choice(
                [None, AmountMark(IS_LIMIT), AmountMark(IS_NOT_SAID), "counted"]
                if is_user_line(name)
                else [None, "counted"]
            )
            if mark is not None:
                marks[name] = counted_mark(amount) if mark == "counted" else mark
        before = sum(lines.values(), D(0))
        money = rng.choice(
            [None, before, before - 50, before + D(rng.randint(0, 9000)) / 100, PLENTY]
        )
        amounts, found = count_again(lines, said, marks, template, target, money)
        assert set(amounts) == set(lines) and set(found) <= set(lines)
        after = sum(amounts.values(), D(0))
        assert after <= max(before, money if money is not None else before)
        wants = {}
        for name, amount in amounts.items():
            assert amount > 0 and amount == amount.quantize(D("0.01"))
            cost = cost_of(said.get(name), *target)
            if amount != lines[name]:
                # only what counted its purchases moves, toward this month's cost
                assert found[name] == counted_mark(amount)
                assert lines[name] < amount <= cost.amount or (
                    amount == cost.amount < lines[name]
                )
            if found.get(name) == counted_mark(amount) and cost is not None:
                wants[name] = cost.amount - amount
            if marks.get(name) in (AmountMark(IS_LIMIT), AmountMark(IS_NOT_SAID)):
                assert (amount, found[name]) == (lines[name], marks[name])
        short = {name for name, missing in wants.items() if missing > 0}
        if short:  # then no cent the lines may have is left unused
            assert money is None or after == max(money, after)
            theirs = {name for name in short if is_user_line(name)}
            if theirs:
                mitas = {n for n in amounts if not is_user_line(n)}
                assert all(amounts[n] <= lines[n] for n in mitas)
        grown += after > before
        shared += bool(short) and after > before
    assert grown > 500 and shared > 50  # the cases above did happen

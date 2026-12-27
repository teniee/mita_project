from datetime import date
from decimal import Decimal as D

from app.services.core.engine.forward_spend import (
    Evidence,
    Outflow,
    outstanding_purchases,
    project,
)


def day(n):
    return date(2026, 12, n)


def test_rent_is_not_a_daily_habit():
    facts = Evidence(
        day(1),
        day(13),
        (
            Outflow(day(1), "rent", D(1400), payment=True),
            Outflow(day(3), "food", D(416), False),
        ),
        (),
        frozenset(),
    )
    p = project(facts, D(900), 18)
    assert p.daily == 32 and D(900) - p.future == 324 and not p.insufficient


def test_midmonth_unknown_and_once():
    rows = (
        Outflow(day(1), "food", D(170), False),
        Outflow(day(22), "food", D(80), False),
        Outflow(day(23), "tickets", D(120)),
        Outflow(day(24), "food", D(40), True),
    )
    facts = Evidence(day(22), day(25), rows, (), frozenset({"tickets"}))
    p = project(facts, D(150), 6)
    assert p.daily == 20 and 150 - p.future == 30 and not p.insufficient
    p = project(
        Evidence(
            day(22),
            day(25),
            rows[:-1] + (Outflow(day(24), "food", D(40)),),
            (),
            facts.scheduled,
        ),
        D(150),
        6,
    )
    assert p.insufficient and p.scenario_balance == -30 and p.uncertain == 40
    assert project(
        Evidence(day(23), day(25), rows, (), facts.scheduled), D(150), 6
    ).insufficient


def test_order_price_and_paid_once():
    orders = [
        (day(20), "show", D(50), D(42), True),
        (day(24), "coffee", D(3), D(3), False),
    ]
    (hold,) = outstanding_purchases(orders, [Outflow(day(21), "show", D(20))], day(25))
    assert hold.price == 50 and hold.outstanding == 30 and hold.funded == 22
    assert (
        outstanding_purchases(orders, [Outflow(day(22), "show", D(50))], day(25)) == ()
    )

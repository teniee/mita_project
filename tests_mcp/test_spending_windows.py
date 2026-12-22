"""Spending windows: the owner's acceptance example (brief 2026-12-18, §7.7)
to the cent, and the invariants of §7.5 over thousands of generated months.

Pure engine (``spending_windows``): no database, no clock. The figures are
the brief's own; nothing here comes from a real account.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal

from app.services.core.engine.spending_rhythm import OCCASIONAL, RESERVE, ROUTINE
from app.services.core.engine.spending_windows import (
    CLOSED,
    DECISION_ACCEPTED,
    DECISION_CHANGED,
    DECISION_LIMIT_ONLY,
    DECISION_REJECTED,
    PROPOSED,
    LineWindowInput,
    WindowSpec,
    check_user_specs,
    line_windows,
    month_windows,
)

D = Decimal
ZERO = D("0.00")
DEC = (2026, 12)


def fuel(spent=None, today=date(2026, 12, 3), start=None, **kw):
    item = LineWindowInput(
        line="my:Fuel",
        rhythm=ROUTINE,
        planned=D("200.00"),
        spent_by_day=spent or {},
        **kw,
    )
    return line_windows(item, *DEC, today, start)


def amounts(found, attr="available"):
    return [str(getattr(w, attr)) for w in found.windows]


# --- §7.7: the acceptance example -------------------------------------------


def test_four_weekly_windows_of_fifty():
    found = fuel()
    assert [(w.start.day, w.end.day) for w in found.windows] == [
        (1, 7),
        (8, 14),
        (15, 21),
        (22, 31),
    ]
    assert amounts(found, "original_allocation") == ["50.00"] * 4
    assert {w.status for w in found.windows} == {PROPOSED}
    assert {w.source for w in found.windows} == {"mita_proposal"}
    assert found.rationale_code == "weekly_staple"


def test_stated_amounts_are_kept_exactly():
    specs = (
        WindowSpec(date(2026, 12, 1), date(2026, 12, 7), D("40.00")),
        WindowSpec(date(2026, 12, 8), date(2026, 12, 14), D("65.00")),
        WindowSpec(date(2026, 12, 15), date(2026, 12, 21), D("45.00")),
        WindowSpec(date(2026, 12, 22), date(2026, 12, 31), D("50.00")),
    )
    found = fuel(decision=DECISION_CHANGED, user_specs=specs)
    assert amounts(found, "original_allocation") == ["40.00", "65.00", "45.00", "50.00"]
    assert {w.source for w in found.windows} == {"user_changed"}


def test_spending_in_the_first_window_leaves_eight_and_one_fifty():
    found = fuel({date(2026, 12, 2): D("42.00")})
    assert amounts(found) == ["8.00", "50.00", "50.00", "50.00"]
    assert found.available == D("158.00")
    assert found.remaining == D("158.00")
    # corrected to 45.00: 155.00; deleted: 200.00
    assert fuel({date(2026, 12, 2): D("45.00")}).available == D("155.00")
    assert fuel({}).available == D("200.00")


def test_never_thirty_one_rows_of_six_forty_five():
    found = fuel()
    assert len(found.windows) == 4
    assert D("6.45") not in {w.original_allocation for w in found.windows}


def test_199_99_over_three_windows_adds_up_to_the_cent():
    specs = (
        WindowSpec(date(2026, 12, 1), date(2026, 12, 10)),
        WindowSpec(date(2026, 12, 11), date(2026, 12, 20)),
        WindowSpec(date(2026, 12, 21), date(2026, 12, 31)),
    )
    from app.services.core.engine.spending_windows import _shares

    shares = _shares(specs, D("199.99"))
    assert [str(x) for x in shares] == ["66.67", "66.66", "66.66"]
    assert sum(shares) == D("199.99")


def test_no_dates_is_only_a_limit():
    assert fuel(decision=DECISION_LIMIT_ONLY) is None
    month = month_windows(
        [
            LineWindowInput(
                "my:Fuel", ROUTINE, D("200.00"), decision=DECISION_LIMIT_ONLY
            ),
            LineWindowInput(
                "dining out", OCCASIONAL, D("100.00"), decision=DECISION_REJECTED
            ),
        ],
        *DEC,
        date(2026, 12, 3),
    )
    assert month.items == []
    assert month.limit_only == ("my:Fuel",)
    assert month.rejected == ("dining out",)


def test_a_reserve_gets_no_windows():
    item = LineWindowInput("out of pocket medical", RESERVE, D("80.00"))
    assert line_windows(item, *DEC, date(2026, 12, 3)) is None


def test_occasional_spending_gets_one_window_to_the_month_end():
    item = LineWindowInput("dining out", OCCASIONAL, D("120.00"))
    found = line_windows(item, *DEC, date(2026, 12, 18))
    assert [(w.start, w.end) for w in found.windows] == [
        (date(2026, 12, 1), date(2026, 12, 31))
    ]
    assert found.rationale_code == "flexible_until_month_end"
    clothes = line_windows(
        LineWindowInput("clothing", OCCASIONAL, D("60.00")), *DEC, date(2026, 12, 18)
    )
    assert clothes.rationale_code == "occasional_one_period"


# --- mid-month: money of ended windows is held, never assumed on hand --------


def test_a_plan_from_the_1st_read_on_the_18th_holds_ended_periods():
    """The plan existed from the 1st (renamed deliberately, 2.12: a NEW user
    on the 18th saves a plan that starts on the 18th — below): money left in
    the periods that ended is held, never assumed still on hand."""
    found = fuel(today=date(2026, 12, 18))
    assert [w.status for w in found.windows] == [CLOSED, CLOSED, PROPOSED, PROPOSED]
    assert amounts(found) == ["0.00", "0.00", "50.00", "50.00"]
    assert found.held == D("100.00")
    assert found.available + found.held == D("200.00")


def test_overspending_comes_out_of_held_money_then_open_windows():
    # 70.00 in the first week (20.00 over), today the 9th
    found = fuel({date(2026, 12, 5): D("70.00")}, today=date(2026, 12, 9))
    assert found.windows[0].over == D("20.00")
    assert found.held == ZERO
    # the 20.00 comes out of the three open windows, to the cent
    assert amounts(found)[1:] == ["43.34", "43.33", "43.33"]
    assert found.available == D("130.00")
    # spending beyond the whole line is shown apart
    over = fuel({date(2026, 12, 2): D("230.00")})
    assert over.available == ZERO and over.over_by == D("30.00")


def test_bills_and_savings_first():
    found = fuel(money=D("120.00"))
    assert found.withheld == D("80.00")
    assert found.available == D("120.00")
    assert {w.limiting_factor for w in found.windows} == {"bills_and_savings_first"}


def test_the_same_reading_gives_the_same_windows():
    one, two = fuel({date(2026, 12, 2): D("42.00")}), fuel(
        {date(2026, 12, 2): D("42.00")}
    )
    assert [w.window_id for w in one.windows] == [w.window_id for w in two.windows]
    assert len({w.window_id for w in one.windows}) == 4


def test_the_users_windows_must_hold_the_line_exactly():
    ok = (
        WindowSpec(date(2026, 12, 1), date(2026, 12, 15), D("100.00")),
        WindowSpec(date(2026, 12, 16), date(2026, 12, 31), D("100.00")),
    )
    assert check_user_specs(ok, D("200.00"), *DEC) is None
    short = ok[:1]
    assert "add up to 100.00" in check_user_specs(short, D("200.00"), *DEC)
    overlap = (ok[0], WindowSpec(date(2026, 12, 15), date(2026, 12, 31), D("100.00")))
    assert "overlap" in check_user_specs(overlap, D("200.00"), *DEC)
    outside = (WindowSpec(date(2026, 11, 30), date(2026, 12, 31), D("200.00")),)
    assert "outside the month" in check_user_specs(outside, D("200.00"), *DEC)
    # a plan that changed since: MITA proposes again and says so
    found = fuel(decision=DECISION_CHANGED, user_specs=short)
    assert found.stale_decision and found.rationale_code == "weekly_staple"


def test_an_accepted_proposal_says_so():
    # An acceptance carries the periods exactly as the user accepted them
    # (dates and amounts; independent review 2026-12-21). Until then this
    # test accepted with no record of what was accepted.
    proposed = fuel()
    accepted = tuple(
        WindowSpec(w.start, w.end, w.original_allocation) for w in proposed.windows
    )
    found = fuel(decision=DECISION_ACCEPTED, user_specs=accepted)
    assert {w.status for w in found.windows} == {"accepted"}
    assert not found.stale_decision
    # an acceptance with no record of what was accepted is never assumed
    unknown = fuel(decision=DECISION_ACCEPTED)
    assert {w.status for w in unknown.windows} == {PROPOSED}
    assert unknown.stale_decision


# --- §7.5 invariants over generated months -----------------------------------


def _months():
    rng = random.Random(20261218)
    for _ in range(4000):
        year, month = 2026 + rng.randint(0, 1), rng.randint(1, 12)
        start = date(year, month, 1)
        days = ((start.replace(day=28) + timedelta(days=4)).replace(day=1) - start).days
        today = start + timedelta(days=rng.randint(0, days - 1))
        planned = D(rng.randint(0, 200_000)) / 100
        spent = {}
        for _ in range(rng.randint(0, 12)):
            day = start + timedelta(days=rng.randint(0, days - 1))
            if day <= today:
                spent[day] = spent.get(day, ZERO) + D(rng.randint(1, 30_000)) / 100
        money = None
        if rng.random() < 0.3:
            money = D(rng.randint(0, 200_000)) / 100
        rhythm = rng.choice([ROUTINE, OCCASIONAL, "unknown"])
        yield LineWindowInput(
            "line", rhythm, planned, spent_by_day=spent, money=money
        ), year, month, today


def test_windows_conserve_the_line_to_the_cent():
    checked = 0
    for item, year, month, today in _months():
        found = line_windows(item, year, month, today)
        if found is None:
            assert item.planned <= ZERO
            continue
        remaining = max(ZERO, item.planned - item.spent)
        # one line, one remainder: open windows + held + withheld
        assert found.available + found.held + found.withheld == remaining
        # never more than the line's money after the cap
        if item.money is not None:
            assert found.available + found.held <= max(ZERO, item.money)
        # the shares add up to the line, every amount in cents, none negative
        assert sum(w.original_allocation for w in found.windows) == item.planned
        for w in found.windows:
            assert w.available >= ZERO and w.available == w.available.quantize(
                D("0.01")
            )
            if w.end < today:
                assert w.status == CLOSED and w.available == ZERO
        # each expense counts once, in one window
        assert sum(w.spent for w in found.windows) == item.spent
        # spending beyond the line is shown apart, never hidden
        assert found.over_by == max(ZERO, item.spent - item.planned)
        # windows never overlap and are in order
        for a, b in zip(found.windows, found.windows[1:]):
            assert a.end < b.start
        checked += 1
    assert checked > 3000


# --- a plan begun mid-month (owner brief 2026-12-19, §3) ----------------------
# MITA's proposals start the day the plan was first saved: never a period that
# ended before the plan existed (no money locked in it), and spending recorded
# before that day still counts — out of the open periods.


def test_a_plan_saved_on_the_18th_starts_its_periods_on_the_18th():
    found = fuel(today=date(2026, 12, 18), start=date(2026, 12, 18))
    assert [(w.start.day, w.end.day) for w in found.windows] == [(18, 24), (25, 31)]
    assert [w.status for w in found.windows] == [PROPOSED, PROPOSED]
    assert amounts(found) == ["100.00", "100.00"]
    # nothing locked in a period that ended before the plan existed
    assert found.held == ZERO
    assert found.available == D("200.00") and found.spent_before == ZERO


def test_spending_before_the_plan_began_still_counts():
    found = fuel(
        {date(2026, 12, 5): D("60.00")},
        today=date(2026, 12, 18),
        start=date(2026, 12, 18),
    )
    assert found.spent_before == D("60.00")
    assert amounts(found) == ["70.00", "70.00"]
    assert found.remaining == D("140.00") == found.available


def test_weekly_periods_from_any_start_end_with_the_month():
    from app.services.core.engine.spending_windows import proposed_specs

    def days(start, year=2026, month=12):
        return [
            (s.start.day, s.end.day)
            for s in proposed_specs("weekly_staple", year, month, start)
        ]

    assert days(None) == [(1, 7), (8, 14), (15, 21), (22, 31)]
    assert days(date(2026, 12, 19)) == [(19, 25), (26, 31)]
    # fewer than four days left are joined to the week before
    assert days(date(2026, 12, 23)) == [(23, 31)]
    assert days(date(2026, 12, 29)) == [(29, 31)]
    assert days(None, 2027, 2) == [(1, 7), (8, 14), (15, 21), (22, 28)]
    assert days(None, 2026, 11) == [(1, 7), (8, 14), (15, 21), (22, 30)]
    # one period from the start to the month's end otherwise
    assert [
        (s.start.day, s.end.day)
        for s in proposed_specs(
            "flexible_until_month_end", 2026, 12, date(2026, 12, 18)
        )
    ] == [(18, 31)]


def test_paid_twice_a_month_a_period_per_paycheck():
    """Spending a few times a month, paid on the 1st and the 15th: one period
    per paycheck, each until the next payday — not one to the month's end,
    not a day or a week at a time."""
    item = LineWindowInput(
        line="restaurants",
        rhythm=OCCASIONAL,
        planned=D("120.00"),
        pay_days=(1, 15),
    )
    found = line_windows(item, *DEC, date(2026, 12, 3))
    assert found.rationale_code == "until_next_payday"
    assert [(w.start.day, w.end.day) for w in found.windows] == [(1, 14), (15, 31)]
    assert amounts(found) == ["60.00", "60.00"]
    # a plan begun after the last payday of the month: one period
    late = line_windows(item, *DEC, date(2026, 12, 18), date(2026, 12, 18))
    assert late.rationale_code == "flexible_until_month_end"
    assert [(w.start.day, w.end.day) for w in late.windows] == [(18, 31)]
    # paid once a month: the kind of spending decides, as before
    monthly = LineWindowInput(
        line="restaurants", rhythm=OCCASIONAL, planned=D("120.00"), pay_days=(25,)
    )
    assert line_windows(monthly, *DEC, date(2026, 12, 3)).rationale_code == (
        "flexible_until_month_end"
    )

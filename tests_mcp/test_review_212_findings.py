"""The independent review of release candidate ``70f4085b`` (2026-12-21): six
defects and privacy item P-1, each reproduced here with real function calls
and real tool calls on fictional accounts before the fix.

1. A savings target that bills leave no room for was silently reduced
   (5,200 income, 5,000 bills, 500 savings → 200); now refused
   (``PlanDoesNotFit``), never lowered — in the engine, the app's profile
   fallback and the ChatGPT preview.
2. ``spending_rhythm.cap`` re-split a capped line evenly, discarding its
   purchases' weights: Fuel $200 every Saturday, $90 on Dec 5 → $10 on
   Dec 12; a $20 bill raised it to $30, a $0.01 bill to $36.67. A cap now
   keeps the weights: never more on a date than before it.
3. The user's own periods and "a limit with no dates" vanished once their
   records showed a habit; the user's answer for the month now wins over a
   habit MITA inferred (and over the reserve default). An answer MITA would
   ignore — on a line whose days the user named — is refused, never kept and
   silently ignored.
4. Every two weeks with next_date 2027-01-09 produced Dec 12 and Dec 26,
   2026; no purchase date is ever before the date the user gave.
5. Five Saturday purchases a month in a month of four Saturdays became four;
   a count no month can always hold is a question for the user.
6. Accepted periods regenerated after a payday change (1/15 → 5/20: two $90
   periods → three $60) stayed "accepted"; an acceptance now holds only for
   the periods the user accepted.

P-1. ``update_financial_profile(forget_household_gross_annual_income)``
forgets only the gross household income: the account, the country, the
state and every budget stay.

Fictional household (as ``test_us_spending_cases``): California, USD, Los
Angeles time, $5,200 a month after tax, $500 savings. December 2026 begins on
a Tuesday: its Saturdays are the 5th, 12th, 19th and 26th.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import text

from tests_mcp.conftest import structured

D = Decimal
UTC = timezone.utc
NOV_10 = datetime(2026, 11, 10, 18, 0, tzinfo=UTC)
PROFILE = {
    "monthly_net_income": "5200.00",
    "currency": "USD",
    "timezone": "America/Los_Angeles",
    "household_size": 1,
    "monthly_savings_target": "500.00",
    "country": "US",
    "us_state": "US-CA",
    "household_gross_annual_income": "78000",
}
FUEL = {"label": "Fuel", "amount": "200.00", "replaces": ["transport gas"]}
GROCERIES = {"label": "Groceries", "amount": "400.00", "replaces": ["groceries"]}
DINING = {"label": "Dining out", "amount": "180.00", "replaces": ["dining out"]}
SATURDAYS = {"kind": "planned", "frequency": "weekly", "weekdays": ["saturday"]}


def dec(day: int) -> datetime:
    return datetime(2026, 12, day, 18, 0, tzinfo=UTC)  # 10:00 in Los Angeles


def key() -> str:
    return str(uuid.uuid4())


async def call(m, token, tool, arguments=None):
    result = await m.call(token, tool, arguments or {})
    assert not result.is_error, result.content[0].text
    return structured(result)


async def refused(m, token, tool, arguments) -> str:
    result = await m.call(token, tool, arguments)
    assert result.is_error, structured(result)
    return result.content[0].text


async def person(mcp, seed, **profile):
    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    m = mcp.at(NOV_10)
    token = m.token(user)
    await call(m, token, "update_financial_profile", {**PROFILE, **profile})
    await call(
        m,
        token,
        "update_financial_profile",
        {
            "setup_answers": [
                {"topic": "regular_payments", "answer": "none"},
                {"topic": "everyday_spending", "answer": "described"},
            ]
        },
    )
    return user


async def bill(m, token, name, amount, day):
    await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": name,
            "amount": amount,
            "category": "rent" if name == "Rent" else "utilities",
            "recurrence": "monthly",
            "day_of_month": day,
            "idempotency_key": key(),
        },
    )


async def preview(m, token, lines=(FUEL,), patterns=None, **extra):
    arguments = {"budget_lines": [dict(line) for line in lines], **extra}
    if patterns:
        arguments["spending_patterns"] = [dict(p) for p in patterns]
    return await call(m, token, "preview_monthly_budget", arguments)


async def saved(mcp, user, day, lines=(FUEL,), patterns=None, **extra):
    """December previewed and saved on ``day`` with the user's words."""
    m = mcp.at(dec(day))
    token = m.token(user)
    draft = await preview(m, token, lines, patterns, **extra)
    await call(m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]})
    return m, token, draft


def line_of(payload, line="my:Fuel") -> dict:
    found = [
        x
        for x in payload.get("category_allocations") or payload["categories"]
        if x["category"] == line
    ]
    assert len(found) == 1, found
    return found[0]


def suggested(month, line="my:Fuel"):
    return [
        (d["date"], i["amount"], i["source"])
        for d in month["suggestions"]["days"]
        for i in d["items"]
        if i["category"] == line
    ]


def periods(month, line="my:Fuel"):
    return [
        (w["local_start"], w["local_end"], w["original_allocation"], w["status"])
        for w in (month["windows"] or {"items": []})["items"]
        if w["line"] == line
    ]


def windows_line(month, line):
    found = [x for x in month["windows"]["lines"] if x["line"] == line]
    assert len(found) == 1, month["windows"]["lines"]
    return found[0]


def suggestion_line(month, line="my:Fuel"):
    [found] = [x for x in month["suggestions"]["lines"] if x["category"] == line]
    return found


# --- 1. a savings target is never lowered to fit -------------------------------


def test_the_engine_refuses_a_savings_target_the_bills_leave_no_room_for():
    """5,200 income, 5,000 of fixed payments, 500 savings, no lines of the
    user's own: before, ``generate_budget_from_answers`` returned
    savings_goal 200.0 — the user's 500 cut without a word."""
    from app.services.core.engine.budget_logic import generate_budget_from_answers
    from app.services.core.engine.user_budget_lines import PlanDoesNotFit

    answers = {
        "region": "US",
        "income": {"monthly_income": 5200},
        "fixed_expenses": {"rent": 5000},
        "goals": {"savings_goal_amount_per_month": 500},
    }
    with pytest.raises(PlanDoesNotFit) as refused_plan:
        generate_budget_from_answers(answers)
    assert refused_plan.value.conflict.details() == {
        "stated_monthly_income": "5200.00",
        "bills_and_fixed_payments": "5000.00",
        "savings_target": "500.00",
        "amounts_set_by_user": "0.00",
        "exceeds_income_by": "300.00",
    }
    # a target that fits is kept exactly, to the last cent of the room
    answers["goals"]["savings_goal_amount_per_month"] = 200
    plan = generate_budget_from_answers(answers)
    assert (plan["savings_goal"], plan["discretionary_total"]) == (200.0, 0.0)


def test_the_profile_fallback_never_zeroes_a_savings_target():
    """The app's month built from the profile alone (no month to roll
    forward) zeroed a savings goal at or above the income and planned the
    whole income as spending. A goal above the income is now refused; one
    equal to it is kept: the month is all savings, as the user said."""
    from app.db.models import User
    from app.services.core.engine.user_budget_lines import PlanDoesNotFit
    from app.services.monthly_plan_service import (
        SAVINGS_GOAL_CATEGORY,
        _profile_allocations,
    )

    above = User(monthly_income=Decimal("3000.00"), savings_goal=Decimal("3500.00"))
    with pytest.raises(PlanDoesNotFit) as refused_plan:
        _profile_allocations(above)
    assert refused_plan.value.conflict.details()["exceeds_income_by"] == "500.00"

    equal = User(monthly_income=Decimal("3000.00"), savings_goal=Decimal("3000.00"))
    allocations = _profile_allocations(equal)
    assert allocations[SAVINGS_GOAL_CATEGORY] == Decimal("3000.00")
    assert sum(allocations.values(), D("0")) == Decimal("3000.00")


async def test_the_preview_refuses_savings_that_bills_leave_no_room_for(mcp, seed):
    """The same figures through ChatGPT, with no line of the user's own:
    before, the preview showed savings_allocation 200.00 for a $500 target."""
    user = await person(mcp, seed)
    m = mcp.at(dec(1))
    token = m.token(user)
    await bill(m, token, "Rent", "5000.00", 20)
    await call(
        m,
        token,
        "update_financial_profile",
        {"setup_answers": [{"topic": "regular_payments", "answer": "described"}]},
    )
    result = await m.call(token, "preview_monthly_budget", {})
    assert result.is_error, structured(result)
    said = result.content[0].text
    assert "(300.00 over)" in said and "never lower their amounts" in said


# --- 2. a cap keeps each purchase's weight ---------------------------------------

SATURDAY_DATES = tuple(date(2026, 12, d) for d in (5, 12, 19, 26))


def _fuel_after_90_on_dec_5():
    from app.services.core.engine.spending_rhythm import ROUTINE, LineInput

    # the stored plan after the line's own settlement: $40 over on Dec 5
    # came out of Dec 12
    held = (D("90.00"), D("10.00"), D("50.00"), D("50.00"))
    return LineInput(
        line="my:Fuel",
        planned=D("200.00"),
        spent=D("90.00"),
        rhythm=ROUTINE,
        purchase_dates=SATURDAY_DATES,
        purchase_amounts=tuple(zip(SATURDAY_DATES, held)),
    )


@pytest.mark.parametrize(
    "limit, expected",
    [
        (None, ("10.00", "50.00", "50.00")),
        # a $20 bill: $90 safe to spend; before, 30.00 / 30.00 / 30.00
        (D("90.00"), ("8.18", "40.91", "40.91")),
        # a $0.01 bill: before, 36.67 / 36.66 / 36.66
        (D("109.99"), ("10.00", "50.00", "49.99")),
    ],
)
def test_a_cap_keeps_the_weight_of_each_purchase(limit, expected):
    from app.services.core.engine.spending_rhythm import month_suggestions

    today = date(2026, 12, 12)
    found = month_suggestions([_fuel_after_90_on_dec_5()], 2026, 12, today, limit)
    [line] = found.lines
    assert [(o.day.day, str(o.amount)) for o in line.opportunities] == list(
        zip((12, 19, 26), expected)
    )
    uncapped = month_suggestions([_fuel_after_90_on_dec_5()], 2026, 12, today)
    before = {o.day: o.amount for o in uncapped.lines[0].opportunities}
    # a cap only ever lowers a date, and keeps the line to the cent
    assert all(o.amount <= before[o.day] for o in line.opportunities)
    total = sum((o.amount for o in line.opportunities), line.held)
    assert total == (limit if limit is not None else D("110.00"))


@pytest.mark.parametrize(
    "amount, expected",
    [("20.00", ("8.18", "40.91", "40.91")), ("0.01", ("10.00", "50.00", "49.99"))],
)
async def test_a_new_bill_never_raises_a_purchase_date(mcp, seed, amount, expected):
    """Through the tools: rent $4,500 and savings $500 leave the $200 Fuel
    line, every Saturday; $90 recorded on Dec 5 leaves $10 for Dec 12. A bill
    saved on Dec 12 must lower what is suggested, never raise it (before:
    $30.00 for a $20 bill, $36.67 for a $0.01 one)."""
    user = await person(mcp, seed)
    early = mcp.at(dec(1))
    await bill(early, early.token(user), "Rent", "4500.00", 20)
    await call(
        early,
        early.token(user),
        "update_financial_profile",
        {"setup_answers": [{"topic": "regular_payments", "answer": "described"}]},
    )
    await saved(mcp, user, 1, patterns=[dict(SATURDAYS, line="Fuel")])
    at = mcp.at(dec(12))
    token = at.token(user)
    await call(
        at,
        token,
        "add_transaction",
        {
            "amount": "90.00",
            "budget_line": "Fuel",
            "date": "2026-12-05",
            "idempotency_key": key(),
        },
    )
    month = await call(at, token, "get_calendar_month")
    assert suggested(month) == [
        ("2026-12-12", "10.00", "stated"),
        ("2026-12-19", "50.00", "stated"),
        ("2026-12-26", "50.00", "stated"),
    ]
    await bill(at, token, "Phone", amount, 28)
    month = await call(at, token, "get_calendar_month")
    assert suggested(month) == [
        (f"2026-12-{day}", figure, "stated")
        for day, figure in zip((12, 19, 26), expected)
    ]
    now = await call(at, token, "get_spending_now")
    [today] = [i for i in now["items"] if i["line"] == "my:Fuel"]
    assert today["amount"] == expected[0]


# --- 3. the user's answer for the month wins over an inferred habit ---------------


async def _records(seed, user):
    """Fuel and groceries on two days or more in each of October and November,
    recorded from Oct 1: a habit by MITA's rule (two complete months)."""
    for day in (
        date(2026, 10, 1),
        date(2026, 10, 17),
        date(2026, 11, 7),
        date(2026, 11, 21),
    ):
        at = datetime(day.year, day.month, day.day, 18, 0, tzinfo=UTC)
        await seed.txn(user, "40.00", "gas", at)
        await seed.txn(user, "90.00", "groceries", at)


async def test_the_users_periods_and_limit_survive_a_habit_in_their_records(mcp, seed):
    user = await person(mcp, seed)
    m, token, _draft = await saved(mcp, user, 1, lines=(FUEL, GROCERIES))
    own = [
        {"start": "2026-12-01", "end": "2026-12-15", "amount": "120.00"},
        {"start": "2026-12-16", "end": "2026-12-31", "amount": "80.00"},
    ]
    at = mcp.at(dec(2))
    token = at.token(user)
    await call(
        at,
        token,
        "set_spending_windows",
        {"line": "Fuel", "decision": "change", "windows": own},
    )
    await call(
        at,
        token,
        "set_spending_windows",
        {"line": "Groceries", "decision": "limit_only"},
    )
    # later, the user's past records arrive: now enough for a habit
    await _records(seed, user)

    at = mcp.at(dec(9))
    token = at.token(user)
    month = await call(at, token, "get_calendar_month")
    assert periods(month) == [
        ("2026-12-01", "2026-12-15", "120.00", "changed"),
        ("2026-12-16", "2026-12-31", "80.00", "changed"),
    ]
    assert suggested(month) == []
    assert month["windows"]["limit_only"] == ["my:Groceries"]
    assert suggested(month, "my:Groceries") == []
    now = await call(at, token, "get_spending_now")
    assert (
        "Groceries: a monthly limit with no dates, as you chose — $400.00 left "
        "this month." in now["say"]
    )
    assert [i["line"] for i in now["items"]] == ["my:Fuel"]

    # the habit is real: forgetting the answer brings MITA's dates from it back
    await call(at, token, "set_spending_windows", {"line": "Fuel", "decision": "reset"})
    month = await call(at, token, "get_calendar_month")
    assert periods(month) == []
    assert suggested(month) and {s for _d, _a, s in suggested(month)} == {"history"}


async def test_a_reserve_keeps_the_users_answer(mcp, seed):
    """A line MITA keeps as a reserve (medical) with the user's own periods
    or a monthly limit: before, both answers were dropped."""
    doctor = {
        "label": "Doctor",
        "amount": "100.00",
        "replaces": ["out of pocket medical"],
    }
    user = await person(mcp, seed)
    m, token, _draft = await saved(mcp, user, 1, lines=(FUEL, doctor))
    await call(
        m, token, "set_spending_windows", {"line": "Doctor", "decision": "limit_only"}
    )
    month = await call(m, token, "get_calendar_month")
    assert month["windows"]["limit_only"] == ["my:Doctor"]
    now = await call(m, token, "get_spending_now")
    assert (
        "Doctor: a monthly limit with no dates, as you chose — $100.00 left this "
        "month." in now["say"]
    )
    assert not any("kept as a reserve" in s and "Doctor" in s for s in now["say"])
    own = [{"start": "2026-12-01", "end": "2026-12-31", "amount": "100.00"}]
    await call(
        m,
        token,
        "set_spending_windows",
        {"line": "Doctor", "decision": "change", "windows": own},
    )
    month = await call(m, token, "get_calendar_month")
    assert periods(month, "my:Doctor") == [
        ("2026-12-01", "2026-12-31", "100.00", "changed")
    ]


async def test_an_answer_for_a_line_with_named_days_is_refused_not_ignored(mcp, seed):
    """Fuel every Saturday: before, "only a limit" was saved and then ignored —
    the Saturdays stayed. Now MITA says how to make the change."""
    user = await person(mcp, seed)
    m, token, _draft = await saved(
        mcp, user, 1, patterns=[dict(SATURDAYS, line="Fuel")]
    )
    for decision in ("limit_only", "reject"):
        said = await refused(
            m, token, "set_spending_windows", {"line": "Fuel", "decision": decision}
        )
        assert "Fuel has purchase dates the user gave (every Saturday)" in said
        assert "save_spending_patterns" in said
    month = await call(m, token, "get_calendar_month")
    assert month["windows"]["limit_only"] == [] and month["windows"]["rejected"] == []


# --- 4. every two weeks starts on the next purchase date -------------------------


def test_every_two_weeks_never_dates_a_purchase_before_the_next_one_given():
    from app.services.core.engine.spending_schedule import (
        SpendingPattern,
        lay_out_line,
        purchase_dates,
    )

    biweekly = SpendingPattern("planned", "biweekly", anchor_date=date(2027, 1, 9))
    # before: [2026-12-12, 2026-12-26]
    assert purchase_dates(biweekly, 2026, 12) == []
    assert purchase_dates(biweekly, 2027, 1) == [date(2027, 1, 9), date(2027, 1, 23)]
    assert purchase_dates(biweekly, 2027, 2) == [date(2027, 2, 6), date(2027, 2, 20)]
    mid = SpendingPattern("planned", "biweekly", anchor_date=date(2026, 12, 19))
    assert purchase_dates(mid, 2026, 12) == [date(2026, 12, 19)]  # not Dec 5
    # a month with no purchase date keeps the line's money, with no date
    layout = lay_out_line(D("200.00"), biweekly, 2026, 12)
    assert layout.kind == "flexible"
    assert sum(layout.by_date.values(), D("0")) == D("200.00")


async def test_the_next_purchase_date_the_user_gave_is_respected(mcp, seed, connection):
    biweekly = {
        "line": "Fuel",
        "kind": "planned",
        "frequency": "biweekly",
        "next_date": "2027-01-09",
    }
    user = await person(mcp, seed)
    m, token, draft = await saved(mcp, user, 10, patterns=[biweekly])
    line = line_of(draft)
    assert line["purchases"] == []  # before: Dec 12 and Dec 26, $100 each
    assert (
        "Fuel: the next purchase the user gave is Jan 9, so December has no "
        "purchase date for it: its $200.00 is kept with no date this month. Ask "
        "whether December still needs it." in draft["warnings"]
    )
    month = await call(m, token, "get_calendar_month")
    assert suggested(month) == [] and periods(month) == []
    held = suggestion_line(month)
    assert (held["held"], held["held_reason"]) == ("200.00", "no_occasion_left")
    # "how much can I spend now?" keeps it with no date and asks
    now = await call(m, token, "get_spending_now")
    assert [
        (x["line_label"], x["remaining"], x["reason"]) for x in now["no_dates"]
    ] == [("Fuel", "200.00", "no_purchase_date_left")]
    [sentence] = [s for s in now["say"] if s.startswith("Fuel: no purchase date")]
    assert sentence.endswith(
        "— $200.00 is kept with no date; ask whether this month still needs it."
    )
    again = await call(
        m,
        token,
        "save_spending_patterns",
        {"patterns": [dict(biweekly, line="my:Fuel")]},
    )
    [out] = again["saved"]
    assert out["next_purchases"][:2] == ["2027-01-09", "2027-01-23"]
    january = await preview(m, token, month="2027-01")
    assert [(p["date"], p["amount"]) for p in line_of(january)["purchases"]] == [
        ("2027-01-09", "100.00"),
        ("2027-01-23", "100.00"),
    ]


# --- 5. more purchases than the month has matching days ---------------------------


def test_a_count_no_month_can_hold_is_a_conflict():
    from app.services.core.engine.spending_schedule import (
        SpendingPattern,
        count_conflict,
    )

    def times(n, weekdays=()):
        return SpendingPattern(
            "planned", "times_per_month", weekdays=weekdays, times_per_month=n
        )

    assert count_conflict(times(4, (5,))) is None
    assert "only 4 or 5 Saturdays" in count_conflict(times(5, (5,)))
    assert count_conflict(times(8, (5, 6))) is None
    assert count_conflict(times(9, (5, 6))) is not None
    assert count_conflict(times(28)) is None
    assert "February has 28 days" in count_conflict(times(29))
    weekly = SpendingPattern("planned", "weekly", weekdays=(5,))
    assert count_conflict(weekly) is None


async def test_five_saturdays_a_month_is_asked_about(mcp, seed, connection):
    five = {
        "line": "Fuel",
        "kind": "planned",
        "frequency": "times_per_month",
        "times_per_month": 5,
        "weekdays": ["saturday"],
    }
    user = await person(mcp, seed)
    m = mcp.at(dec(1))
    token = m.token(user)
    said = await refused(
        m,
        token,
        "preview_monthly_budget",
        {"budget_lines": [dict(FUEL)], "spending_patterns": [five]},
    )
    assert (
        "5 purchases a month on Saturdays cannot fit every month: a month has only "
        "4 or 5 Saturdays (December 2026 has 4)." in said
    )
    assert "every Saturday" in said
    _m, _t, _draft = await saved(mcp, user, 1)
    said = await refused(
        m, token, "save_spending_patterns", {"patterns": [dict(five, line="my:Fuel")]}
    )
    assert "cannot fit every month" in said
    stored = (
        await connection.execute(
            text("SELECT count(*) FROM spending_patterns WHERE user_id = :u"),
            {"u": user.id},
        )
    ).scalar_one()
    assert stored == 0  # nothing kept: never four purchases instead of five


# --- 6. an acceptance holds only for the periods accepted ------------------------


def test_an_accepted_proposal_that_changed_is_proposed_again():
    from app.services.core.engine.spending_rhythm import OCCASIONAL
    from app.services.core.engine.spending_windows import (
        LineWindowInput,
        WindowSpec,
        line_windows,
    )

    accepted = (
        WindowSpec(date(2026, 12, 1), date(2026, 12, 14), D("90.00")),
        WindowSpec(date(2026, 12, 15), date(2026, 12, 31), D("90.00")),
    )

    def read(pay_days):
        return line_windows(
            LineWindowInput(
                line="my:Dining out",
                rhythm=OCCASIONAL,
                planned=D("180.00"),
                decision="accepted",
                user_specs=accepted,
                pay_days=pay_days,
            ),
            2026,
            12,
            date(2026, 12, 1),
        )

    same = read((1, 15))
    assert [w.status for w in same.windows] == ["accepted", "accepted"]
    assert same.stale_decision is False
    moved = read((5, 20))
    assert [
        (w.start.day, w.end.day, str(w.original_allocation)) for w in moved.windows
    ] == [
        (1, 4, "60.00"),
        (5, 19, "60.00"),
        (20, 31, "60.00"),
    ]
    assert [w.status for w in moved.windows] == ["proposed"] * 3  # before: accepted
    assert moved.stale_decision is True


async def test_new_paydays_ask_again_before_periods_count_as_accepted(mcp, seed):
    user = await person(mcp, seed, pay_frequency="twice_monthly", pay_days=[1, 15])
    m, token, _draft = await saved(mcp, user, 1, lines=(FUEL, DINING))
    accepted = await call(
        m, token, "set_spending_windows", {"line": "Dining out", "decision": "accept"}
    )
    assert [
        (w["local_start"], w["original_allocation"], w["status"])
        for w in accepted["windows"]
    ] == [
        ("2026-12-01", "90.00", "accepted"),
        ("2026-12-15", "90.00", "accepted"),
    ]
    await call(m, token, "update_financial_profile", {"pay_days": [5, 20]})
    month = await call(m, token, "get_calendar_month")
    assert periods(month, "my:Dining out") == [
        ("2026-12-01", "2026-12-04", "60.00", "proposed"),
        ("2026-12-05", "2026-12-19", "60.00", "proposed"),
        ("2026-12-20", "2026-12-31", "60.00", "proposed"),
    ]
    line = windows_line(month, "my:Dining out")
    assert (line["decision"], line["stale_decision"]) == (None, True)
    assert line["question"].startswith(
        "The periods the user accepted for Dining out changed (the plan or the "
        "paydays changed), so they are MITA's proposal again: ask before "
        "treating them as accepted."
    )
    now = await call(m, token, "get_spending_now")
    assert any(
        s.startswith("MITA suggests $60.00 for Dining out through Dec 4")
        for s in now["say"]
    )
    assert "changed since the user accepted them" in now["question"]
    # a renewed yes holds again
    again = await call(
        m, token, "set_spending_windows", {"line": "Dining out", "decision": "accept"}
    )
    assert {w["status"] for w in again["windows"]} == {"accepted"}
    month = await call(m, token, "get_calendar_month")
    assert windows_line(month, "my:Dining out")["stale_decision"] is False


# --- P-1: forget only the gross household income -----------------------------------


async def test_the_gross_income_alone_can_be_forgotten(mcp, seed, connection):
    user = await person(mcp, seed)
    m = mcp.at(dec(1))
    token = m.token(user)
    out = await call(
        m,
        token,
        "update_financial_profile",
        {"forget_household_gross_annual_income": True},
    )
    assert out["status"] == "updated"
    assert out["updated_fields"] == ["household_gross_annual_income"]
    profile = out["profile"]
    assert profile["household_gross_annual_income"] is None
    assert (profile["country"], profile["us_state"]) == ("US", "US-CA")
    assert profile["monthly_net_income"] == "5200.00"
    row = (
        await connection.execute(
            text(
                "SELECT household_gross_income_min, household_gross_income_max, "
                "household_gross_income_year, us_state FROM mcp_user_profiles "
                "WHERE user_id = :u"
            ),
            {"u": user.id},
        )
    ).one()
    assert tuple(row) == (None, None, None, "US-CA")
    assert out["notes"][0] == (
        "MITA forgot the household's gross annual income. The account, the "
        "country, the state, the monthly net income and the saved budgets are "
        "unchanged. MITA no longer places the household among the state's income "
        "fifths, and its US estimates no longer use an income group."
    )
    # once forgotten, nothing more to forget; and never both at once
    again = await call(
        m,
        token,
        "update_financial_profile",
        {"forget_household_gross_annual_income": True},
    )
    assert again["status"] == "unchanged"
    said = await refused(
        m,
        token,
        "update_financial_profile",
        {
            "forget_household_gross_annual_income": True,
            "household_gross_annual_income": "90000",
        },
    )
    assert "either" in said
    # the account still works; the budget is built without the income fifth
    draft = await preview(m, token)
    assert "no_gross_income" in str(draft)
    assert "78000" not in str(draft) and "78,000" not in str(draft)

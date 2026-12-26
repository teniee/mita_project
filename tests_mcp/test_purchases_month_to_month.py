"""A month counts its own purchases (2.13.2, owner brief 2026-12-23).

"I buy a $5 coffee every working day" is 23 purchases in December 2026, 21 in
January 2027 and 20 in February. The month a person reviewed in ChatGPT counted
them; the month the app opens by itself copied December's $115.00 for ever.

Two things a person may mean, and MITA keeps them apart:

* the price of one purchase and the days: every month costs what its own
  purchases cost;
* a limit for the month: the same amount every month, whatever the days add up
  to.

When one amount can be either and nobody said which, it stays as it is and MITA
asks. The number of purchases expected here is counted by ``bought``, a plain
look at the calendar, never by the code under test.

Fictional person: $3,600 a month after tax, $400 of savings, rent of $1,250.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.monthly_plan_service import ensure_month_plan, month_base_plan
from tests_mcp.test_described_spending import (
    COFFEE,
    SCHEDULES,
    WORKING_DAYS,
    call,
    key,
    line_of,
    on,
    person,
    preview,
    save,
    where_is,
)

D = Decimal
DECEMBER = (2026, 12)
JANUARY = (2027, 1)
FEBRUARY = (2027, 2)
# December 2026 to February 2028: short months, a leap February, two New Years
MONTHS = [DECEMBER] + [(2027, n) for n in range(1, 13)] + [(2028, 1), (2028, 2)]
WORKING_DAYS_IN = dict(
    zip(MONTHS, (23, 21, 20, 23, 22, 21, 22, 22, 22, 22, 21, 22, 23, 21, 21))
)
MATCHA = dict(COFFEE, line="Matcha")
LIMIT = "monthly_limit"
PURCHASES = "purchases"


def bought(said: str, year: int, month: int) -> int:
    """How many purchases of ``SCHEDULES[said]`` the month has."""
    days = [
        date(year, month, n + 1) for n in range(calendar.monthrange(year, month)[1])
    ]

    def every(test) -> int:
        return sum(1 for day in days if test(day))

    def fortnightly(first: date) -> int:
        dates, day = 0, first
        while day <= days[-1]:
            dates += day >= days[0]
            day += timedelta(days=14)
        return dates

    return {
        "every day": len(days),
        "Monday to Friday": every(lambda d: d.weekday() < 5),
        "Saturdays and Sundays": every(lambda d: d.weekday() > 4),
        "every Saturday": every(lambda d: d.weekday() == 5),
        # a number with no day: the same number every month
        "about once a week": 4,
        "four times a month": 4,
        # one purchase a week, on the last of the days named
        "once a week, Saturday or Sunday": every(lambda d: d.weekday() == 6),
        "every two weeks from Dec 4": fortnightly(date(2026, 12, 4)),
        "every two weeks from Jan 8": fortnightly(date(2027, 1, 8)),
        "on the 15th": 1,
        "on the 31st": 1,  # or the month's last day
        "on the 5th and the 20th": 2,
        "whenever": 0,
    }[said]


async def open_months(connection, user, *months):
    """The mobile app opens each month: ``{month: {line: {day: amount}}}``."""

    def run(sync_connection):
        out = {}
        with Session(
            bind=sync_connection, join_transaction_mode="create_savepoint"
        ) as db:
            for year, month in months:
                assert ensure_month_plan(db, user.id, year, month).source == "rollover"
                lines = {}
                for (day, line), amount in month_base_plan(
                    db, user.id, year, month
                ).items():
                    lines.setdefault(line, {})[day] = amount
                out[year, month] = lines
        return out

    return await connection.run_sync(run)


def total(lines, line) -> Decimal:
    return sum(lines.get(line, {}).values(), D("0.00"))


async def stored(connection, user, year, month):
    """Every column of every plan row of a month."""
    rows = await connection.execute(
        text(
            "SELECT to_jsonb(d) FROM daily_plan d WHERE user_id = :u AND date >= :a "
            "AND date < :b ORDER BY date, category"
        ),
        {
            "u": user.id,
            "a": on(year, month, 1).replace(hour=0),
            "b": on(year + month // 12, month % 12 + 1, 1).replace(hour=0),
        },
    )
    return [row[0] for row in rows]


async def bills_and_profile(connection, user):
    """What nobody but the user changes: payments, savings target, income."""
    found = []
    for table, column in (
        ("scheduled_expenses", "user_id"),
        ("users", "id"),
        ("spending_patterns", "user_id"),
        ("mcp_budget_lines", "user_id"),
    ):
        rows = await connection.execute(
            text(f"SELECT to_jsonb(t) FROM {table} t WHERE {column} = :u ORDER BY 1"),
            {"u": user.id},
        )
        found.append((table, [row[0] for row in rows]))
    return found


def meaning(draft, line):
    return line_of(draft, line)["amount_is"]


# --- the owner's example ------------------------------------------------------------


async def test_a_five_dollar_coffee_costs_what_each_months_working_days_cost(
    mcp, seed, connection
):
    m, token, user = await person(mcp, seed)
    december = await preview(m, token, spending_patterns=[COFFEE])
    assert where_is(december, "coffee") == ("budgeted", "115.00")
    await save(m, token, december)
    months = await open_months(connection, user, *MONTHS[1:])
    assert [str(total(months[ym], "coffee")) for ym in (JANUARY, FEBRUARY)] == [
        "105.00",
        "100.00",
    ]
    for (year, month), lines in months.items():
        coffee = lines["coffee"]
        assert len(coffee) == WORKING_DAYS_IN[year, month]
        assert set(coffee.values()) == {D("5.00")}, (year, month)
        assert all(day.weekday() < 5 for day in coffee)
        # and nothing else about the month moved
        assert total(lines, "savings goal based") == D("400.00")
        assert [total(lines, line) for line in lines if line.startswith("bill:")] == [
            D("1250.00")
        ]
        assert set(lines) == {
            "coffee",
            "savings goal based",
            *(x for x in lines if x.startswith("bill:")),
        }


async def test_chatgpt_and_the_app_give_the_same_january(mcp, seed, connection):
    """The month the app opened, on every surface, and in the month a person
    reviews after it."""
    m, token, user = await person(mcp, seed)
    await save(m, token, await preview(m, token, spending_patterns=[COFFEE]))
    reviewed = await preview(m, token, month="2027-01")
    assert where_is(reviewed, "coffee") == ("budgeted", "105.00")
    await open_months(connection, user, JANUARY)
    later = mcp.at(on(2027, 1, 1))
    token = later.token(user)
    status = await call(later, token, "get_budget_status")
    assert line_of(status, "coffee")["planned"] == "105.00"
    month = await call(later, token, "get_calendar_month")
    assert line_of(month, "coffee")["planned"] == "105.00"
    dated = [
        item["planned"]
        for day in month["days"]
        for item in day["purchases"]
        if item["category"] == "coffee"
    ]
    assert dated == ["5.00"] * 21
    now = await call(later, token, "get_spending_now")
    assert ("coffee", "5.00") in {(i["line"], i["amount"]) for i in now["items"]}
    again = await preview(later, token)
    assert again["existing_plan"] and again["changes"] == []
    assert where_is(again, "coffee") == ("budgeted", "105.00")


async def test_a_limit_of_115_a_month_stays_115(mcp, seed, connection):
    """The same coffee, the same price, the same days, and the user's word that
    $115 is what they allow themselves a month."""
    m, token, user = await person(mcp, seed)
    limit = dict(label="Coffee", amount="115.00", replaces=["coffee"], amount_is=LIMIT)
    draft = await preview(m, token, budget_lines=[limit], spending_patterns=[COFFEE])
    assert (line_of(draft, "my:Coffee")["amount"], meaning(draft, "my:Coffee")) == (
        "115.00",
        LIMIT,
    )
    assert not any("?" in w and "Coffee" in w for w in draft["warnings"])
    await save(m, token, draft)
    january = await preview(m, token, month="2027-01")
    assert line_of(january, "my:Coffee")["amount"] == "115.00"
    assert january["carried_over"]["question"] is None
    assert [x["reading"] for x in january["carried_over"]["lines"]] == [LIMIT]
    months = await open_months(connection, user, *MONTHS[1:])
    for (year, month), lines in months.items():
        assert total(lines, "my:Coffee") == D("115.00")
        assert len(lines["my:Coffee"]) == WORKING_DAYS_IN[year, month]
    # still the user's limit a year later, and nobody asks again
    later = mcp.at(on(2028, 2, 1))
    leap = await preview(later, later.token(user))
    assert (line_of(leap, "my:Coffee")["amount"], meaning(leap, "my:Coffee")) == (
        "115.00",
        LIMIT,
    )
    assert not any("?" in w and "Coffee" in w for w in leap["warnings"])


async def test_a_line_of_the_users_own_counts_its_purchases_too(mcp, seed, connection):
    m, token, user = await person(mcp, seed)
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Matcha", "amount_is": PURCHASES}],
        spending_patterns=[MATCHA],
    )
    line = line_of(draft, "my:Matcha")
    assert (line["amount"], line["amount_is"]) == ("115.00", PURCHASES)
    assert line["amount_basis"]["basis"] == "planned_pattern"
    assert not any("?" in w and "Matcha" in w for w in draft["warnings"])
    await save(m, token, draft)
    january = await preview(m, token, month="2027-01")
    assert line_of(january, "my:Matcha")["amount"] == "105.00"
    [carried] = january["carried_over"]["lines"]
    assert (carried["reading"], carried["amount"], carried["amount_before"]) == (
        PURCHASES,
        "105.00",
        "115.00",
    )
    assert january["carried_over"]["question"] is None
    told = " ".join(january["warnings"])
    assert "Matcha $105.00" in told and "$115.00" in told
    months = await open_months(connection, user, *MONTHS[1:])
    for (year, month), lines in months.items():
        count = WORKING_DAYS_IN[year, month]
        assert total(lines, "my:Matcha") == 5 * count, (year, month)
        assert len(lines["my:Matcha"]) == count


# --- one amount that can be either ------------------------------------------------


async def test_an_amount_that_can_be_either_is_kept_and_asked_about(
    mcp, seed, connection
):
    """$115.00 is what 23 matchas cost and may as well be a limit. MITA picks
    neither: the amount stays, and it asks until the user has said."""
    m, token, user = await person(mcp, seed)
    line = {"label": "Matcha", "amount": "115.00"}
    draft = await preview(m, token, budget_lines=[line], spending_patterns=[MATCHA])
    assert (line_of(draft, "my:Matcha")["amount"], meaning(draft, "my:Matcha")) == (
        "115.00",
        "not_said",
    )
    [asked] = [w for w in draft["warnings"] if "Matcha" in w and "?" in w]
    # both readings, with January as the difference it makes
    assert "$115.00" in asked and "$105.00" in asked and "amount_is" in asked
    await save(m, token, draft)

    january = await preview(m, token, month="2027-01")
    assert line_of(january, "my:Matcha")["amount"] == "115.00"
    [carried] = january["carried_over"]["lines"]
    assert carried["reading"] == "unclear"
    assert "Matcha" in january["carried_over"]["question"]
    assert sum("Matcha" in w and "?" in w for w in january["warnings"]) == 1

    # the app never picks either, and does not make a limit of its own copy
    months = await open_months(connection, user, JANUARY, FEBRUARY)
    assert {str(total(x, "my:Matcha")) for x in months.values()} == {"115.00"}
    later = mcp.at(on(2027, 2, 1))
    token = later.token(user)
    february = await preview(later, token)
    assert meaning(february, "my:Matcha") == "not_said"
    assert any("Matcha" in w and "$100.00" in w for w in february["warnings"])

    counted = await preview(
        later, token, budget_lines=[{"label": "Matcha", "amount_is": PURCHASES}]
    )
    assert line_of(counted, "my:Matcha")["amount"] == "100.00"
    assert [(c["category"], c["before"], c["after"]) for c in counted["changes"]] == [
        ("my:Matcha", "115.00", "100.00")
    ]
    limit = await preview(later, token, budget_lines=[dict(line, amount_is=LIMIT)])
    assert (line_of(limit, "my:Matcha")["amount"], limit["changes"]) == ("115.00", [])
    # the answer is saved although no amount changes
    assert (await save(later, token, limit))["status"] == "replaced"
    assert (await save(later, token, limit))["status"] == "already_saved"
    march = await preview(later, token, month="2027-03")
    assert meaning(march, "my:Matcha") == LIMIT
    assert not any("Matcha" in w and "?" in w for w in march["warnings"])
    [opened] = (await open_months(connection, user, (2027, 3))).values()
    assert total(opened, "my:Matcha") == D("115.00")


async def test_an_amount_that_is_not_the_purchases_is_a_limit(mcp, seed, connection):
    """$90 for matcha that would cost $115: nobody has to ask what that is."""
    m, token, user = await person(mcp, seed)
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Matcha", "amount": "90.00"}],
        spending_patterns=[MATCHA],
    )
    assert line_of(draft, "my:Matcha")["amount"] == "90.00"
    assert not any("Matcha" in w and "?" in w for w in draft["warnings"])
    await save(m, token, draft)
    january = await preview(m, token, month="2027-01")
    assert [x["reading"] for x in january["carried_over"]["lines"]] == [LIMIT]
    months = await open_months(connection, user, *MONTHS[1:])
    assert {str(total(x, "my:Matcha")) for x in months.values()} == {"90.00"}


@pytest.mark.parametrize(
    "said", ["about once a week", "four times a month", "on the 15th", "on the 31st"]
)
async def test_nothing_is_asked_when_every_month_costs_the_same(mcp, seed, said):
    """Four haircuts a month are four in every month: limit or price, it is the
    same money, so there is nothing to ask."""
    m, token, _ = await person(mcp, seed)
    pattern, purchases = SCHEDULES[said]
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Barber", "amount": str(D("20.00") * purchases)}],
        spending_patterns=[dict(pattern, line="Barber", typical_amount="20.00")],
    )
    assert not any("amount_is" in w for w in draft["warnings"])


async def test_a_month_saved_before_mita_asked_is_asked_about_too(
    mcp, seed, connection
):
    """A budget saved by 2.13.1 says nothing of what its amounts mean: the same
    doubt, and the same question in the month after it."""
    m, token, user = await person(mcp, seed)
    await save(
        m,
        token,
        await preview(
            m,
            token,
            budget_lines=[{"label": "Matcha", "amount": "115.00"}],
            spending_patterns=[MATCHA, COFFEE],
        ),
    )
    await connection.execute(
        text(
            "UPDATE daily_plan SET plan_json = plan_json - '_mita_amount_v1' "
            "WHERE user_id = :u"
        ),
        {"u": user.id},
    )
    january = await preview(m, token, month="2027-01")
    assert meaning(january, "my:Matcha") == "not_said"
    assert line_of(january, "my:Matcha")["amount"] == "115.00"
    months = await open_months(connection, user, JANUARY, FEBRUARY)
    assert {str(total(x, "my:Matcha")) for x in months.values()} == {"115.00"}
    # MITA's own line was never the user's limit: it counts
    assert [str(total(months[x], "coffee")) for x in (JANUARY, FEBRUARY)] == [
        "105.00",
        "100.00",
    ]


# --- every schedule, every length of month ------------------------------------------


def lines_for(said_and_price, **extra):
    """One line of the user's own for each schedule."""
    labels, patterns = [], []
    for number, (said, price) in enumerate(said_and_price):
        name = f"Line {number}"
        labels.append((name, said, D(price)))
        patterns.append(dict(SCHEDULES[said][0], line=name, typical_amount=price))
    return labels, patterns


async def test_every_schedule_in_every_month_of_a_leap_year(mcp, seed, connection):
    """Thirteen lines of the user's own that count their purchases, from
    December 2026 to February 2028: each month, each line, to the cent."""
    m, token, user = await person(mcp, seed, income="9000.00")
    prices = [f"{4 + n}.{n:02d}" for n in range(len(SCHEDULES))]
    labels, patterns = lines_for(zip(SCHEDULES, prices))
    lines = []
    for name, said, price in labels:
        if bought(said, *DECEMBER):
            lines.append({"label": name, "amount_is": PURCHASES})
        else:
            # "whenever", and "from January 8": nothing to count in December
            lines.append({"label": name, "amount": "40.00"})
    draft = await preview(m, token, budget_lines=lines, spending_patterns=patterns)
    await save(m, token, draft)
    months = await open_months(connection, user, *MONTHS[1:])
    for name, said, price in labels:
        line = f"my:{name}"
        count = bought(said, *DECEMBER)
        first = price * count if count else D("40.00")
        assert D(line_of(draft, line)["amount"]) == first, said
        for ym, opened in months.items():
            count = bought(said, *ym)
            expected = price * count if bought(said, *DECEMBER) else D("40.00")
            assert total(opened, line) == expected, (said, ym)
            if count:
                assert len(opened[line]) == count, (said, ym)


@pytest.mark.parametrize("part", [0, 1])
async def test_mitas_lines_on_every_schedule_in_every_month(
    mcp, seed, connection, part
):
    m, token, user = await person(mcp, seed, income="9000.00")
    codes = [
        "coffee",
        "groceries",
        "dining out",
        "transport gas",
        "clothing",
        "hobbies",
        "flights",
    ]
    mine = dict(zip(codes, sorted(SCHEDULES)[part::2]))
    patterns = [
        dict(SCHEDULES[said][0], line=line, typical_amount="7.25")
        for line, said in mine.items()
    ]
    draft = await preview(m, token, spending_patterns=patterns)
    await save(m, token, draft)
    months = await open_months(connection, user, *MONTHS[1:])
    for line, said in mine.items():
        shown = where_is(draft, line)
        for ym, opened in months.items():
            count = bought(said, *ym)
            if shown is None or shown[0] != "budgeted":
                assert line not in opened, (line, said)
            elif count:
                assert total(opened, line) == D("7.25") * count, (line, said, ym)
                assert len(opened[line]) == count
            else:
                assert total(opened, line) == D(shown[1]), (line, said, ym)


@pytest.mark.parametrize(
    "days, purchases",
    [
        # (February 2027, February 2028, March 2027)
        ([29], (1, 1, 1)),
        ([15, 31], (2, 2, 2)),
        # two of the user's days are the last day of a short February: one
        # date, so one purchase, the way the calendar shows it
        ([28, 31], (1, 2, 2)),
    ],
)
async def test_the_last_days_of_a_short_month(mcp, seed, connection, days, purchases):
    m, token, user = await person(mcp, seed)
    pattern = dict(
        line="Barber",
        kind="planned",
        frequency="dates",
        days_of_month=days,
        typical_amount="20.00",
    )
    line = {"label": "Barber", "amount_is": PURCHASES}
    draft = await preview(m, token, budget_lines=[line], spending_patterns=[pattern])
    await save(m, token, draft)
    months = await open_months(connection, user, *MONTHS[1:])
    for ym, count in zip(((2027, 2), (2028, 2), (2027, 3)), purchases):
        assert total(months[ym], "my:Barber") == 20 * count, ym
        assert len(months[ym]["my:Barber"]) == count


async def test_every_two_weeks_across_the_new_year(mcp, seed, connection):
    """Dec 4 and 18, then January 1, 15 and 29: three purchases, not two."""
    m, token, user = await person(mcp, seed)
    haircut = dict(
        line="Barber",
        kind="planned",
        frequency="biweekly",
        next_date="2026-12-04",
        typical_amount="30.00",
    )
    line = {"label": "Barber", "amount_is": PURCHASES}
    draft = await preview(m, token, budget_lines=[line], spending_patterns=[haircut])
    assert line_of(draft, "my:Barber")["amount"] == "60.00"
    await save(m, token, draft)
    [january] = (await open_months(connection, user, JANUARY)).values()
    assert january["my:Barber"] == {
        date(2027, 1, 1): D("30.00"),
        date(2027, 1, 15): D("30.00"),
        date(2027, 1, 29): D("30.00"),
    }


async def test_a_skipped_month_is_counted_from_the_schedule(mcp, seed, connection):
    """Nobody opened January: February is not twenty days of January's money."""
    m, token, user = await person(mcp, seed)
    await save(m, token, await preview(m, token, spending_patterns=[COFFEE]))
    [february] = (await open_months(connection, user, FEBRUARY)).values()
    assert total(february, "coffee") == D("100.00")


# --- what a new month never touches ---------------------------------------------------


async def test_saved_months_savings_and_bills_are_left_alone(mcp, seed, connection):
    m, token, user = await person(mcp, seed)
    await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": "Car loan",
            "amount": "210.00",
            "category": "transportation",
            "recurrence": "monthly",
            "day_of_month": 31,
            "idempotency_key": key(),
        },
    )
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Matcha", "amount_is": PURCHASES}],
        spending_patterns=[MATCHA, COFFEE],
    )
    await save(m, token, draft)
    coffee = {
        "amount": "5.00",
        "budget_line": "Coffee",
        "date": "2026-12-01",
        "idempotency_key": key(),
    }
    await call(m, token, "add_transaction", coffee)
    # January saved by the user: their own figures, whatever December says
    january = await preview(
        m,
        token,
        month="2027-01",
        budget_lines=[{"label": "Matcha", "amount": "115.00", "amount_is": LIMIT}],
    )
    await save(m, token, january)
    before = [await stored(connection, user, *ym) for ym in (DECEMBER, JANUARY)]
    theirs = await bills_and_profile(connection, user)
    months = await open_months(connection, user, FEBRUARY, (2027, 3))
    assert [await stored(connection, user, *ym) for ym in (DECEMBER, JANUARY)] == before
    assert await bills_and_profile(connection, user) == theirs
    for ym, lines in months.items():
        assert total(lines, "savings goal based") == D("400.00")
        assert sorted(
            str(total(lines, line)) for line in lines if line.startswith("bill:")
        ) == ["1250.00", "210.00"]
        assert total(lines, "my:Matcha") == D("115.00")  # January's limit
        assert total(lines, "coffee") == 5 * WORKING_DAYS_IN[ym]


async def loan_from_january_5(m, token, amount):
    loan = {
        "name": "Loan",
        "amount": amount,
        "category": "other",
        "recurrence": "monthly",
        "first_date": "2027-01-05",
        "idempotency_key": key(),
    }
    await call(m, token, "add_recurring_expense", loan)
    saved = await call(m, token, "get_recurring_expenses")
    [ref] = [
        x["obligation_ref"]
        for x in saved["scheduled_recurring"]
        if x["merchant"] == "Loan"
    ]
    return ref


async def test_a_first_payment_has_its_line_in_the_next_month(mcp, seed, connection):
    """No regular payment in December, a loan from January 5. The January the
    app opened had no line for it and held its $1,250 out of the other lines'
    money, though the income covers both: 365.00 left instead of 1,605.00."""
    m, token, user = await person(mcp, seed, rent=None)
    rest = [{"label": "Everything else", "amount": "1500.00"}]
    draft = await preview(m, token, budget_lines=rest, spending_patterns=[COFFEE])
    await save(m, token, draft)
    await loan_from_january_5(m, token, "1250.00")
    reviewed = await preview(m, token, month="2027-01")
    [january] = (await open_months(connection, user, JANUARY)).values()
    [loan] = [days for line, days in january.items() if line.startswith("bill:")]
    assert loan == {date(2027, 1, 5): D("1250.00")}
    whole = sum((total(january, line) for line in january), D(0))
    assert whole == D(reviewed["plan_total"]) == D("3255.00")
    later = mcp.at(on(2027, 1, 2))
    token = later.token(user)
    summary = (await call(later, token, "get_calendar_month"))["summary"]
    assert summary["commitments_reserved"] == "1250.00"
    assert summary["left_to_spend"] == "1605.00"


@pytest.mark.parametrize(
    "rent, everything_else, left",
    [(None, "3200.00", "2200.00"), ("1250.00", "1950.00", "950.00")],
)
async def test_a_new_payment_is_never_promised_as_money_to_spend(
    mcp, seed, connection, rent, everything_else, left
):
    """December uses the whole income, and a loan of $1,000 begins in January.
    MITA lowers nothing by itself; what is left to spend is what the income
    leaves after the savings and every payment, the new one too, before it is
    paid and after."""
    m, token, user = await person(mcp, seed, rent=rent)
    rest = [{"label": "Everything else", "amount": everything_else}]
    draft = await preview(m, token, budget_lines=rest)
    assert draft["unallocated"] == "0.00"
    await save(m, token, draft)
    loan = await loan_from_january_5(m, token, "1000.00")
    [january] = (await open_months(connection, user, JANUARY)).values()
    assert total(january, "my:Everything else") == D(everything_else)
    assert total(january, "savings goal based") == D("400.00")
    later = mcp.at(on(2027, 1, 5))
    token = later.token(user)

    async def left_to_spend():
        month = await call(later, token, "get_calendar_month")
        now = await call(later, token, "get_spending_now")
        assert now["left_to_spend_this_month"] == month["summary"]["left_to_spend"]
        return month["summary"]["left_to_spend"]

    assert await left_to_spend() == left
    refused = await later.call(token, "preview_monthly_budget", {})
    assert refused.is_error and "1000.00 over" in refused.content[0].text
    paid = {
        "amount": "1000.00",
        "category": "other",
        "date": "2027-01-05",
        "obligation_ref": loan,
        "idempotency_key": key(),
    }
    await call(later, token, "add_transaction", paid)
    assert await left_to_spend() == left


async def test_a_month_that_is_there_is_never_counted_again(mcp, seed, connection):
    """January opened by 2.13.1 holds $115.00. It is the user's month now: the
    fix waits for February."""
    m, token, user = await person(mcp, seed)
    await save(m, token, await preview(m, token, spending_patterns=[COFFEE]))
    await open_months(connection, user, JANUARY)
    old = {"u": user.id, "a": on(2027, 1, 1).replace(hour=0)}
    for change in (
        "UPDATE daily_plan SET plan_json = plan_json - '_mita_amount_v1' "
        "WHERE user_id = :u AND date >= :a",
        "UPDATE daily_plan SET planned_amount = 15.00, daily_budget = 15.00 "
        "WHERE user_id = :u AND category = 'coffee' AND date = :a",
    ):
        await connection.execute(text(change), old)
    before = await stored(connection, user, *JANUARY)

    def read_again(sync_connection):
        with Session(
            bind=sync_connection, join_transaction_mode="create_savepoint"
        ) as db:
            result = ensure_month_plan(db, user.id, *JANUARY)
            assert (result.source, result.created) == ("existing", False)

    await connection.run_sync(read_again)
    assert await stored(connection, user, *JANUARY) == before
    [february] = (await open_months(connection, user, FEBRUARY)).values()
    assert total(february, "coffee") == D("100.00")


async def test_spending_too_much_is_not_an_amount_somebody_changed(
    mcp, seed, connection
):
    """$90 of coffee on December 1: MITA covers it from other budgets and the
    rows of both lines move. What was budgeted is still 23 purchases."""
    m, token, user = await person(mcp, seed)
    groceries = dict(
        line="groceries",
        kind="planned",
        frequency="weekly",
        weekdays=["saturday"],
        typical_amount="80.00",
    )
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Matcha", "amount_is": PURCHASES}],
        spending_patterns=[MATCHA, COFFEE, groceries],
    )
    await save(m, token, draft)
    for line, amount in (("Coffee", "90.00"), ("Coffee", "60.00"), ("Matcha", "70")):
        spent = {
            "amount": amount,
            "budget_line": line,
            "date": "2026-12-01",
            "idempotency_key": key(),
        }
        await call(m, token, "add_transaction", spent)
    [january] = (await open_months(connection, user, JANUARY)).values()
    assert total(january, "coffee") == total(january, "my:Matcha") == D("105.00")
    assert total(january, "groceries") == D("400.00")  # five Saturdays, not four


async def test_an_amount_the_user_changed_in_the_app_is_theirs(mcp, seed, connection):
    """The app's API can change one day of a plan. The line is then no longer
    what MITA counted: the new month carries it as it is."""
    from app.services.calendar_service_real import update_day_entry

    m, token, user = await person(mcp, seed)
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Matcha", "amount_is": PURCHASES}],
        spending_patterns=[MATCHA, COFFEE],
    )
    await save(m, token, draft)

    def edit(sync_connection):
        with Session(
            bind=sync_connection, join_transaction_mode="create_savepoint"
        ) as db:
            for line in ("coffee", "my:Matcha"):
                update_day_entry(db, user.id, date(2026, 12, 3), {line: "20.00"})

    await connection.run_sync(edit)
    [january] = (await open_months(connection, user, JANUARY)).values()
    assert total(january, "coffee") == D("130.00")
    assert total(january, "my:Matcha") == D("130.00")


async def test_what_the_user_says_later_counts_from_the_next_month(
    mcp, seed, connection
):
    """The coffee now costs $6, said after December was saved: December stays,
    January counts 21 x $6."""
    m, token, user = await person(mcp, seed)
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Matcha", "amount_is": PURCHASES}],
        spending_patterns=[MATCHA, COFFEE],
    )
    await save(m, token, draft)
    december = await stored(connection, user, *DECEMBER)
    dearer = [dict(x, typical_amount="6.00") for x in (COFFEE, MATCHA)]
    await call(m, token, "save_spending_patterns", {"patterns": dearer})
    [january] = (await open_months(connection, user, JANUARY)).values()
    assert total(january, "coffee") == total(january, "my:Matcha") == D("126.00")
    assert await stored(connection, user, *DECEMBER) == december


async def test_no_more_days_means_the_amount_stays(mcp, seed, connection):
    """ "I buy matcha whenever now": nothing left to count, so the money the
    line had is its limit."""
    m, token, user = await person(mcp, seed)
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Matcha", "amount_is": PURCHASES}],
        spending_patterns=[MATCHA],
    )
    await save(m, token, draft)
    whenever = dict(line="Matcha", kind="flexible")
    await call(m, token, "save_spending_patterns", {"patterns": [whenever]})
    [january] = (await open_months(connection, user, JANUARY)).values()
    assert total(january, "my:Matcha") == D("115.00")
    # said again with a price later, it is not silently counted: it was a limit
    await call(m, token, "save_spending_patterns", {"patterns": [MATCHA]})
    [february] = (await open_months(connection, user, FEBRUARY)).values()
    assert total(february, "my:Matcha") == D("115.00")


async def test_a_month_without_a_purchase_keeps_the_line(mcp, seed, connection):
    """Haircuts every two weeks, the next one on February 5: January has none.
    The line is not lost, and February counts again."""
    m, token, user = await person(mcp, seed)
    haircut = dict(
        line="Barber",
        kind="planned",
        frequency="biweekly",
        next_date="2026-12-04",
        typical_amount="30.00",
    )
    line = {"label": "Barber", "amount_is": PURCHASES}
    draft = await preview(m, token, budget_lines=[line], spending_patterns=[haircut])
    await save(m, token, draft)
    moved = dict(haircut, next_date="2027-02-05")
    await call(m, token, "save_spending_patterns", {"patterns": [moved]})
    months = await open_months(
        connection, user, JANUARY, FEBRUARY, (2027, 3), (2027, 4)
    )
    assert total(months[JANUARY], "my:Barber") == D("60.00")
    assert list(months[FEBRUARY]["my:Barber"]) == [
        date(2027, 2, 5),
        date(2027, 2, 19),
    ]
    assert total(months[FEBRUARY], "my:Barber") == D("60.00")
    assert total(months[2027, 3], "my:Barber") == D("60.00")
    # April 2, 16 and 30: still counted after the month without one
    assert total(months[2027, 4], "my:Barber") == D("90.00")


# --- not enough money --------------------------------------------------------------------


async def test_a_longer_month_takes_nothing_from_what_the_user_set(
    mcp, seed, connection
):
    """February's 20 coffees fit; March has 23 and only $8 is free. Savings,
    the rent and the user's limit are not touched, and the plan stays within
    the income: MITA's own line gets what there is."""
    m, token, user = await person(
        mcp, seed, income="1808.00", rent="1250.00", start=on(2027, 2, 1)
    )
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Cat food", "amount": "50.00", "amount_is": LIMIT}],
        spending_patterns=[COFFEE],
    )
    assert where_is(draft, "coffee") == ("budgeted", "100.00")
    assert draft["unallocated"] == "8.00"
    await save(m, token, draft)
    months = await open_months(connection, user, (2027, 3), (2027, 4))
    march = months[2027, 3]
    assert total(march, "coffee") == D("108.00")  # 23 x $5.00 would be 115.00
    assert len(march["coffee"]) == 23
    for lines in months.values():
        assert total(lines, "savings goal based") == D("400.00")
        assert total(lines, "my:Cat food") == D("50.00")
        assert sum(total(lines, line) for line in lines) <= D("1808.00")
    # April's 22 cost $110.00: still not more than there is
    assert total(months[2027, 4], "coffee") == D("108.00")


async def test_the_users_own_line_comes_first_when_money_is_short(
    mcp, seed, connection
):
    """March has 23 working days: $115.00 each, and $212 for both. The user's
    own line is what the user said, MITA's gives way - in the month the app
    opens as in the one a person reviews (until the owner's decision of
    2026-12-23 the app's March gave the user's line $112.00)."""
    m, token, user = await person(
        mcp, seed, income="1862.00", rent="1250.00", start=on(2027, 2, 1)
    )
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Matcha", "amount_is": PURCHASES}],
        spending_patterns=[MATCHA, dict(COFFEE, typical_amount="5.00")],
    )
    assert line_of(draft, "my:Matcha")["amount"] == "100.00"
    assert where_is(draft, "coffee") == ("budgeted", "100.00")
    assert draft["unallocated"] == "12.00"
    await save(m, token, draft)
    reviewed = await preview(m, token, month="2027-03")
    assert line_of(reviewed, "my:Matcha")["amount"] == "115.00"
    assert where_is(reviewed, "coffee") == ("budgeted", "97.00")
    [march] = (await open_months(connection, user, (2027, 3))).values()
    assert total(march, "my:Matcha") == D("115.00")
    assert total(march, "coffee") == D("97.00")


async def test_without_an_income_nothing_grows(mcp, seed, connection):
    """MITA no longer knows the income: fewer purchases may cost less, more
    never take money nobody can show is there."""
    m, token, user = await person(mcp, seed, start=on(2027, 2, 1))
    await save(m, token, await preview(m, token, spending_patterns=[COFFEE]))
    await connection.execute(
        text("UPDATE users SET monthly_income = NULL WHERE id = :u"), {"u": user.id}
    )
    [march] = (await open_months(connection, user, (2027, 3))).values()
    assert total(march, "coffee") == D("100.00")


async def test_a_longer_month_that_does_not_fit_says_what_is_missing(
    mcp, seed, connection
):
    """MITA names the parts and lowers nothing, in a preview and in the March
    the app opens: until the owner's decision of 2026-12-23 that one held
    $105.00 for purchases of $115.00 and said it was on track."""
    m, token, user = await person(
        mcp, seed, income="1755.00", rent="1250.00", start=on(2027, 2, 1)
    )
    draft = await preview(
        m,
        token,
        budget_lines=[{"label": "Matcha", "amount_is": PURCHASES}],
        spending_patterns=[MATCHA],
    )
    await save(m, token, draft)
    refused = await m.call(token, "preview_monthly_budget", {"month": "2027-03"})
    assert refused.is_error
    told = refused.content[0].text
    assert "10.00 over" in told
    # nobody set $115.00: it is what March's purchases cost
    assert "Matcha $115.00 (23 purchases at $5.00)" in told
    [march] = (await open_months(connection, user, (2027, 3))).values()
    assert set(march["my:Matcha"].values()) == {D("5.00")}
    later = mcp.at(on(2027, 3, 1))
    month = await call(later, later.token(user), "get_budget_forecast")
    assert month["income_shortfall"]["missing"] == "10.00"
    assert month["left_to_spend"] == "105.00"  # 1,755 - 1,250 - 400
    assert month["status"] == "warning"


# --- what ChatGPT may send --------------------------------------------------------------


async def refusal(m, token, **arguments):
    result = await m.call(token, "preview_monthly_budget", arguments)
    assert result.is_error, result.content[0].text
    return result.content[0].text


async def test_purchases_need_a_price_and_days(mcp, seed):
    m, token, _ = await person(mcp, seed)
    line = {"label": "Matcha", "amount_is": PURCHASES}
    without_price = {k: v for k, v in MATCHA.items() if k != "typical_amount"}
    whenever = dict(line="Matcha", kind="flexible", typical_amount="5.00")
    for patterns in ([], [without_price], [whenever]):
        said = await refusal(m, token, budget_lines=[line], spending_patterns=patterns)
        assert "Matcha" in said and "typical_amount" in said
    # said earlier, in another conversation: enough
    await call(m, token, "save_spending_patterns", {"patterns": [MATCHA]})
    draft = await preview(m, token, budget_lines=[line])
    assert line_of(draft, "my:Matcha")["amount"] == "115.00"


async def test_an_amount_that_contradicts_the_purchases_is_a_question(mcp, seed):
    """ChatGPT counted 22 days itself: MITA picks neither figure."""
    m, token, _ = await person(mcp, seed)
    line = {"label": "Matcha", "amount": "110.00", "amount_is": PURCHASES}
    said = await refusal(m, token, budget_lines=[line], spending_patterns=[MATCHA])
    assert "$110.00" in said and "$115.00" in said and "23" in said
    exact = await preview(
        m, token, budget_lines=[dict(line, amount="115.00")], spending_patterns=[MATCHA]
    )
    assert line_of(exact, "my:Matcha")["amount"] == "115.00"


async def test_a_line_needs_an_amount_or_its_purchases(mcp, seed):
    m, token, _ = await person(mcp, seed)
    for line in ({"label": "Matcha"}, {"label": "Matcha", "amount_is": LIMIT}):
        said = await refusal(m, token, budget_lines=[line], spending_patterns=[MATCHA])
        assert "Matcha" in said and "amount" in said


async def test_make_it_a_limit_asks_which_amount(mcp, seed):
    """Matcha counted its purchases: $115.00 in December, $105.00 in January.
    "Make it a limit", said about January, names neither."""
    m, token, _ = await person(mcp, seed)
    line = {"label": "Matcha", "amount_is": PURCHASES}
    draft = await preview(m, token, budget_lines=[line], spending_patterns=[MATCHA])
    await save(m, token, draft)
    limit = {"label": "Matcha", "amount_is": LIMIT}
    said = await refusal(m, token, month="2027-01", budget_lines=[limit])
    assert "$115.00" in said and "$105.00" in said and "limit" in said
    # in December there is one figure, and with a figure there is no question
    december = await preview(m, token, budget_lines=[limit])
    for amount in ("115.00", "105.00"):
        january = await preview(
            m, token, month="2027-01", budget_lines=[dict(limit, amount=amount)]
        )
        line = line_of(january, "my:Matcha")
        assert (line["amount"], line["amount_is"]) == (amount, LIMIT)
    line = line_of(december, "my:Matcha")
    assert (line["amount"], line["amount_is"]) == ("115.00", LIMIT)


async def test_a_line_for_one_month_is_counted_and_not_asked_about(
    mcp, seed, connection
):
    """An Advent treat every working day of December: no other month follows,
    so whether it is a limit makes no difference."""
    m, token, user = await person(mcp, seed)
    treat = dict(MATCHA, line="Advent treat")
    for line in (
        {"label": "Advent treat", "amount": "115.00"},
        {"label": "Advent treat", "amount_is": PURCHASES},
    ):
        draft = await preview(
            m,
            token,
            budget_lines=[dict(line, only_this_month=True)],
            spending_patterns=[treat],
        )
        assert line_of(draft, "my:Advent treat")["amount"] == "115.00"
        assert not any("amount_is" in w for w in draft["warnings"])
    await save(m, token, draft)
    [january] = (await open_months(connection, user, JANUARY)).values()
    assert "my:Advent treat" not in january


async def test_one_question_about_a_plan_begun_late(mcp, seed):
    """First saved on December 18: a whole month or its rest, a limit or that
    month's purchases. January asks once, not once for each doubt."""
    m, token, _ = await person(mcp, seed, start=on(2026, 12, 18))
    lines = [
        {"label": "Matcha", "amount": "115.00"},
        {"label": "Cat food", "amount": "30.00"},
        {"label": "Tea", "amount": "46.00", "amount_is": LIMIT},
    ]
    tea = dict(MATCHA, line="Tea", typical_amount="2.00")
    draft = await preview(m, token, budget_lines=lines, spending_patterns=[MATCHA, tea])
    await save(m, token, draft)
    january = await preview(m, token, month="2027-01")
    readings = {
        x["category_label"]: x["reading"] for x in january["carried_over"]["lines"]
    }
    # what the user said about Tea stands against MITA's doubt about the plan
    assert readings == {"Matcha": "unclear", "Cat food": "unclear", "Tea": LIMIT}
    question = january["carried_over"]["question"]
    assert "Matcha" in question and "Cat food" in question and "Tea" not in question
    assert sum("Matcha" in w and "?" in w for w in january["warnings"]) == 1


async def test_no_purchase_this_month_is_no_line_this_month(mcp, seed):
    m, token, _ = await person(mcp, seed)
    haircut = dict(
        line="Barber",
        kind="planned",
        frequency="biweekly",
        next_date="2027-01-08",
        typical_amount="30.00",
    )
    line = {"label": "Barber", "amount_is": PURCHASES}
    said = await refusal(m, token, budget_lines=[line], spending_patterns=[haircut])
    assert "Barber" in said and "Jan 8" in said
    january = await preview(
        m,
        token,
        month="2027-01",
        budget_lines=[line],
        spending_patterns=[haircut],
    )
    assert line_of(january, "my:Barber")["amount"] == "60.00"


async def test_sending_the_list_again_changes_no_meaning(mcp, seed):
    """ChatGPT often sends every line of the plan with one new one. An amount it
    only repeats is no new word of the user."""
    m, token, _ = await person(mcp, seed)
    lines = [
        {"label": "Matcha", "amount_is": PURCHASES},
        {"label": "Tea", "amount": "46.00", "amount_is": LIMIT},
    ]
    tea = dict(MATCHA, line="Tea", typical_amount="2.00")
    draft = await preview(m, token, budget_lines=lines, spending_patterns=[MATCHA, tea])
    await save(m, token, draft)
    repeated = [
        {"label": "Matcha", "amount": "115.00"},
        {"label": "Tea", "amount": "46.00"},
        {"label": "Cat food", "amount": "30.00"},
    ]
    again = await preview(m, token, budget_lines=repeated)
    assert (meaning(again, "my:Matcha"), meaning(again, "my:Tea")) == (PURCHASES, LIMIT)
    assert not any("amount_is" in w for w in again["warnings"])
    # a new amount for a line that counted its purchases is a question
    changed = await preview(
        m, token, budget_lines=[{"label": "Matcha", "amount": "90.00"}]
    )
    assert line_of(changed, "my:Matcha")["amount"] == "90.00"
    assert meaning(changed, "my:Matcha") == "not_said"
    # December's figure, repeated for January, is no word about January either
    january = await preview(
        m,
        token,
        month="2027-01",
        budget_lines=[{"label": "Matcha", "amount": "115.00"}],
    )
    assert line_of(january, "my:Matcha")["amount"] == "115.00"
    assert meaning(january, "my:Matcha") == "not_said"


async def test_the_question_about_a_described_line_says_how_to_answer(mcp, seed):
    """ "Matcha, $5 on working days" and no amount: MITA works out December and
    asks. A yes is about the purchases, so January counts its own."""
    m, token, _ = await person(mcp, seed)
    await call(m, token, "save_spending_patterns", {"patterns": [MATCHA]})
    draft = await preview(m, token)
    [asked] = draft["described_not_budgeted"]
    assert asked["proposed_amount"] == "115.00"
    assert "amount_is purchases" in asked["question"]
    assert "amount_is monthly_limit" in asked["question"]


async def test_a_confirmed_preview_cannot_change_its_meaning(mcp, seed):
    """The answer is part of what was reviewed and signed."""
    m, token, _ = await person(mcp, seed)
    line = {"label": "Matcha", "amount": "115.00"}
    drafts = [
        await preview(
            m, token, budget_lines=[dict(line, **said)], spending_patterns=[MATCHA]
        )
        for said in ({}, {"amount_is": LIMIT}, {"amount_is": PURCHASES})
    ]
    assert len({d["draft_token"] for d in drafts}) == 3
    await save(m, token, drafts[2])
    january = await preview(m, token, month="2027-01")
    assert line_of(january, "my:Matcha")["amount"] == "105.00"
    assert WORKING_DAYS == MATCHA["weekdays"]

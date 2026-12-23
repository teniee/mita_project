"""A month the income no longer covers (owner decision 2026-12-23).

An income falls or a payment grows after a budget was made. The month MITA
opened next copied the old amounts, and every figure for it was worked out from
the plan alone: with $3,000 of income, $1,250 of rent and $400 of savings it
said $1,950.00 left to spend instead of $1,350.00, and "on track".

The rule, tested here in the engine, in the month MITA opens and in the app's
routes (``tests_mcp/test_income_no_longer_covers.py`` for ChatGPT):

* never more left to spend than the income leaves after the savings and the
  bills not paid yet;
* a payment, the savings and an amount the user set are never lowered;
* what MITA suggested gives way first, and only in a month MITA opens;
* what is still missing is said to the cent, and such a plan never works;
* a month that is there is never changed.

Requires: PostgreSQL at DATABASE_URL (test_mita) with migrations at head.
"""

import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.models import (
    DailyPlan,
    Goal,
    Notification,
    ScheduledExpense,
    Transaction,
    User,
)
from app.services.core.engine.budget_forecast_engine import (
    DailyPlanData,
    compute_forecast,
)
from app.services.core.engine.income_fit import (
    LOWERED_KEY,
    income_on_file,
    lower_suggestions,
    lowered_of,
    shortfall_of,
)
from app.services.core.engine.user_budget_lines import ENGINE_BUCKETS
from app.services.month_forecast import app_month
from app.services.monthly_plan_service import (
    ensure_month_plan,
    month_base_plan,
    stamp_line_kinds,
)

D = Decimal
ZERO = D("0.00")
AUGUST, SEPTEMBER, OCTOBER, NOVEMBER = ((2026, m) for m in (8, 9, 10, 11))
SAVINGS = "savings goal based"
OWN = "my:Everything else"
# rent 1,500 + savings 400 + own 300 + MITA's 1,000 = 3,200
MITA_LINES = {
    "groceries": D("450.00"),
    "dining out": D("240.00"),
    "coffee": D("88.00"),
    "transport public": D("122.00"),
    "entertainment events": D("100.00"),
}
PLAN = {"rent": D("1500.00"), SAVINGS: D("400.00"), OWN: D("300.00"), **MITA_LINES}


# --- the rule itself ---------------------------------------------------------------


@pytest.mark.parametrize(
    "amount, stated, expected",
    [
        (None, True, None),
        (D("0.00"), False, None),  # the column's default: nobody said it
        (D("0.00"), True, ZERO),
        (D("-5.00"), False, None),
        (D("-5.00"), True, ZERO),
        (D("3000.00"), False, D("3000.00")),
    ],
)
def test_an_income_nobody_gave_is_unknown_and_never_zero(amount, stated, expected):
    assert income_on_file(amount, stated) == expected


def asks(income, *, bills="1500.00", goals="0.00", spare="0.00", budgets=None):
    budgets = budgets or {k: v for k, v in PLAN.items() if k != "rent"}
    income = None if income is None else D(income)
    return shortfall_of(
        budgets, bills=D(bills), goals=D(goals), income=income, spare=D(spare)
    )


def test_a_plan_the_income_covers_lacks_nothing():
    assert asks("3200.00") is None
    assert asks("9000.00") is None
    assert asks(None) is None  # no income on file: nothing to hold it against


def test_what_is_missing_and_who_can_find_it():
    x = asks("3199.99")
    assert (x.asked, x.missing) == (D("3200.00"), D("0.01"))
    assert (x.covered_by_new_plan, x.for_user_to_decide) == (D("0.01"), ZERO)

    x = asks("2000.00", goals="50.00")
    assert (x.bills, x.savings, x.own, x.suggested) == (
        D("1500.00"),
        D("450.00"),  # the savings target and what a goal reserves
        D("300.00"),
        D("1000.00"),
    )
    assert x.missing == D("1250.00")
    # MITA gives up all it suggested; the last 250.00 is not MITA's to find
    assert (x.covered_by_new_plan, x.for_user_to_decide) == (D("1000.00"), D("250.00"))

    x = asks("0.00", spare="100.00")
    assert x.missing == x.asked == D("3200.00")
    assert (x.covered_by_new_plan, x.for_user_to_decide) == (D("1100.00"), D("2100.00"))
    assert x.to_dict() == {
        "monthly_income": 0.0,
        "plan_asks_for": 3200.0,
        "missing": 3200.0,
        "bills": 1500.0,
        "savings": 400.0,
        "budgets_set_by_user": 300.0,
        "budgets_suggested_by_mita": 1000.0,
        "covered_by_new_plan": 1100.0,
        "for_user_to_decide": 2100.0,
    }


def test_only_what_mita_suggested_gives_way_and_no_further_than_needed():
    assert lower_suggestions(PLAN, D("3200.00")) == PLAN
    assert lower_suggestions(PLAN, D("5000.00")) == PLAN
    fitted = lower_suggestions(PLAN, D("2700.00"))
    assert sum(fitted.values()) == D("2700.00")
    assert {k: v for k, v in fitted.items() if k not in MITA_LINES} == {
        "rent": D("1500.00"),
        SAVINGS: D("400.00"),
        OWN: D("300.00"),
    }
    # with nothing left to lower the plan stays over by exactly the rest
    for room in ("2199.99", "100.00", "0.00", "-50.00"):
        fitted = lower_suggestions(PLAN, D(room))
        assert all(fitted[line] == 0 for line in MITA_LINES), room
        assert sum(fitted.values()) == D("2200.00")


def test_a_price_and_days_the_user_gave_give_way_last():
    """$88.00 of coffee is what the user's own price and days come to."""
    fitted = lower_suggestions(PLAN, D("2300.00"), counted={"coffee"})
    assert fitted["coffee"] == D("88.00")
    assert sum(fitted[line] for line in MITA_LINES) == D("100.00")
    fitted = lower_suggestions(PLAN, D("2250.00"), counted={"coffee"})
    assert fitted["coffee"] == D("50.00")
    assert sum(fitted[line] for line in MITA_LINES) == D("50.00")


def test_a_payment_kept_on_one_of_mitas_lines_stays():
    """A month of the app's own layout keeps a payment under its category."""
    due = {"insurance medical": D("120.00")}
    plan = {**PLAN, "insurance medical": D("150.00")}
    fitted = lower_suggestions(plan, D("0.00"), due=due)
    assert fitted["insurance medical"] == D("120.00")
    assert sum(fitted.values()) == D("2320.00")


def test_random_plans_never_lose_a_cent_and_never_touch_the_users_amounts():
    dice = random.Random(20261223)
    buckets = sorted(ENGINE_BUCKETS)
    lowered = 0
    for _ in range(4000):
        lines = dice.sample(buckets, dice.randint(0, len(buckets)))
        plan = {line: D(dice.randint(0, 90000)) / 100 for line in lines}
        for line in ("rent", SAVINGS, OWN, "my:Кофе", "bill:abc"):
            if dice.random() < 0.6:
                plan[line] = D(dice.randint(1, 250000)) / 100
        due = {
            line: D(dice.randint(0, int(plan[line] * 100))) / 100
            for line in lines
            if dice.random() < 0.2
        }
        counted = {line for line in lines if dice.random() < 0.3}
        room = D(dice.randint(-20000, 700000)) / 100
        fitted = lower_suggestions(plan, room, counted=counted, due=due)
        total, stays = sum(plan.values()), sum(due.values())
        stays += sum(v for k, v in plan.items() if k not in ENGINE_BUCKETS)
        assert sum(fitted.values()) == min(total, max(room, stays))
        assert set(fitted) == set(plan)
        for line, amount in plan.items():
            if line in ENGINE_BUCKETS:
                assert due.get(line, 0) <= fitted[line] <= amount
                lowered += fitted[line] < amount
            else:
                assert fitted[line] == amount
        # no counted line gives way while another one still has something to give
        if any(fitted[line] < plan[line] for line in counted):
            assert all(fitted[x] == due.get(x, 0) for x in lines if x not in counted), (
                plan,
                room,
                counted,
            )
    assert lowered > 3000


def test_the_stamp_of_what_was_lowered_is_read_back_or_ignored():
    class Row:
        def __init__(self, plan_json):
            self.plan_json = plan_json

    good = {"coffee": {"before": "88.00", "after": "0.00", "days": 4}}
    found = lowered_of([Row(None), Row({}), Row({LOWERED_KEY: good})])
    assert found["coffee"].before == D("88.00")
    assert (found["coffee"].after, found["coffee"].days) == (ZERO, 4)
    for broken in ("x", [], {"coffee": "x"}, {"coffee": {"before": "a", "after": "0"}}):
        assert lowered_of([Row({LOWERED_KEY: broken})]) == {}


# --- what is left to spend --------------------------------------------------------


def september(today=date(2026, 9, 1), income=None, spent=(), needs=None):
    plans = [
        DailyPlanData(date(2026, 9, 1), "rent", D("1500.00"), ZERO),
        DailyPlanData(date(2026, 9, 1), SAVINGS, D("400.00"), ZERO),
        DailyPlanData(date(2026, 9, 1), OWN, D("1300.00"), ZERO),
    ]
    plans += [DailyPlanData(d, line, ZERO, D(x)) for d, line, x in spent]
    needs = {"rent": D("1500.00")} if needs is None else needs
    lacks = shortfall_of(
        {SAVINGS: D("400.00"), OWN: D("1300.00")},
        bills=max(D("1500.00"), needs.get("rent", ZERO)),
        goals=ZERO,
        income=income,
    )
    return compute_forecast(
        plans,
        [],
        2026,
        9,
        today=today,
        commitments=needs,
        monthly_income=income,
        income_shortfall=lacks,
    )


@pytest.mark.parametrize(
    "income, left, missing, status",
    [
        (None, "1300.00", None, "on_track"),
        ("5000.00", "1300.00", None, "on_track"),
        ("3200.00", "1300.00", None, "on_track"),
        ("3199.99", "1299.99", "0.01", "warning"),
        ("3000.00", "1100.00", "200.00", "warning"),
        ("2700.00", "800.00", "500.00", "danger"),
        ("1900.00", "0.00", "1300.00", "danger"),
        ("1500.00", "-400.00", "1700.00", "danger"),
        ("0.00", "-1900.00", "3200.00", "danger"),
    ],
)
def test_no_more_is_left_to_spend_than_the_income_leaves(income, left, missing, status):
    found = september(income=None if income is None else D(income))
    assert found.left_to_spend == D(left)
    assert found.status == status
    lacks = found.income_shortfall
    assert (lacks and str(lacks.missing)) == missing
    # what the plan says is the plan: only what can be spent is limited
    assert found.total_planned == D("3200.00") == found.remaining_budget
    assert (found.savings_set_aside, found.commitments_reserved) == (
        D("400.00"),
        D("1500.00"),
    )
    assert found.safe_daily_limit == (D(left) / 29).quantize(D("0.01"))
    shown = found.to_dict()
    assert shown["left_to_spend"] == float(left)
    assert shown["not_covered_by_income"] == float(missing or 0)
    assert (shown["income_shortfall"] or {}).get("missing") == (
        None if missing is None else float(missing)
    )


def test_a_grown_payment_is_held_out_of_what_is_left():
    """The plan holds $1,500.00 for the rent, and $1,700.00 is due."""
    found = september(income=D("3200.00"), needs={"rent": D("1700.00")})
    assert found.commitments_reserved == D("1700.00")
    assert found.left_to_spend == D("1100.00")
    assert found.income_shortfall.missing == D("200.00")
    assert found.status == "warning"


def test_money_already_spent_is_not_counted_against_the_income_twice():
    spent = [(date(2026, 9, 2), OWN, "300.00"), (date(2026, 9, 1), "rent", "1500.00")]
    found = september(date(2026, 9, 2), D("3000.00"), spent)
    # 3,000 - 1,800 spent - 400 of savings
    assert found.left_to_spend == D("800.00")
    assert found.commitments_reserved == 0


def test_a_month_that_ended_is_not_held_against_todays_income():
    found = september(date(2026, 10, 1), D("1000.00"))
    assert found.left_to_spend == D("1300.00")
    assert found.income_shortfall is None and found.not_covered == 0


def test_random_months_never_offer_more_than_the_income_leaves():
    dice = random.Random(23122026)
    short = 0
    for _ in range(1500):
        income = D(dice.randint(0, 900000)) / 100
        day = dice.randint(1, 30)
        amount = {
            line: D(dice.randint(0, 200000)) / 100
            for line in ("rent", SAVINGS, OWN, "groceries", "coffee")
        }
        needs = {"rent": D(dice.randint(0, 250000)) / 100}
        plans = [
            DailyPlanData(date(2026, 9, 1), line, x, ZERO) for line, x in amount.items()
        ]
        plans += [
            DailyPlanData(
                date(2026, 9, dice.randint(1, day)),
                dice.choice((OWN, "groceries", "coffee")),
                ZERO,
                D(dice.randint(1, 30000)) / 100,
            )
            for _ in range(dice.randint(0, 6))
        ]
        lacks = shortfall_of(
            {k: v for k, v in amount.items() if k != "rent"},
            bills=max(amount["rent"], needs["rent"]),
            goals=ZERO,
            income=income,
        )
        found = compute_forecast(
            plans,
            [],
            2026,
            9,
            today=date(2026, 9, day),
            commitments=needs,
            monthly_income=income,
            income_shortfall=lacks,
        )
        spent = sum(p.spent_amount for p in plans)
        most = income - spent - found.savings_set_aside - found.commitments_reserved
        assert found.left_to_spend <= most
        plain = compute_forecast(
            plans, [], 2026, 9, today=date(2026, 9, day), commitments=needs
        )
        assert found.left_to_spend == min(plain.left_to_spend, most)
        if lacks is None:
            assert found.left_to_spend == plain.left_to_spend
            assert found.status == plain.status
        else:
            short += 1
            assert found.status in ("warning", "danger")
    assert 300 < short < 1200


# --- the month MITA opens ----------------------------------------------------------


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def db_session():
    import app.core.session as session_module

    gen = session_module.get_db()
    db = next(gen)
    try:
        yield db
    finally:
        gen.close()


@pytest.fixture
def user(db_session):
    u = User(
        id=uuid4(),
        email=f"shortfall_{uuid4().hex[:10]}@example.test",
        password_hash="x",
        has_onboarded=True,
        timezone="UTC",
        country="US",
        region="US",
        monthly_income=D("5000.00"),
    )
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    yield u
    db_session.rollback()
    for table in (Transaction, DailyPlan, ScheduledExpense, Goal, Notification):
        db_session.query(table).filter_by(user_id=u.id).delete()
    db_session.query(User).filter_by(id=u.id).delete()
    db_session.commit()


@pytest.fixture
def authed(client, user):
    from app.api.dependencies import get_current_user
    from app.main import app

    app.dependency_overrides[get_current_user] = lambda: user
    try:
        yield client
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def row(user, day, category, amount, spent="0.00", goal=None):
    return DailyPlan(
        id=uuid4(),
        user_id=user.id,
        date=datetime(day.year, day.month, day.day, tzinfo=timezone.utc),
        category=category,
        planned_amount=D(amount),
        daily_budget=D(amount),
        spent_amount=D(spent),
        status="green",
        goal_id=goal,
    )


def seed(db, user, month, plan=None, kinds=None):
    """A saved month: each line whole on its first date."""
    for line, amount in (plan or PLAN).items():
        db.add(row(user, date(*month, 1), line, amount))
    db.flush()
    if kinds:
        stamp_line_kinds(db, user.id, *month, kinds)
    db.commit()


def bill(db, user, amount, first=date(2026, 8, 1), category="rent"):
    item = ScheduledExpense(
        id=uuid4(),
        user_id=user.id,
        category=category,
        amount=D(amount),
        scheduled_date=first,
        recurrence="monthly",
        status="pending",
    )
    db.add(item)
    db.commit()
    return item


def everything(db, user, month):
    """Every column of every plan row of a month."""
    db.commit()
    start = datetime(*month, 1, tzinfo=timezone.utc)
    end = (start + timedelta(days=32)).replace(day=1)
    return [
        found[0]
        for found in db.execute(
            text(
                "SELECT to_jsonb(d) FROM daily_plan d WHERE user_id = :u "
                "AND date >= :a AND date < :b ORDER BY date, category"
            ),
            {"u": user.id, "a": start, "b": end},
        )
    ]


def opened(db, user, month):
    result = ensure_month_plan(db, user.id, *month)
    lines = {}
    for (_day, line), amount in month_base_plan(db, user.id, *month).items():
        lines[line] = lines.get(line, ZERO) + amount
    return result, lines


def income(db, user, amount):
    db.query(User).filter_by(id=user.id).update(
        {"monthly_income": None if amount is None else D(amount)}
    )
    db.commit()


def theirs(lines):
    return {k: v for k, v in lines.items() if k not in ENGINE_BUCKETS}


THEIRS = theirs(PLAN)
SPENDING = {line: "everyday" for line in PLAN if line not in ("rent", SAVINGS)}


@pytest.mark.parametrize("kinds", [None, SPENDING], ids=["app's layout", "by spending"])
def test_an_income_that_fell_lowers_only_what_mita_suggested(db_session, user, kinds):
    seed(db_session, user, AUGUST, kinds=kinds)
    before = everything(db_session, user, AUGUST)
    income(db_session, user, "2700.00")
    result, lines = opened(db_session, user, SEPTEMBER)
    assert (result.source, result.template_month) == ("rollover", AUGUST)
    assert theirs(lines) == THEIRS
    assert sum(lines.values()) == D("2700.00")
    assert everything(db_session, user, AUGUST) == before
    month = app_month(db_session, user.id, *SEPTEMBER, date(2026, 9, 1)).forecast
    assert month.income_shortfall is None and month.status == "on_track"
    assert month.left_to_spend == D("800.00")  # 2,700 - 1,500 of rent - 400

    # the income is back: October asks for what August asked for
    income(db_session, user, "5000.00")
    _, lines = opened(db_session, user, OCTOBER)
    assert lines == PLAN


@pytest.mark.parametrize("kinds", [None, SPENDING], ids=["app's layout", "by spending"])
def test_what_no_lowering_can_find_is_said_to_the_cent(db_session, user, kinds):
    seed(db_session, user, AUGUST, kinds=kinds)
    for month, amount, missing, left in (
        (SEPTEMBER, "2000.00", "200.00", "100.00"),
        (OCTOBER, "0.00", "2200.00", "-1900.00"),
    ):
        income(db_session, user, amount)
        _, lines = opened(db_session, user, month)
        assert lines == THEIRS  # nothing of the user's lowered, MITA's all gone
        found = app_month(db_session, user.id, *month, date(*month, 1)).forecast
        lacks = found.income_shortfall
        assert (lacks.missing, lacks.for_user_to_decide) == (D(missing), D(missing))
        assert lacks.suggested == 0
        assert found.left_to_spend == D(left)
        assert found.status in ("warning", "danger")
    # two short months in a row, and November still remembers all of it
    income(db_session, user, "3200.00")
    _, lines = opened(db_session, user, NOVEMBER)
    assert lines == PLAN


def test_a_line_somebody_changed_since_is_not_brought_back(db_session, user):
    seed(db_session, user, AUGUST)
    income(db_session, user, "2700.00")
    opened(db_session, user, SEPTEMBER)
    rows = [
        r
        for r in db_session.query(DailyPlan).filter_by(user_id=user.id)
        if r.category == "groceries" and r.date.month == 9
    ]
    rows[0].planned_amount += D("5.00")
    rows[0].daily_budget += D("5.00")
    db_session.commit()
    now = sum(D(str(r.planned_amount)) for r in rows)
    income(db_session, user, "5000.00")
    _, lines = opened(db_session, user, OCTOBER)
    assert lines == {**PLAN, "groceries": now}


def test_a_payment_that_grew_takes_the_place_of_what_mita_suggested(db_session, user):
    income(db_session, user, "3200.00")
    rent = bill(db_session, user, "1500.00")
    seed(db_session, user, AUGUST)
    rent.amount = D("1700.00")
    db_session.commit()
    _, lines = opened(db_session, user, SEPTEMBER)
    assert theirs(lines) == {**THEIRS, "rent": D("1700.00")}
    assert sum(lines.values()) == D("3200.00")
    found = app_month(db_session, user.id, *SEPTEMBER, date(2026, 9, 1)).forecast
    assert found.commitments_reserved == D("1700.00")
    assert found.left_to_spend == D("1100.00") and found.income_shortfall is None

    # and an income that falls in the same month
    rent.amount = D("2100.00")
    income(db_session, user, "2650.00")
    _, lines = opened(db_session, user, OCTOBER)
    assert lines == {**THEIRS, "rent": D("2100.00")}
    found = app_month(db_session, user.id, *OCTOBER, date(2026, 10, 1)).forecast
    assert found.income_shortfall.missing == D("150.00")
    assert found.left_to_spend == D("150.00")  # 2,650 - 2,100 - 400


def test_what_goals_reserve_has_its_room(db_session, user):
    seed(db_session, user, AUGUST)
    goal = Goal(
        id=uuid4(),
        user_id=user.id,
        title="Bike",
        target_amount=D("600.00"),
        saved_amount=ZERO,
        status="active",
        progress=ZERO,
    )
    db_session.add(goal)
    db_session.flush()
    db_session.add(row(user, date(2026, 9, 1), "goal_savings", "150.00", goal=goal.id))
    db_session.commit()
    income(db_session, user, "3000.00")
    result, lines = opened(db_session, user, SEPTEMBER)
    assert result.created
    assert theirs(lines) == THEIRS
    assert sum(lines.values()) == D("2850.00")
    found = app_month(db_session, user.id, *SEPTEMBER, date(2026, 9, 1)).forecast
    assert found.income_shortfall is None
    # 3,000 - 1,500 of rent - 400 of savings - 150 for the bike
    assert found.left_to_spend == D("950.00")


def test_an_income_nobody_gave_limits_nothing(db_session, user):
    seed(db_session, user, AUGUST)
    income(db_session, user, None)
    _, lines = opened(db_session, user, SEPTEMBER)
    assert lines == PLAN
    found = app_month(db_session, user.id, *SEPTEMBER, date(2026, 9, 1)).forecast
    assert found.income_shortfall is None
    assert found.left_to_spend == D("1300.00")


def test_no_month_is_made_of_nothing(db_session, user):
    """MITA suggested the whole plan and the income is 0: there is no month to
    save, and asking again changes nothing."""
    seed(db_session, user, AUGUST, MITA_LINES)
    income(db_session, user, "0.00")
    for _ in range(2):
        result, lines = opened(db_session, user, SEPTEMBER)
        assert (result.exists, lines) == (False, {})
    income(db_session, user, "1000.00")
    result, lines = opened(db_session, user, SEPTEMBER)
    assert (result.source, lines) == ("rollover", MITA_LINES)


def test_a_month_that_is_there_is_never_changed(db_session, user):
    income(db_session, user, "3200.00")
    rent = bill(db_session, user, "1500.00")
    seed(db_session, user, AUGUST)
    before = everything(db_session, user, AUGUST)
    income(db_session, user, "2000.00")
    rent.amount = D("1700.00")
    db_session.commit()
    result, lines = opened(db_session, user, AUGUST)
    assert (result.source, result.created, lines) == ("existing", False, PLAN)
    found = app_month(db_session, user.id, *AUGUST, date(2026, 8, 1)).forecast
    assert everything(db_session, user, AUGUST) == before
    lacks = found.income_shortfall
    assert lacks.missing == D("1400.00")  # 3,400 asked, 2,000 there
    assert (lacks.covered_by_new_plan, lacks.for_user_to_decide) == (
        D("1000.00"),
        D("400.00"),
    )
    assert found.left_to_spend == D("-100.00")  # 2,000 - 1,700 - 400
    assert found.status == "danger"


# --- the app's routes ---------------------------------------------------------------


@pytest.fixture
def this_month(db_session, user):
    """Today's month, saved while the income covered it: a rent of $1,500 and
    savings of $400 on the 1st, and today $60 of groceries and $40 for the
    user's own line; the rest of the plan lies on the 1st too."""
    today = datetime.now(timezone.utc).date()
    first = today.replace(day=1)
    amounts = {
        (first, "rent"): "1500.00",
        (first, SAVINGS): "400.00",
        (first, "hobbies"): "1000.00",
        (today, "groceries"): "60.00",
        (today, OWN): "40.00",
    }
    for (day, line), amount in amounts.items():
        db_session.add(row(user, day, line, amount))
    db_session.commit()
    bill(db_session, user, "1500.00", first)
    return today


@pytest.mark.parametrize(
    "amount, left, missing",
    [
        ("5000.00", 1100.0, None),
        ("3000.00", 1100.0, None),
        ("2500.00", 600.0, 500.0),
        ("1950.00", 50.0, 1050.0),
        ("1900.00", 0.0, 1100.0),
        ("0.00", -1900.0, 3000.0),
        (None, 1100.0, None),
    ],
)
def test_the_apps_routes_never_offer_more(
    authed, db_session, user, this_month, amount, left, missing
):
    income(db_session, user, amount)
    before = everything(db_session, user, (this_month.year, this_month.month))
    month = authed.get("/api/budget/forecast").json()["data"]
    assert month["left_to_spend"] == pytest.approx(left)
    assert (month["income_shortfall"] or {}).get("missing") == missing
    assert (month["status"] == "on_track") == (missing is None)

    today = authed.get("/api/budget/live_status").json()["data"]
    targets = authed.get("/api/dashboard").json()["data"]["daily_targets"]
    offered = {t["category"]: t["limit"] for t in targets}
    first = this_month.day == 1
    there = max(0.0, min(100.0 + 1000.0 * first, left))
    if missing is None:
        assert today["daily_budget"] == pytest.approx(100.0 + 2500.0 * first)
    else:
        assert today["daily_budget"] == pytest.approx(there + 1500.0 * first)
    assert today["income_shortfall"] == month["income_shortfall"]
    if missing is not None:
        assert today["on_track"] is False and today["status"] != "good"
    assert offered["Groceries"] == pytest.approx(max(0.0, min(60.0, left)))
    assert offered[OWN.title()] == pytest.approx(max(0.0, min(40.0, left)))

    # what the scheduled payments leave a day: rent and savings were in it
    impact = authed.get("/api/scheduled-expenses/impact").json()["data"]
    days = impact["days_remaining"]
    assert impact["adjusted_safe_daily_limit"] == pytest.approx(
        max(0.0, left) / days, abs=0.005
    )
    assert impact["base_safe_daily_limit"] == pytest.approx(
        (left + 1500.0) / days, abs=0.005
    )

    # each budget's own rest: a bill and savings keep theirs
    rest = authed.get("/api/budget/remaining").json()["data"]
    assert {line: float(amount) for line, amount in rest.items()} == pytest.approx(
        {
            "rent": 1500.0,
            SAVINGS: 400.0,
            "hobbies": max(0.0, min(1000.0, left)),
            "groceries": max(0.0, min(60.0, left)),
            OWN: max(0.0, min(40.0, left)),
        }
    )
    assert everything(db_session, user, (this_month.year, this_month.month)) == before


@pytest.mark.parametrize(
    "amount, left, says",
    [
        ("5000.00", 5.0, "Only $5.00 left."),
        ("1957.00", 2.0, "Only $2.00 left."),
        ("1955.00", 0.0, "There is no money left to spend this month."),
        ("1900.00", 0.0, "There is no money left to spend this month."),
    ],
)
def test_after_an_expense_nothing_promises_more_than_the_month_has(
    authed, db_session, user, this_month, amount, left, says
):
    """$55 of the $60 for food today: $5 of that budget is left, and the month
    may have less."""
    income(db_session, user, amount)
    found = authed.post(
        "/api/transactions/", json={"amount": 55.0, "category": "groceries"}
    )
    assert found.status_code == 201, found.text
    days = authed.get("/api/budget/daily").json()["data"]
    assert [d["remaining"] for d in days if d["spent"]] == [pytest.approx(left)]
    rest = authed.get("/api/budget/remaining").json()["data"]
    assert float(rest["groceries"]) == pytest.approx(left)
    db_session.expire_all()
    messages = [
        n.message for n in db_session.query(Notification).filter_by(user_id=user.id)
    ]
    assert [m for m in messages if "$" in m] == [
        "You've used 92% ($55.00 of $60.00) of your groceries budget. " + says
    ]


@pytest.mark.parametrize(
    "amount, price, can_afford",
    [
        ("5000.00", 50.0, True),
        ("1950.00", 30.0, True),
        ("1950.00", 50.0, False),
        ("1900.00", 0.5, False),
        ("0.00", 0.5, False),
    ],
)
def test_the_app_never_calls_affordable_what_the_month_has_no_money_for(
    authed, db_session, user, this_month, amount, price, can_afford
):
    """Food today: the plan has $60 for it, the month may have less."""
    income(db_session, user, amount)
    found = authed.post(
        "/api/transactions/check-affordability",
        json={"category": "food", "amount": price},
    )
    assert found.status_code == 200, found.text
    answer = found.json()["data"]
    left = max(0.0, float(amount) - 1900.0)
    assert answer["can_afford"] is can_afford, answer
    assert answer["daily_budget"] == pytest.approx(min(60.0, left))
    if not can_afford:
        assert answer["warning_level"] in ("danger", "blocked")
    for other in answer["alternative_categories"]:
        assert other["available"] <= left

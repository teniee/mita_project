"""MITA's money figures agree everywhere, and today's rebalancing is pinned.

Every scenario records its expenses through MITA's own tools, so the real
ledger path runs (``rebuild_month_plan`` and the real-time rebalancer), then
``look`` checks the same month across

* ``get_budget_status``, ``get_budget_forecast``, ``get_calendar_month`` and
  ``show_financial_calendar``;
* the stored ``daily_plan`` rows (money conserved, the spend cache in step);
* the mobile API's figures, computed the way its routes compute them from the
  same rows (the routes themselves need the API environment):
  ``GET /api/budget/forecast`` — ``compute_forecast`` over the stored rows
  with the user's local day, as the route computes it since F-9, and
  ``month_forecast.app_month``, the function the route calls — the app's
  day figure, ``GET /api/budget/live_status``: the local day's plan rows
  except money set aside (F-9) — and the app calendar's day budget (the sum
  of a date's rows).

The fixture month (``base_month``), Europe/Sofia, EUR, "today" Monday 19
October 2026 (19 days begun, 12 left):

    1 Oct   rent 800.00, Savings 300.00 (set aside)
    5 Oct   utilities 100.00
    daily   groceries 10.00 (31 days, 310.00)
    Sats    dining out 20.00 on 3, 10, 17, 24, 31 (100.00)

    plan 1,610.00 = commitments 900.00 + set aside 300.00 + everyday 410.00

Bills (owner decision 2026-11-02, F-8; ``docs/chatgpt-app/bill-due-dates.md``):
a bill line's own money follows its payment — recorded on its due date, early,
late or in parts — and a bill line is never a donor; everyday lines keep the
per-date rebalancing (R1, R2 for everyday lines and R5 of
``docs/chatgpt-app/f8-money-model-proposal.md`` are still not adopted). Every
figure here can be checked by hand, so a change is deliberate. The tests that
pinned the old behaviour (``…_today``) were rewritten on 2026-11-02 with the
old figures in their docstrings.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, Optional, Tuple

from sqlalchemy import text

from app.core.category_priority import is_set_aside
from app.services.core.engine.budget_forecast_engine import (
    DailyPlanData,
    compute_forecast,
)
from app.services.month_forecast import app_month
from app.services.monthly_plan_service import SAVINGS_GOAL_CATEGORY
from tests_mcp.conftest import structured

NOW = datetime(2026, 10, 19, 12, 0, tzinfo=timezone.utc)  # 15:00 in Sofia
TODAY = date(2026, 10, 19)
TZ = "Europe/Sofia"
SAVINGS = SAVINGS_GOAL_CATEGORY
SATURDAYS = (3, 10, 17, 24, 31)
D = Decimal
ADJUSTMENT = "_mita_realtime_adjustment_v1"


def key() -> str:
    return uuid.uuid4().hex


async def base_month(seed, *, extra: Optional[Dict[int, Dict[str, str]]] = None):
    user = await seed.user(tz=TZ, currency="EUR", income="3000.00")
    for day in range(1, 32):
        allocations = {"groceries": "10.00"}
        if day == 1:
            allocations.update({"rent": "800.00", SAVINGS: "300.00"})
        if day == 5:
            allocations["utilities"] = "100.00"
        if day in SATURDAYS:
            allocations["dining out"] = "20.00"
        allocations.update((extra or {}).get(day, {}))
        await seed.plan(user, date(2026, 10, day), allocations)
    return user


async def spend(m, token, day: int, amount: str, category: str, *, month: int = 10):
    out = structured(
        await m.call(
            token,
            "add_transaction",
            {
                "amount": amount,
                "category": category,
                "date": date(2026, month, day).isoformat(),
                "idempotency_key": key(),
            },
        )
    )
    return out["transactions"][0]["ref"]


async def obligation_ref(m, token, *, category=None, merchant=None, amount=None):
    """The ``ob_`` reference of one of the user's saved payments."""
    out = structured(await m.call(token, "get_recurring_expenses", {}))
    for item in out["scheduled_recurring"] + out["upcoming_one_time"]:
        if (
            (category is None or item["category"] == category)
            and (merchant is None or item["merchant"] == merchant)
            and (amount is None or item["amount"] == amount)
        ):
            return item["obligation_ref"]
    raise AssertionError(f"no saved payment {category} {merchant} {amount}")


async def pay(
    m,
    token,
    day: int,
    amount: str,
    category: str,
    *,
    month: int = 10,
    merchant=None,
    bill_amount=None,
    due=None,
):
    """Record an expense AS a saved payment's payment (``obligation_ref``):
    since 2026-11-03 only such an expense pays a bill."""
    arguments = {
        "amount": amount,
        "obligation_ref": await obligation_ref(
            m, token, category=category, merchant=merchant, amount=bill_amount
        ),
        "date": date(2026, month, day).isoformat(),
        "idempotency_key": key(),
    }
    if due is not None:
        arguments["obligation_due_date"] = due
    out = structured(await m.call(token, "add_transaction", arguments))
    return out["transactions"][0]["ref"]


async def pay_bills_on_time(m, token, *, rent_saved: bool = False):
    """Rent on the 1st and utilities on the 5th. A rent the user saved as a
    regular payment is paid by an expense recorded as that payment; the
    utilities line has no saved payment behind it, so it is seen paid by
    category (R3's rule for such lines)."""
    if rent_saved:
        await pay(m, token, 1, "800.00", "rent")
    else:
        await spend(m, token, 1, "800.00", "rent")
    await spend(m, token, 5, "100.00", "utilities")


Rows = Dict[Tuple[int, str], Tuple[Decimal, Decimal, Decimal]]


async def plan_rows(connection, user, month: int = 10, year: int = 2026) -> Rows:
    """{(day, category): (planned, cached spent, real-time adjustment)}."""
    result = await connection.execute(
        text(
            "SELECT date, category, planned_amount, spent_amount, plan_json "
            "FROM daily_plan WHERE user_id = :u "
            "AND date >= :start AND date < :end ORDER BY date, category"
        ),
        {
            "u": user.id,
            "start": datetime(year, month, 1),
            "end": datetime(year + month // 12, month % 12 + 1, 1),
        },
    )
    rows: Rows = {}
    for row in result.mappings():
        meta = row["plan_json"] if isinstance(row["plan_json"], dict) else {}
        day = row["date"].date() if hasattr(row["date"], "date") else row["date"]
        rows[(day.day, row["category"])] = (
            D(str(row["planned_amount"])),
            D(str(row["spent_amount"] or 0)),
            D(str(meta.get(ADJUSTMENT, "0"))),
        )
    return rows


def planned(rows: Rows, category: str, days=None) -> Decimal:
    return sum(
        (
            p
            for (d, c), (p, _s, _a) in rows.items()
            if c == category and (days is None or d in days)
        ),
        D("0"),
    )


async def mobile_month(connection, user, year: int, month: int, today: date):
    """What GET /api/budget/forecast passes the engine: the month's
    commitments over the base plan of the rows it loaded, with what the
    expenses linked to each saved payment paid (the same shared helpers,
    ``obligation_lines.month_commitments``), the income on file and what the
    month asks for beyond it - and the route's own figures."""
    from sqlalchemy.orm import Session

    from app.db.models import DailyPlan
    from app.services.monthly_plan_service import (
        base_totals_by_category,
        goal_reservations,
        month_bounds,
        stated_income,
    )
    from app.services.obligation_lines import (
        month_commitments,
        month_is_keyed,
        plan_shortfall,
    )

    def build(sync_connection):
        session = Session(bind=sync_connection)
        try:
            start, end = month_bounds(year, month)
            rows = (
                session.query(DailyPlan)
                .filter(
                    DailyPlan.user_id == user.id,
                    DailyPlan.date >= start,
                    DailyPlan.date < end,
                )
                .all()
            )
            base = base_totals_by_category(rows)
            found = month_commitments(
                session,
                user.id,
                year,
                month,
                base,
                month_is_keyed(r.category for r in rows),
            )
            income = stated_income(session, user.id)
            lacks = plan_shortfall(found, base, goal_reservations(rows), income)
            route = app_month(session, user.id, year, month, today)
            return found, income, lacks, route
        finally:
            session.close()

    return await connection.run_sync(build)


@dataclass
class Look:
    status: dict
    forecast: dict
    cal: dict
    view: dict
    rows: Rows

    @property
    def summary(self) -> dict:
        return self.cal["summary"]

    def day(self, day: int) -> dict:
        return next(x for x in self.cal["days"] if x["date"].endswith(f"-{day:02d}"))

    def line(self, code: str) -> dict:
        return next(x for x in self.cal["categories"] if code in x["category_codes"])


async def look(
    m,
    token,
    connection,
    user,
    *,
    month: int = 10,
    today: date = TODAY,
    year: int = 2026,
) -> Look:
    """The month through every surface, and the checks that must always hold."""
    args = {"year": year, "month": month}
    status = structured(await m.call(token, "get_budget_status", args))
    forecast = structured(await m.call(token, "get_budget_forecast", args))
    default = structured(await m.call(token, "get_calendar_month", args))
    # The averages a day are analytics, read only on request (owner brief
    # 2026-12-20, §1: never a budget divided by days by default). The checks
    # below compare them with the forecast, so this read asks for them; the
    # default read must leave them out and be otherwise the same month.
    cal = structured(
        await m.call(token, "get_calendar_month", {**args, "include_averages": True})
    )
    view = structured(await m.call(token, "show_financial_calendar", args))
    rows = await plan_rows(connection, user, month, year)
    summary = cal["summary"]
    assert (default["averages"], cal["averages"]) == ("omitted", "included")
    for key in AVERAGE_FIELDS:
        assert default["summary"][key] is None, key
    assert without_averages(default) == without_averages(cal)

    # The render tool and the data tool are one calculation.
    assert view["summary"] == default["summary"]
    assert view["plan_status"] == cal["plan_status"] == status["plan_status"]
    # Spending is the ledger everywhere.
    assert status["total_spent"] == summary["total_spent"]
    days_spent = sum(D(x["spent"]) for x in cal["days"] if x["spent"] is not None)
    assert days_spent == D(summary["total_spent"])
    if cal["plan_status"] != "generated":
        return Look(status, forecast, cal, view, rows)

    assert forecast["total_spent"] == summary["total_spent"]
    assert (
        status["total_planned"] == forecast["total_planned"] == summary["total_planned"]
    )
    assert status["total_remaining"] == forecast["remaining_budget"]
    assert summary["total_remaining"] == forecast["remaining_budget"]
    assert summary["savings_set_aside"] == forecast["savings_set_aside"]
    assert summary["commitments_reserved"] == forecast["commitments_reserved"]
    # What is left to spend: one figure and one shortfall on every surface,
    # and never more than the income leaves (owner decision 2026-12-23).
    left = (
        D(forecast["remaining_budget"])
        - D(forecast["not_covered_by_income"])
        - D(forecast["savings_set_aside"])
        - D(forecast["commitments_reserved"])
    )
    assert D(summary["left_to_spend"]) == left == D(forecast["left_to_spend"])
    assert summary["not_covered_by_income"] == forecast["not_covered_by_income"]
    overview = structured(await m.call(token, "get_financial_summary", args))
    lacks = forecast["income_shortfall"]
    for answer in (status, overview):
        assert D(answer["left_to_spend"]) == left
    for answer in (status, overview, default, cal, view):
        assert answer["income_shortfall"] == lacks
    if cal["month_position"] == "past":
        assert lacks is None and D(forecast["not_covered_by_income"]) == 0
    elif overview["stated_monthly_income"] is not None:
        income = D(overview["stated_monthly_income"])
        most = (
            income
            - D(summary["total_spent"])
            - D(summary["savings_set_aside"])
            - D(summary["commitments_reserved"])
        )
        assert left <= most, "more to spend than the income leaves"
    if lacks is not None:
        assert forecast["status"] in ("warning", "danger")
        assert D(lacks["missing"]) == D(lacks["budget_asks_for"]) - income > 0
        assert D(lacks["budget_asks_for"]) == sum(
            D(lacks[k]) for k in ("bills", "savings", "user_budgets")
        ) + D(lacks["mita_suggestions"])
    one_amount_per_budget(status, cal, left)
    advice_and_dates(cal)
    if summary["flexible_left"] is not None and cal["month_position"] != "past":
        assert D(summary["flexible_left"]) <= max(D(0), left)
    # Two figures a day, never one name for both (2026-12-25): what each day
    # AFTER today may cost, and what is left spread over today and those days.
    assert summary["average_from_today"] == forecast["average_from_today"]
    if cal["month_position"] == "past":
        assert summary["average_per_day"] is None
        # no day after today: not applicable, never 0.00 (ME-2, 2026-11-29)
        assert forecast["safe_daily_limit"] is None
        assert forecast["average_from_today"] is None
    else:
        assert summary["average_per_day"] == forecast["safe_daily_limit"]
        assert summary["days_left"] == forecast["days_left"]
        if forecast["safe_daily_limit"] is None:
            assert (summary["days_remaining"], summary["average_from_today"]) == (
                0,
                None,
            )
        elif left < 0:  # nothing to spread: never "-3.75 a day"
            assert summary["average_from_today"] is None
        else:
            assert D(summary["average_from_today"]) == cents(
                left / summary["days_left"]
            )
        if summary["flexible_per_day"] is not None:
            assert D(summary["flexible_per_day"]) == cents(
                D(summary["flexible_left"]) / summary["days_left"]
            )
    # The groups add up to the plan, and so do the dates.
    groups = sum(
        D(summary[k])
        for k in ("commitments_planned", "set_aside_planned", "everyday_planned")
    )
    assert groups == D(summary["total_planned"])
    days_planned = sum(D(x["planned"]) + D(x["set_aside"]) for x in cal["days"])
    assert days_planned == D(summary["total_planned"])
    # The mobile calendar's day budget is the sum of that date's rows (the
    # day-budget invariant); ChatGPT shows it as the date's plan + set aside.
    for x in cal["days"]:
        day_rows = sum(
            (p for (d, _c), (p, _s, _a) in rows.items() if d == int(x["date"][-2:])),
            D("0"),
        )
        assert day_rows == D(x["planned"]) + D(x["set_aside"]), x["date"]
    # Stored rows: money conserved, the spend cache equal to the ledger.
    assert sum(p for p, _s, _a in rows.values()) == D(summary["total_planned"])
    assert sum(s for _p, s, _a in rows.values()) == D(summary["total_spent"])
    assert sum(a for _p, _s, a in rows.values()) == D("0")  # moves, never creates
    # The mobile forecast: the engine over the stored rows, as the API route
    # builds its inputs, with the user's local day.
    found, on_file, short, route = await mobile_month(
        connection, user, year, month, today
    )
    mobile = compute_forecast(
        daily_plans=[
            DailyPlanData(date(year, month, d), c or "other", p, s)
            for (d, c), (p, s, _a) in rows.items()
        ],
        goals=[],
        year=year,
        month=month,
        today=today,
        commitments=found.needs,
        commitments_paid=found.paid,
        monthly_income=on_file,
        income_shortfall=short,
    )
    assert format(mobile.total_planned, ".2f") == forecast["total_planned"]
    assert format(mobile.total_spent, ".2f") == forecast["total_spent"]
    assert format(mobile.remaining_budget, ".2f") == forecast["remaining_budget"]
    assert format(mobile.savings_set_aside, ".2f") == forecast["savings_set_aside"]
    reserved = forecast["commitments_reserved"]
    assert format(mobile.commitments_reserved, ".2f") == reserved
    # None (not applicable) when no day is left after today, on both (ME-2)
    assert (
        None
        if mobile.safe_daily_limit is None
        else format(mobile.safe_daily_limit, ".2f")
    ) == forecast["safe_daily_limit"]
    assert format(mobile.left_to_spend, ".2f") == forecast["left_to_spend"]
    assert mobile.days_remaining == forecast["days_remaining"]
    assert mobile.status == forecast["status"]
    # The app cannot link an expense to a saved payment, so it may hold a bill
    # ChatGPT knows is paid: less to spend, never more.
    assert route.forecast.left_to_spend <= left
    for app_side in (mobile, route.forecast):
        assert (
            None
            if app_side.income_shortfall is None
            else format(app_side.income_shortfall.missing, ".2f")
        ) == (lacks and lacks["missing"])
    if cal["month_position"] == "current":
        assert D(status["today"]["everyday_remaining"]) <= max(D(0), left)
        # The app's day figure (live_status) and ChatGPT's "today" both leave
        # set-aside slices out (owner decision 2026-10-23; F-9).
        app_day = sum(
            (
                p
                for (d, c), (p, _s, _a) in rows.items()
                if d == today.day and not is_set_aside(c)
            ),
            D("0"),
        )
        assert D(status["today"]["planned"]) == app_day
        # Today without bills (R3) is the calendar's everyday part of today.
        cal_today = next(x for x in cal["days"] if x["day_kind"] == "today")
        assert status["today"]["everyday_planned"] == cal_today["planned_everyday"]
        assert status["today"]["everyday_spent"] == cal_today["spent_everyday"]
    return Look(status, forecast, cal, view, rows)


def cents(value: D) -> D:
    return value.quantize(D("0.01"), ROUND_HALF_UP)


def one_amount_per_budget(status: dict, cal: dict, left: D) -> None:
    """A budget has ONE amount that can still be spent on it (2.14.0), the same
    in the budget and the calendar. Its details add up to it, the budgets
    together never have more than the month, and why they have less than their
    own amounts is said once for the month, with figures that add up too."""
    summary = cal["summary"]
    by_code = {c["category"]: c for c in status["categories"]}
    everyday = [c for c in cal["categories"] if c["group"] == "everyday"]
    for name in ("used_elsewhere", "used_elsewhere_because", "used_elsewhere_say"):
        assert status[name] == summary[name]
    for c in cal["categories"]:
        for name in ("limit", "available", "adjustment"):
            assert by_code[c["category"]][name] == c[name], (c["category"], name)
        if c["group"] != "everyday" or cal["month_position"] == "past":
            assert c["available"] is None and c["adjustment"] is None
    said = summary["used_elsewhere_say"]
    if cal["month_position"] == "past":
        assert summary["used_elsewhere"] is None and said is None
        return
    for c in everyday:
        rest = D(c["limit"]) - D(c["spent"]) + D(c["adjustment"])
        assert D(c["available"]) == rest >= 0, c["category"]
        if c["spending_type"] == "unplanned":
            assert D(c["available"]) == 0
    available = sum(D(c["available"]) for c in everyday)
    # all of what the budgets hold, or all of what the month has
    held = sum(
        max(D(0), D(c["remaining"]))
        for c in everyday
        if c["spending_type"] != "unplanned"
    )
    assert available == min(held, max(D(0), left))
    own = sum(max(D(0), D(c["limit"]) - D(c["spent"])) for c in everyday)
    assert D(summary["budgets_own_left"]) == own
    assert D(summary["used_elsewhere"]) == own - available
    causes = summary["used_elsewhere_because"]
    if own > available or left < 0:
        assert sum(D(c["amount"]) for c in causes) == own - left
        assert said
        for c in causes:
            assert c["lines"] == [] or sum(D(x["amount"]) for x in c["lines"]) == D(
                c["amount"]
            )
    else:
        assert causes == [] and said is None


def advice_and_dates(cal: dict) -> None:
    """What MITA suggests, the periods, the first screen and the dates are the
    same money (2.14.0): nothing on them is a figure of its own."""
    summary, position = cal["summary"], cal["month_position"]
    lines = {c["category"]: c for c in cal["categories"]}
    if summary["stated_monthly_income"] is not None and position != "past":
        rest = D(summary["stated_monthly_income"]) - D(summary["total_planned"])
        said = summary["income_not_in_plan"]
        assert said == (None if rest < 0 else format(rest, ".2f"))
        assert (summary["income_say"] is None) == (said is None)

    # a purchase keeps its date and its amount, whenever it was paid
    elsewhere = D(0)
    for c in lines.values():
        for p in c["purchases"]:
            parts = [(x["date"], D(x["amount"])) for x in p["paid_on"]]
            assert D(p["paid"]) == sum(a for _, a in parts) <= D(p["planned"])
            elsewhere += sum(a for day, a in parts if day != p["date"])
        assert sum(D(p["paid"]) for p in c["purchases"]) <= D(c["spent"])
    assert elsewhere == sum(D(x["amount"]) for d in cal["days"] for x in d["paid_here"])
    for d in cal["days"]:
        parts = ("planned_scheduled", "planned_flexible", "moved_by_payments")
        assert sum(D(d[k]) for k in parts) == D(d["planned"]), d["date"]

    if position == "past":
        assert cal["highlights"] == [] and cal["suggestions"] is None
        assert all(d["still_to_come"] is None for d in cal["days"])
        return
    # every budget's money is on its dates or on none, and in its periods
    found = {x["category"]: x for x in cal["suggestions"]["lines"]}
    dated: Dict[str, D] = {}
    for day in cal["suggestions"]["days"]:
        for item in day["items"]:
            line = lines[item["category"]]
            dated[day["date"]] = dated.get(day["date"], D(0)) + (
                D(item["amount"]) if line["spending_type"] == "planned" else D(0)
            )
            for p in line["purchases"]:
                if p["date"] == day["date"]:
                    assert D(item["amount"]) <= D(p["planned"]) - D(p["paid"])
    for name, line in found.items():
        assert D(line["suggested"]) + D(line["held"]) == D(lines[name]["available"])
        assert D(line["held_not_used"]) <= D(line["held"])
    for w in (cal["windows"] or {"lines": []})["lines"]:
        has = D(lines[w["line"]]["available"])
        assert D(w["available_in_windows"]) + D(w["held"]) == has, w["line"]
        assert D(w["remaining"]) - D(w["withheld"]) == has, w["line"]

    # the first screen: every budget once, never above what it has
    shown = {h["category"]: h for h in cal["highlights"]}
    assert len(shown) == len(cal["highlights"])
    assert set(shown) == {
        name
        for name, c in lines.items()
        if c["group"] == "everyday"
        and c["spending_type"] != "unplanned"
        and (D(c["limit"]) > 0 or D(c["planned"]) > 0)
    }
    for name, h in shown.items():
        assert 0 <= D(h["amount"]) <= D(lines[name]["available"]), name
        if h["kind"] in ("over", "used_up"):
            assert D(h["amount"]) == 0, name
        elif D(h["amount"]) == 0:
            # this period's share is spent and a later one has the rest: said
            # with its last day, never as a budget with nothing left
            assert h["until"] < cal["days"][-1]["date"] and "then" in h["detail"], h
    assert len([h for h in cal["highlights"] if h["question"]]) <= 1

    # what is still to come on a date: its unpaid bills, and the purchases
    # planned for it with the money they have now
    old_layout = any(c["spending_type"] == "legacy" for c in lines.values())
    due: Dict[str, D] = {}
    for b in cal["bills"]:
        due[b["date"]] = due.get(b["date"], D(0)) + D(b["outstanding"])
    for d in cal["days"]:
        if d["day_kind"] == "past":
            assert d["still_to_come"] is None
        elif not old_layout:
            expected = due.get(d["date"], D(0)) + dated.get(d["date"], D(0))
            assert D(d["still_to_come"]) == expected, d["date"]


# Daily averages: in get_calendar_month only with include_averages
AVERAGE_FIELDS = (
    "average_per_day",
    "average_from_today",
    "flexible_per_day",
    "flexible_per_day_rounded",
    "flexible_per_day_capped",
)
LINE_AVERAGE_FIELDS = (
    "left_per_day",
    "left_per_day_rounded",
    "left_per_week",
    "pace_per_day",
    "planned_per_day",
)


def without_averages(month: dict) -> dict:
    """The month as the model gets it by default (no averages)."""
    out = {k: v for k, v in month.items() if k not in ("averages",)}
    out["summary"] = {
        k: v for k, v in month["summary"].items() if k not in AVERAGE_FIELDS
    }
    if month.get("ahead"):
        out["ahead"] = {
            **month["ahead"],
            "week": {**month["ahead"]["week"], "even_share": None},
        }
    out["categories"] = [
        {k: v for k, v in line.items() if k not in LINE_AVERAGE_FIELDS}
        for line in month.get("categories", [])
    ]
    return out


def money(look: Look, *keys: str) -> Tuple[str, ...]:
    return tuple(look.summary[k] for k in keys)


# --- bills ----------------------------------------------------------------------------


async def test_a_bill_paid_on_its_due_date_where_the_plan_holds_it_moves_nothing(
    mcp, seed, connection
):
    m = mcp.at(NOW)
    user = await base_month(seed)
    await seed.scheduled(
        user, category="rent", amount=D("800.00"), scheduled_date=date(2026, 10, 1)
    )
    token = m.token(user)
    await pay_bills_on_time(m, token, rent_saved=True)
    seen = await look(m, token, connection, user)
    assert money(seen, "total_spent", "left_to_spend", "average_per_day") == (
        "900.00",
        "410.00",  # 1,610.00 - 900.00 - 300.00 set aside
        "34.17",  # 410.00 / 12
    )
    assert money(seen, "planned_after_today", "commitments_reserved") == (
        "160.00",  # groceries 12 x 10 + dining out 24th and 31st
        "0.00",  # both bills recorded
    )
    assert all(a == 0 for _p, _s, a in seen.rows.values())  # no rebalancing
    rent = seen.line("rent")
    assert (rent["group"], rent["planned"], rent["spent"]) == (
        "commitment",
        "800.00",
        "800.00",
    )


async def test_a_bill_paid_on_its_due_date_away_from_an_old_layout_moves_only_its_own_money(
    mcp, seed, connection
):
    """Utilities laid out on the 5th (a plan saved before bills went on their
    due dates); the saved bill is due on the 18th and paid then. The line's
    own €100 moves from the 5th to the 18th: nothing else moves, the dates
    ahead keep 160.00. (Until 2026-11-02 the 18th counted as €100 of
    overspending: €85 was taken from dining out and groceries ahead, the line
    planned €185 and the dates ahead fell to 80.00.)"""
    m = mcp.at(NOW)
    user = await base_month(seed)
    await seed.scheduled(
        user,
        category="utilities",
        amount=D("100.00"),
        scheduled_date=date(2026, 10, 18),
        merchant="Electricity",
    )
    token = m.token(user)
    await spend(m, token, 1, "800.00", "rent")
    await pay(m, token, 18, "100.00", "utilities")
    seen = await look(m, token, connection, user)
    assert money(seen, "left_to_spend", "average_per_day", "planned_after_today") == (
        "410.00",
        "34.17",
        "160.00",
    )
    assert planned(seen.rows, "utilities") == D("100.00")
    assert seen.rows[(5, "utilities")][0] == D("0.00")
    assert seen.rows[(18, "utilities")][:2] == (D("100.00"), D("100.00"))
    assert {d: seen.rows[(d, "groceries")][0] for d in (18, 19, 31)} == {
        18: D("10.00"),
        19: D("10.00"),
        31: D("10.00"),
    }
    assert seen.rows[(24, "dining out")][0] == D("20.00")
    assert all(a == 0 for _p, _s, a in seen.rows.values())  # no redistribution
    assert seen.summary["commitments_reserved"] == "0.00"
    assert seen.status["today"]["planned"] == "10.00"
    bill = next(b for b in seen.cal["bills"] if b["category"] == "utilities")
    assert (bill["date"], bill["in_plan"], bill["state"]) == (
        "2026-10-18",
        True,
        "paid",
    )
    assert (bill["paid"], bill["paid_dates"]) == ("100.00", ["2026-10-18"])


async def test_a_bill_paid_late_moves_its_own_money_to_the_day_paid(
    mcp, seed, connection
):
    """Rent planned on the 1st and paid on the 3rd: rent's own €800 moves to
    the 3rd; nothing is overspending and no other line gives. (Until
    2026-11-02 the whole €800 counted as overspending on the 3rd: €180 was
    taken from dining out and groceries ahead and rent planned €980.)"""
    m = mcp.at(NOW)
    user = await base_month(seed)
    token = m.token(user)
    await spend(m, token, 3, "800.00", "rent")
    await spend(m, token, 5, "100.00", "utilities")
    seen = await look(m, token, connection, user)
    assert planned(seen.rows, "rent") == D("800.00")
    assert seen.rows[(1, "rent")][0] == D("0.00")
    assert seen.rows[(3, "rent")][:2] == (D("800.00"), D("800.00"))
    assert planned(seen.rows, "groceries", days=range(20, 32)) == D("120.00")
    assert all(a == 0 for _p, _s, a in seen.rows.values())
    assert money(
        seen, "left_to_spend", "planned_after_today", "commitments_reserved"
    ) == ("410.00", "160.00", "0.00")
    assert seen.day(3)["state"] == "within"  # groceries 10 planned, nothing spent


async def test_a_bill_paid_early_is_held_once(mcp, seed, connection):
    """Home internet (€30, a saved bill due on the 27th, planned that day) paid
    on the 15th: the 27th's €30 moves to the 15th; dining out keeps its €20 on
    the 17th, 24th and 31st. (Until 2026-11-02 €30 was taken from dining out
    while the 27th kept its €30 — the bill planned twice.)"""
    m = mcp.at(NOW)
    user = await base_month(seed, extra={27: {"subscriptions": "30.00"}})
    await seed.scheduled(
        user,
        category="subscriptions",
        amount=D("30.00"),
        scheduled_date=date(2026, 10, 27),
        merchant="Home internet",
    )
    token = m.token(user)
    await pay_bills_on_time(m, token)
    await pay(m, token, 15, "30.00", "subscriptions")
    seen = await look(m, token, connection, user)
    assert planned(seen.rows, "subscriptions") == D("30.00")
    assert seen.rows[(27, "subscriptions")][0] == D("0.00")
    assert seen.rows[(15, "subscriptions")][:2] == (D("30.00"), D("30.00"))
    assert [seen.rows[(d, "dining out")][0] for d in (17, 24, 31)] == [D("20.00")] * 3
    assert all(a == 0 for _p, _s, a in seen.rows.values())
    assert money(
        seen, "left_to_spend", "planned_after_today", "commitments_reserved"
    ) == (
        "410.00",  # 1,640.00 - 930.00 - 300.00
        "160.00",  # groceries 120 + dining out 40; the 27th's 30 was paid
        "0.00",  # paid early: the 27th's 30.00 is not held again
    )
    assert seen.line("subscriptions")["group"] == "commitment"
    bill = next(b for b in seen.cal["bills"] if b["category"] == "subscriptions")
    assert (bill["date"], bill["state"], bill["paid_dates"]) == (
        "2026-10-27",
        "paid",
        ["2026-10-15"],
    )


async def test_two_bills_in_one_category(mcp, seed, connection):
    """Two saved subscriptions (12 on the 10th, 10 on the 15th), each planned
    on its date. Paid apart: nothing moves. Both paid on the 10th (two
    expenses, each recorded as its bill's payment): the 15th's €10 moves to
    the 10th; both bills show as paid. (Until 2026-11-02 the 10th was €10 over
    and dining out covered it.)"""
    extra = {10: {"subscriptions": "12.00"}, 15: {"subscriptions": "10.00"}}
    m = mcp.at(NOW)
    apart = await base_month(seed, extra=extra)
    together = await base_month(seed, extra=extra)
    for user in (apart, together):
        await seed.scheduled(
            user,
            category="subscriptions",
            amount=D("12.00"),
            scheduled_date=date(2026, 10, 10),
        )
        await seed.scheduled(
            user,
            category="subscriptions",
            amount=D("10.00"),
            scheduled_date=date(2026, 10, 15),
        )
    token = m.token(apart)
    await pay(m, token, 10, "12.00", "subscriptions", bill_amount="12.00")
    await pay(m, token, 15, "10.00", "subscriptions", bill_amount="10.00")
    seen = await look(m, token, connection, apart)
    assert all(a == 0 for _p, _s, a in seen.rows.values())
    assert [b["amount"] for b in seen.cal["bills"]] == ["12.00", "10.00"]

    token = m.token(together)
    await pay(m, token, 10, "12.00", "subscriptions", bill_amount="12.00")
    await pay(
        m, token, 10, "10.00", "subscriptions", bill_amount="10.00", due="2026-10-15"
    )
    seen = await look(m, token, connection, together)
    assert planned(seen.rows, "subscriptions") == D("22.00")
    assert seen.rows[(10, "subscriptions")][:2] == (D("22.00"), D("22.00"))
    assert seen.rows[(15, "subscriptions")][0] == D("0.00")
    assert [seen.rows[(d, "dining out")][0] for d in (17, 24, 31)] == [D("20.00")] * 3
    assert [(b["amount"], b["state"], b["paid"]) for b in seen.cal["bills"]] == [
        ("12.00", "paid", "12.00"),
        ("10.00", "paid", "10.00"),
    ]


async def test_a_payment_saved_after_its_due_day_starts_next_month(
    mcp, seed, connection
):
    """Childcare (180, day 5) saved on 19 October: first due 5 November. A
    payment is never due before its first date (owner decision 2026-11-29,
    MB-1; until then October held it as a commitment while drawing no bill),
    so October neither shows nor holds a childcare bill — its childcare money
    is everyday money — and November shows it on the 5th."""
    m = mcp.at(NOW)
    user = await base_month(seed, extra={5: {"childcare": "180.00"}})
    token = m.token(user)
    saved = structured(
        await m.call(
            token,
            "add_recurring_expense",
            {
                "name": "Kindergarten",
                "amount": "180.00",
                "category": "childcare",
                "recurrence": "monthly",
                "day_of_month": 5,
                "idempotency_key": key(),
            },
        )
    )
    assert saved["next_due_date"] == "2026-11-05"
    await pay_bills_on_time(m, token)
    october = await look(m, token, connection, user)
    assert october.line("childcare")["group"] == "everyday"
    assert [b["category"] for b in october.cal["bills"]] == []
    november = structured(
        await m.call(token, "get_calendar_month", {"year": 2026, "month": 11})
    )
    assert [(b["date"], b["amount"]) for b in november["bills"]] == [
        ("2026-11-05", "180.00")
    ]


async def test_a_payment_that_is_not_running_yet_is_everyday_money(
    mcp, seed, connection
):
    """A monthly payment first due on 7 December does not count in October:
    the childcare line stays everyday money and no bill is shown."""
    m = mcp.at(NOW)
    user = await base_month(seed, extra={5: {"childcare": "180.00"}})
    await seed.scheduled(
        user, category="childcare", amount=D("180.00"), scheduled_date=date(2026, 12, 7)
    )
    token = m.token(user)
    await pay_bills_on_time(m, token)
    seen = await look(m, token, connection, user)
    assert seen.line("childcare")["group"] == "everyday"
    assert seen.cal["bills"] == []
    assert seen.summary["everyday_planned"] == "590.00"  # 410 + 180


async def test_without_saved_payments_only_the_essentials_are_commitments(
    mcp, seed, connection
):
    m = mcp.at(NOW)
    user = await base_month(seed, extra={7: {"subscriptions": "15.00"}})
    token = m.token(user)
    await pay_bills_on_time(m, token)
    seen = await look(m, token, connection, user)
    assert seen.cal["bills"] == []
    groups = {x["category"]: x["group"] for x in seen.cal["categories"]}
    assert groups["rent"] == groups["utilities"] == "commitment"
    assert groups["subscriptions"] == "everyday"  # no saved payment behind it
    assert groups[SAVINGS] == "set_aside"


# --- everyday spending ------------------------------------------------------------------


async def test_a_partly_spent_day(mcp, seed, connection):
    m = mcp.at(NOW)
    user = await base_month(seed)
    token = m.token(user)
    await pay_bills_on_time(m, token)
    await spend(m, token, 19, "4.00", "groceries")
    seen = await look(m, token, connection, user)
    day = seen.day(19)
    assert (
        day["state"],
        day["planned_everyday"],
        day["spent_everyday"],
        day["everyday_left"],
    ) == (
        "within",
        "10.00",
        "4.00",
        "6.00",
    )
    assert (seen.status["today"]["planned"], seen.status["today"]["remaining"]) == (
        "10.00",
        "6.00",
    )
    assert all(a == 0 for _p, _s, a in seen.rows.values())


async def test_money_left_on_earlier_dates_rolls_into_the_average(
    mcp, seed, connection
):
    """Nothing spent on groceries or dining so far: the average counts the
    unspent earlier money (rule D, as today), the dates ahead keep their own
    plan. Gap = groceries 1st-19th 190.00 + dining out 3/10/17 60.00."""
    m = mcp.at(NOW)
    user = await base_month(seed)
    token = m.token(user)
    await pay_bills_on_time(m, token)
    seen = await look(m, token, connection, user)
    assert money(seen, "left_to_spend", "planned_after_today", "average_per_day") == (
        "410.00",
        "160.00",
        "34.17",
    )
    gap = D(seen.summary["left_to_spend"]) - D(seen.summary["planned_after_today"])
    assert gap == D("250.00")


async def test_overspending_a_flexible_line_takes_from_later_dates_today(
    mcp, seed, connection
):
    """€50 of groceries on the 12th (plan 10): €40 over. Dining out gives
    50 % of 17/24/31 (€30); groceries cannot give to itself; rent, utilities
    and Savings never give. €10 stays uncovered and the month shows it."""
    m = mcp.at(NOW)
    user = await base_month(seed)
    token = m.token(user)
    await pay_bills_on_time(m, token)
    await spend(m, token, 12, "50.00", "groceries")
    seen = await look(m, token, connection, user)
    assert seen.rows[(12, "groceries")][:2] == (D("40.00"), D("50.00"))
    assert [seen.rows[(d, "dining out")][0] for d in (17, 24, 31)] == [D("10.00")] * 3
    assert seen.rows[(1, SAVINGS)][0] == D("300.00")
    assert money(seen, "left_to_spend", "average_per_day", "planned_after_today") == (
        "360.00",  # 1,610.00 - 950.00 - 300.00
        "30.00",
        "140.00",
    )
    # The €10 nothing could cover keeps the 12th over: plan now 40, spent 50.
    assert (seen.day(12)["state"], seen.day(12)["planned_everyday"]) == (
        "over",
        "40.00",
    )


async def test_overspending_on_the_last_day_stays_uncovered(mcp, seed, connection):
    """The same €40 over on the month's last day: no later date is left to
    take from, so nothing moves — not the same day's dining out, not rent,
    utilities or Savings. The whole €40 stays uncovered and the 31st shows
    it. Pinned while fixing the independent review of 2026-12-21, which
    asked to keep this behaviour (and the 50 % donor ceiling above)."""
    m = mcp.at(datetime(2026, 10, 31, 12, 0, tzinfo=timezone.utc))
    user = await base_month(seed)
    token = m.token(user)
    await pay_bills_on_time(m, token)
    await spend(m, token, 31, "50.00", "groceries")
    seen = await look(m, token, connection, user, today=date(2026, 10, 31))
    assert seen.rows[(31, "groceries")][:2] == (D("10.00"), D("50.00"))
    assert seen.rows[(31, "dining out")][0] == D("20.00")
    assert all(a == D("0") for _p, _s, a in seen.rows.values())
    assert money(seen, "left_to_spend", "planned_after_today") == ("360.00", "0.00")
    assert (seen.day(31)["state"], seen.day(31)["planned_everyday"]) == (
        "over",
        "30.00",
    )


async def test_savings_and_goal_money_never_pay_for_overspending(mcp, seed, connection):
    m = mcp.at(NOW)
    user = await base_month(seed)
    goal = await seed.goal(user, title="Holiday", target_amount=D("600.00"))
    for day in range(20, 32):
        await seed.plan(user, date(2026, 10, day), {"goal_savings": "5.00"}, goal=goal)
    token = m.token(user)
    await pay_bills_on_time(m, token)
    await spend(m, token, 12, "50.00", "groceries")
    seen = await look(m, token, connection, user)
    assert planned(seen.rows, "goal_savings") == D("60.00")
    assert all(
        a == 0
        for (d, c), (_p, _s, a) in seen.rows.items()
        if c in ("goal_savings", SAVINGS)
    )
    assert money(seen, "savings_set_aside", "left_to_spend", "average_per_day") == (
        "360.00",  # 300 + 12 x 5
        "360.00",
        "30.00",
    )


async def test_today_s_savings_slice_is_not_today_s_spending_anywhere(
    mcp, seed, connection
):
    """F-9 (fixed): with €10 of Savings planned today, ChatGPT's today and the
    mobile day figure (live_status, route test in app/tests) are both the €10
    of groceries; the stored rows of the day hold €20."""
    m = mcp.at(NOW)
    user = await base_month(seed, extra={19: {SAVINGS: "10.00"}})
    token = m.token(user)
    await pay_bills_on_time(m, token)
    seen = await look(m, token, connection, user)
    assert seen.status["today"]["planned"] == "10.00"
    stored_day = sum(
        (p for (d, _c), (p, _s, _a) in seen.rows.items() if d == 19), D("0")
    )
    assert stored_day == D("20.00")


async def test_a_corrected_then_deleted_expense_leaves_the_plan_as_it_was(
    mcp, seed, connection
):
    m = mcp.at(NOW)
    user = await base_month(seed)
    token = m.token(user)
    await pay_bills_on_time(m, token)
    before = await plan_rows(connection, user)
    ref = await spend(m, token, 12, "50.00", "groceries")
    moved = await plan_rows(connection, user)
    assert moved[(17, "dining out")][0] == D("10.00")
    structured(
        await m.call(token, "update_transaction", {"ref": ref, "amount": "8.00"})
    )
    corrected = await look(m, token, connection, user)
    assert {k: v[0] for k, v in corrected.rows.items()} == {
        k: v[0] for k, v in before.items()
    }
    assert corrected.summary["total_spent"] == "908.00"
    structured(await m.call(token, "delete_transaction", {"ref": ref}))
    deleted = await look(m, token, connection, user)
    assert {k: v[0] for k, v in deleted.rows.items()} == {
        k: v[0] for k, v in before.items()
    }
    assert all(a == 0 for _p, _s, a in deleted.rows.values())
    assert deleted.summary["total_spent"] == "900.00"


# --- days, months, users -----------------------------------------------------------------


async def test_expenses_near_midnight_in_sofia_land_on_the_local_day(
    mcp, seed, connection
):
    """EEST (UTC+3): 20:59 UTC on the 14th is 23:59 on the 14th; 21:30 UTC is
    00:30 on the 15th. Every surface puts them on those local days."""
    m = mcp.at(NOW)
    user = await base_month(seed)
    await seed.txn(
        user, "7.00", "groceries", datetime(2026, 10, 14, 20, 59, tzinfo=timezone.utc)
    )
    await seed.txn(
        user, "9.00", "groceries", datetime(2026, 10, 14, 21, 30, tzinfo=timezone.utc)
    )
    token = m.token(user)
    await pay_bills_on_time(m, token)  # a ledger write rebuilds the month
    seen = await look(m, token, connection, user)
    assert (seen.day(14)["spent"], seen.day(15)["spent"]) == ("7.00", "9.00")
    assert (seen.rows[(14, "groceries")][1], seen.rows[(15, "groceries")][1]) == (
        D("7.00"),
        D("9.00"),
    )


async def test_the_night_daylight_saving_time_ends(mcp, seed, connection):
    """25 October 2026 has 25 hours in Sofia (04:00 EEST -> 03:00 EET).
    00:30 UTC is 03:30 EEST and 21:30 UTC is 23:30 EET: both on the 25th."""
    later = datetime(2026, 10, 26, 12, 0, tzinfo=timezone.utc)
    m = mcp.at(later)
    user = await base_month(seed)
    await seed.txn(
        user, "3.00", "groceries", datetime(2026, 10, 25, 0, 30, tzinfo=timezone.utc)
    )
    await seed.txn(
        user, "4.00", "groceries", datetime(2026, 10, 25, 21, 30, tzinfo=timezone.utc)
    )
    await seed.txn(
        user, "5.00", "groceries", datetime(2026, 10, 25, 22, 30, tzinfo=timezone.utc)
    )
    token = m.token(user)
    await pay_bills_on_time(m, token)
    seen = await look(m, token, connection, user, today=date(2026, 10, 26))
    assert (seen.day(25)["spent"], seen.day(26)["spent"]) == ("7.00", "5.00")
    assert seen.forecast["days_remaining"] == 5


async def test_a_month_without_a_saved_plan(mcp, seed, connection):
    """No plan: spending only on every surface; nothing invented."""
    m = mcp.at(NOW)
    user = await seed.user(tz=TZ, currency="EUR", income="3000.00")
    token = m.token(user)
    await spend(m, token, 12, "25.00", "groceries")
    seen = await look(m, token, connection, user)
    assert seen.cal["plan_status"] == "not_generated"
    assert seen.forecast["plan_status"] == "not_generated"
    assert seen.forecast["safe_daily_limit"] is None
    assert (seen.summary["total_planned"], seen.summary["average_per_day"]) == (
        None,
        None,
    )
    assert seen.summary["total_spent"] == "25.00"
    assert seen.day(12)["state"] == "unplanned"


async def test_once_the_mobile_app_plans_the_month_every_surface_agrees(
    mcp, seed, connection, monkeypatch
):
    """The mobile endpoints generate a missing month before reading it
    (``ensure_month_plan``); MCP read tools never write. After the app has
    generated it, the ChatGPT tools and the mobile forecast agree."""
    from sqlalchemy.orm import Session

    import app.services.monthly_plan_service as plans
    from app.services.monthly_plan_service import ensure_month_plan

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW if tz else NOW.replace(tzinfo=None)

    # A fresh account's past months are never generated, judged by the wall
    # clock: the app plans this test's October on a day in October.
    monkeypatch.setattr(plans, "datetime", Frozen)
    m = mcp.at(NOW)
    user = await seed.user(tz=TZ, currency="EUR", income="3000.00")

    def materialize(sync_connection):
        session = Session(
            bind=sync_connection, join_transaction_mode="create_savepoint"
        )
        try:
            ensure_month_plan(session, user.id, 2026, 10)
        finally:
            session.close()

    await connection.run_sync(materialize)
    token = m.token(user)
    await spend(m, token, 12, "25.00", "groceries")
    seen = await look(m, token, connection, user)
    assert seen.cal["plan_status"] == "generated"
    assert D(seen.summary["total_planned"]) > 0


async def test_a_future_month(mcp, seed, connection):
    m = mcp.at(NOW)
    user = await base_month(seed)
    for day in range(1, 31):
        allocations = {"groceries": "10.00"}
        if day == 1:
            allocations.update({"rent": "800.00", SAVINGS: "300.00"})
        await seed.plan(user, date(2026, 11, day), allocations, stale_spent="0.00")
    token = m.token(user)
    await pay_bills_on_time(m, token)
    seen = await look(m, token, connection, user, month=11)
    assert seen.cal["month_position"] == "future"
    assert money(seen, "left_to_spend", "average_per_day", "planned_after_today") == (
        "300.00",  # 1,400.00 - 300.00 set aside - 800.00 rent held until recorded
        "10.00",  # 300.00 / 30
        "1100.00",
    )
    assert seen.summary["commitments_reserved"] == "800.00"
    assert all(x["spent"] is None for x in seen.cal["days"])
    assert {x["state"] for x in seen.cal["days"]} == {"planned"}


async def test_a_previous_month(mcp, seed, connection):
    m = mcp.at(NOW)
    user = await base_month(seed)
    for day in range(1, 31):
        await seed.plan(user, date(2026, 9, day), {"groceries": "10.00"})
    token = m.token(user)
    await spend(m, token, 3, "25.00", "groceries", month=9)  # rebuilds September
    seen = await look(m, token, connection, user, month=9)
    assert seen.cal["month_position"] == "past"
    assert money(seen, "total_planned", "total_spent", "left_to_spend") == (
        "300.00",
        "25.00",
        "275.00",
    )
    assert seen.summary["days_remaining"] == 0


async def test_two_users_never_touch_each_others_money(mcp, seed, connection):
    m = mcp.at(NOW)
    alice = await base_month(seed)
    bob = await base_month(seed)
    bob_before = await plan_rows(connection, bob)
    token = m.token(alice)
    await pay_bills_on_time(m, token)
    await spend(m, token, 12, "50.00", "groceries")
    alice_seen = await look(m, token, connection, alice)
    assert alice_seen.summary["total_spent"] == "950.00"
    assert {k: v[0] for k, v in (await plan_rows(connection, bob)).items()} == {
        k: v[0] for k, v in bob_before.items()
    }
    bob_token = m.token(bob)
    await spend(m, bob_token, 2, "3.00", "groceries")
    bob_seen = await look(m, bob_token, connection, bob)
    assert bob_seen.summary["total_spent"] == "3.00"
    assert all(a == 0 for _p, _s, a in bob_seen.rows.values())


# --- the review month (F-8 as found) -----------------------------------------------------

REVIEW_NOW = datetime(2026, 10, 24, 12, 0, tzinfo=timezone.utc)
REVIEW_SPENDING = [
    (1, "850.00", "rent"),
    (1, "38.40", "groceries"),
    (2, "6.80", "dining"),
    (3, "64.20", "groceries"),
    (4, "18.00", "entertainment"),
    (5, "180.00", "childcare"),
    (6, "22.15", "groceries"),
    (7, "55.00", "gas"),
    (8, "12.40", "dining"),
    (9, "41.90", "groceries"),
    (10, "74.50", "dining"),
    (11, "29.99", "shopping"),
    (12, "16.30", "healthcare"),
    (13, "33.75", "groceries"),
    (14, "7.20", "public_transport"),
    (15, "48.60", "groceries"),
    (16, "21.40", "dining"),
    (17, "86.30", "groceries"),
    (18, "95.00", "utilities"),
    (19, "9.50", "dining"),
    (20, "27.80", "groceries"),
    (21, "52.00", "gas"),
    (22, "14.90", "entertainment"),
    (23, "39.60", "groceries"),
    (24, "23.40", "groceries"),
]


async def test_f8_review_month(mcp, seed, connection):
    """The account behind F-8, entered through MITA's tools exactly as the
    calendar review did on 24 October (income 3,200, savings target 400,
    rent / kindergarten / utilities / internet saved, the reviewed budget, a
    goal, the month's expenses). Home internet 30.00 (saved, due on the 27th,
    not recorded) is held (R3); medical insurance 134.40 is the budget
    engine's allowance, never recorded against, so it stays everyday money:
    left 823.91 and 117.70 a day.

    Since 2026-11-02 (owner decision, F-8) the reviewed budget plans each
    bill in full on its due date and a bill line is never a donor: the bills,
    paid on their dates, move nothing; utilities and kindergarten plan one
    bill each (95.00, 180.00 — they were 190.00 and 231.04) and the internet
    bill keeps its 30.00 (it was cut to 9.17). The plan for 25-31 Oct is
    282.25 before the month's expenses (299.95 with the old layout) and 61.53
    after them (12.16): what still drained it was everyday spending recorded
    under the API's names (F-2) and groceries' pace — the per-date rule for
    everyday lines, kept by the owner.

    F-2 fixed (owner brief 2026-12-09, ``app/services/expense_lines.py``):
    dining, fuel, entertainment, healthcare and public transport count on
    their own lines, which settle within themselves (R2); only spending
    beyond a line's month and spending with no line of its own moves money."""
    m = mcp.at(REVIEW_NOW)
    user = await seed.user(income="0", onboarded=False, name=None, country="ZZ")
    token = m.token(user)
    structured(
        await m.call(
            token,
            "update_financial_profile",
            {
                "monthly_net_income": "3200.00",
                "currency": "EUR",
                "timezone": TZ,
                "household_size": 3,
                "monthly_savings_target": "400.00",
            },
        )
    )
    # The bills were saved before October began, so October is their first
    # month; saved on the 24th, the first three would first be due in
    # November (MB-1, test_first_occurrence.py).
    early = m.at(datetime(2026, 9, 30, 12, 0, tzinfo=timezone.utc))
    for name, amount, category, day in (
        ("Apartment rent", "850.00", "rent", 1),
        ("Kindergarten", "180.00", "childcare", 5),
        ("Electricity and water", "95.00", "utilities", 18),
        ("Home internet", "30.00", "subscriptions", 27),
    ):
        structured(
            await early.call(
                early.token(user),
                "add_recurring_expense",
                {
                    "name": name,
                    "amount": amount,
                    "category": category,
                    "recurrence": "monthly",
                    "day_of_month": day,
                    "idempotency_key": key(),
                },
            )
        )
    preview = structured(
        await m.call(token, "preview_monthly_budget", {"month": "2026-10"})
    )
    structured(
        await m.call(
            token,
            "save_monthly_budget",
            {"draft_token": preview["draft_token"], "preliminary_confirmed": True},
        )
    )
    structured(
        await m.call(
            token,
            "create_savings_goal",
            {
                "title": "Family holiday",
                "target_amount": "1200.00",
                "target_date": "2027-06-30",
                "category": "travel",
                "idempotency_key": key(),
            },
        )
    )
    base = await plan_rows(connection, user)
    base_ahead = sum(
        (
            p
            for (d, c), (p, _s, _a) in base.items()
            if d > 24 and c not in (SAVINGS, "goal_savings")
        ),
        D("0"),
    )

    # Every MITA line is a flexible budget (no stated pattern): its amount
    # over the 31 days, the leftover cents on its first days, so each of
    # 25-31 Oct holds the floor of its daily share; plus the internet bill
    # on the 27th.
    def last_week(amount: str) -> Decimal:
        cents = int(D(amount) * 100)
        share, rest = divmod(cents, 31)
        return D(7 * share + max(0, rest - 24)) / 100

    flexible_ahead = sum(
        (last_week(a["amount"]) for a in preview["category_allocations"]), D("0")
    )
    assert flexible_ahead == D("353.81")
    assert base_ahead == flexible_ahead + D("30.00") == D("383.81")
    # The three bills paid this month are recorded as those payments (only
    # such an expense pays a saved payment, 2026-11-03); the rest are
    # ordinary expenses.
    refs = {
        name: await obligation_ref(m, token, merchant=name)
        for name in ("Apartment rent", "Kindergarten", "Electricity and water")
    }
    paid_as = {
        (1, "rent"): "Apartment rent",
        (5, "childcare"): "Kindergarten",
        (18, "utilities"): "Electricity and water",
    }
    items = [
        (
            {"amount": a, "obligation_ref": refs[paid_as[(d, c)]]}
            if (d, c) in paid_as
            else {"amount": a, "category": c}
        )
        | {"date": date(2026, 10, d).isoformat()}
        for d, a, c in REVIEW_SPENDING
    ]
    structured(
        await m.call(
            token, "add_transactions", {"expenses": items, "idempotency_key": key()}
        )
    )
    seen = await look(m, token, connection, user, today=date(2026, 10, 24))
    # The month's money is what it was: only where it sits by date changed.
    assert money(
        seen,
        "total_planned",
        "total_spent",
        "left_to_spend",
        "average_per_day",
        "commitments_reserved",
    ) == ("3160.84", "1869.09", "823.91", "117.70", "30.00")
    # 25-31 Oct: 383.81 planned before the month's expenses, 173.94 after
    # them (79.54 before F-2 was fixed, 61.53 under the per-date rule of
    # 2.5.0, 12.16 before F-8). By line, 25-31 Oct after the expenses: the
    # internet bill 30.00, insurance medical 30.31 and public transport 75.84
    # untouched (never donors / protected), out-of-pocket medical 17.21,
    # fuel 9.66, clothing 7.28, entertainment 2.10, hobbies 0.91, dining out
    # 0.63, groceries 0.00 (its own spending beyond its first 24 days took
    # its 56.35, the rest is over) — 173.94.
    assert seen.summary["planned_after_today"] == "173.94"
    lines = {
        x["category_label"]: (x["spending_type"], x["planned"], x["spent"])
        for x in seen.cal["categories"]
    }
    assert lines["Electricity and water"] == ("obligation", "95.00", "95.00")
    assert lines["Kindergarten"] == ("obligation", "180.00", "180.00")
    assert lines["Apartment rent"] == ("obligation", "850.00", "850.00")
    assert lines["Home internet"] == ("obligation", "30.00", "0.00")  # due the 27th
    assert lines["Medical insurance"][0] == "flexible"  # MITA's suggestion, no date
    bills = {
        x["category"]
        for x in seen.cal["categories"]
        if x["spending_type"] == "obligation"
    }
    assert all(a == 0 for (_d, c), (_p, _s, a) in seen.rows.items() if c in bills)
    # What still moves between lines: only spending beyond a line's month —
    # groceries 426.10 against 249.60, 176.50 — and spending with no line of
    # its own (shopping 29.99): 206.49. Before F-2 was fixed, dining, gas,
    # entertainment, healthcare and public transport (288.00 of spending,
    # all within their own lines' months) had no line of their own and were
    # covered from other lines as far as the dates ahead allowed: 490.02
    # moved (656.19 in 2.5.0).
    moved = sum((a for _p, _s, a in seen.rows.values() if a > 0), D("0"))
    assert moved == D("206.49") == D("176.50") + D("29.99")

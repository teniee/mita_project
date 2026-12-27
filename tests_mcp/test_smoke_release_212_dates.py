"""``scripts/mcp/smoke_release_212.py`` on any run date (owner brief
2026-12-20, §6).

The smoke's own scenario — the same functions it runs over HTTP against
staging — driven in process at fixed clocks, so its expectations are proved
on the dates that broke it: it assumed bills due on the 26th and the 28th
(310.00 this month), a rent first due next month and 2026's US figures. Here:
the 1st (the rent saved on its day is due today; no earlier part of the
month to ask about), the date it was written on, after the 28th, the last
day of a month (next month is January: a 2027 plan previewed in 2026), the
1st of January (the US figures provisional), the last day of a 28-day
February and a later year (the 2025 dollars refused). Every expectation
comes from ``expectations(today)``; none is loosened for a date.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "smoke_release_212", ROOT / "scripts/mcp/smoke_release_212.py"
)
smoke = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = smoke  # its dataclass looks itself up there
_spec.loader.exec_module(smoke)

RUN_DATES = [
    date(2026, 12, 1),  # the 1st
    date(2026, 12, 18),  # the date the smoke was written on
    date(2026, 12, 29),  # after the 28th
    date(2026, 12, 31),  # the last day; next month is January 2027
    date(2027, 1, 1),  # January 1: the US figures provisional
    date(2027, 1, 31),  # the last day of January; next month has 28 days
    date(2027, 2, 28),  # the last day of a 28-day February
    date(2028, 1, 3),  # a later year: the 2025 dollars refused
]


class InProcess:
    """The smoke's ``Session.call`` on the in-process service, at a clock."""

    def __init__(self, m, token):
        self.m, self.token = m, token

    async def call(self, tool, args=None, *, ok=True):
        result = await self.m.call(self.token, tool, args or {})
        if ok:
            smoke.check(
                f"{tool} succeeds", not result.is_error, str(result.content)[:300]
            )
            return result.structured_content
        return result


@pytest.fixture
def checks(monkeypatch):
    """The smoke's checks, failing the test with their name (the script
    exits instead)."""
    passed = []

    def check(name, ok, detail=""):
        assert ok, f"{name}: {detail[:300]}"
        passed.append(name)

    monkeypatch.setattr(smoke, "check", check)
    return passed


async def fresh_account(seed):
    """As a ChatGPT sign-up leaves it: nothing stated."""
    return await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )


@pytest.mark.parametrize("day", RUN_DATES, ids=str)
async def test_the_smoke_holds_on_this_run_date(mcp, seed, checks, day):
    at = mcp.at(datetime(day.year, day.month, day.day, 18, 0, tzinfo=timezone.utc))
    s = InProcess(at, at.token(await fresh_account(seed)))  # 10:00 in Los Angeles
    await smoke.onboarding(s)
    await smoke.a_preliminary_plan_needs_a_choice(s)
    today = date.fromisoformat((await s.call("get_spending_now"))["date"])
    assert today == day
    x = smoke.expectations(today)
    refs = await smoke.bills(s, x)
    await smoke.us_amounts_and_save(s, x)
    await smoke.a_schedule_alone_is_named(s)
    await smoke.current_periods(s, x)
    await smoke.expense_lifecycle(s, x)
    await smoke.one_amount_per_budget(s, x)
    await smoke.a_gift_on_one_day(s, x)
    await smoke.a_one_time_cost(s, x)
    await smoke.next_month_periods(s, x)
    token_info = await smoke.reviews(s, refs, x)
    await smoke.the_state_is_forgotten(s)
    await smoke.the_state_stays_forgotten(s, x)
    other = InProcess(at, at.token(await fresh_account(seed)))
    await smoke.isolation(other, refs, token_info["review_token"])
    assert len(checks) >= 80, checks


def test_what_each_run_date_implies():
    """The expectations themselves, by hand."""
    first = smoke.expectations(date(2026, 12, 1))
    assert (first.car_day, first.gym_day, first.rent_this_month) == (2, 4, True)
    assert (first.held(), first.rent_due) == ("1710.00", date(2026, 12, 1))
    assert first.earlier_question is False
    assert first.daily_traps == ("6.45", "6.67")  # 200 ÷ 31, ÷ 30 after today

    mid = smoke.expectations(date(2026, 12, 18))
    assert (mid.car_day, mid.gym_day, mid.held()) == (19, 21, "310.00")
    assert mid.rent_due == date(2027, 1, 1) and mid.earlier_question is True
    assert mid.daily_traps == ("14.29", "15.38", "6.45")  # 200 ÷ 14, 13, 31
    assert (mid.us_amounts, mid.us_amounts_next) == ("current", "provisional")

    last = smoke.expectations(date(2027, 2, 28))
    assert (last.car_day, last.gym_day, last.held()) == (28, 28, "310.00")
    assert last.daily_traps == ("7.14",)  # 200 ÷ 28; one day left is the line
    assert (last.us_amounts, last.position) == ("provisional", "provisional")

    later = smoke.expectations(date(2028, 1, 3))
    assert (later.us_amounts, later.us_amounts_next) == ("refused", "refused")
    assert later.held(car=False, rent="1450.00") == "40.00"
    assert first.held(car=False, rent="1450.00") == "1490.00"
    assert smoke.amounts_in({"a": "16.45", "b": "$6.45"}) == {"16.45", "6.45"}
    assert Decimal(smoke.cents(Decimal("200") / 3)) == Decimal("66.67")

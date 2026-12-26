"""The month's forecast for the mobile API, and what it leaves for one date.

``GET /budget/forecast`` and the app's answers about a single day read the same
month: the stored plan, its unpaid bills held (``obligation_lines``) and the
income on file (``income_fit``). A date's plan rows know nothing of the rest of
the month. When the month asks for more than the income, what they offer is
limited here to what the whole month still has: MITA never says there is more
to spend than that (owner decision 2026-12-23).

In a month the income covers, a date keeps its rows as they are: a saved bill
paid in the app stays held until it is linked in ChatGPT (see ``app_month``),
and that must not read as an empty day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Dict, Iterable, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.category_priority import is_set_aside
from app.services.core.engine.budget_forecast_engine import (
    DailyPlanData,
    ForecastResult,
    GoalData,
    compute_forecast,
    held_for_bills,
)
from app.services.financial_features import enabled
from app.services.monthly_plan_service import (
    base_totals_by_category,
    goal_reservations,
    month_plan_rows,
    stated_income,
)
from app.services.obligation_lines import (
    month_commitments,
    month_is_keyed,
    paid_without_linking,
    plan_shortfall,
)

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class AppMonth:
    forecast: ForecastResult
    # what the month holds for bills not paid yet, by plan line
    held: Dict[str, Decimal]

    def day_budget(
        self, rows: Iterable[Tuple[Optional[str], Decimal, Decimal]]
    ) -> Decimal:
        """What the plan of one date still means. ``rows``: its lines, or some
        of them, as (line, planned, spent). What the month holds for a bill is
        there for that bill, and savings are savings; everything else together
        is no more than what the month has left."""
        planned = free = ZERO
        for category, amount, spent in rows:
            line = category or ""
            planned += amount
            unspent = max(ZERO, amount - spent)
            if not is_set_aside(line):
                free += unspent - min(unspent, self.held.get(line, ZERO))
        if self.forecast.income_shortfall is None:
            return planned
        left = max(ZERO, self.forecast.left_to_spend)
        return planned - max(ZERO, free - left)

    def left_of(self, line: Optional[str], planned: Decimal, spent: Decimal) -> Decimal:
        """What is left of one budget, for the month or for one date of it."""
        return self.day_budget([(line, planned, spent)]) - spent


def app_month(
    db: Session,
    user_id: UUID,
    year: int,
    month: int,
    today: date,
    goals: Sequence[GoalData] = (),
) -> AppMonth:
    """The stored month as ChatGPT's ``get_budget_forecast`` has it. This app
    cannot link an expense to a saved payment, and only a link pays one:
    spending recorded on a bill's line uses only the line's money that is not a
    bill (``paid_without_linking``), so it is never held twice and never
    releases a bill. A bill paid in the app stays held until the user links
    that expense in ChatGPT (owner decision 2026-11-21 on PR #288 review G0-01,
    option 1)."""
    rows = month_plan_rows(db, user_id, year, month)
    base = base_totals_by_category(rows)
    commitments = month_commitments(
        db, user_id, year, month, base, month_is_keyed(r.category for r in rows)
    )
    income = stated_income(db, user_id)
    plans = [
        DailyPlanData(
            date=r.date.date() if hasattr(r.date, "date") else r.date,
            category=r.category or "other",
            planned_amount=Decimal(str(r.planned_amount or 0)),
            spent_amount=Decimal(str(r.spent_amount or 0)),
        )
        for r in rows
    ]
    paid = paid_without_linking(
        commitments,
        {
            line: sum((p.spent_amount for p in plans if p.category == line), ZERO)
            for line in commitments.paid
        },
    )
    facts = None
    from app.db.models import User

    if (
        rows
        and (today.year, today.month) == (year, month)
        and (user := db.get(User, user_id)) is not None
        and enabled("FORECAST_V2", user)
    ):
        from app.services.forecast_evidence import evidence

        facts = evidence(
            db,
            user_id,
            year,
            month,
            today,
            rows,
            currency=user.currency,
        )
    return AppMonth(
        forecast=compute_forecast(
            daily_plans=plans,
            goals=list(goals),
            evidence=facts,
            year=year,
            month=month,
            today=today,
            commitments=commitments.needs,
            commitments_paid=paid,
            monthly_income=income,
            income_shortfall=plan_shortfall(
                commitments, base, goal_reservations(rows), income
            ),
        ),
        held=held_for_bills(plans, commitments.needs, paid),
    )

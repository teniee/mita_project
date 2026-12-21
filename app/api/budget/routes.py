import logging
from calendar import monthrange
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Body, Depends
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.async_session import get_async_db
from app.db.models.daily_plan import DailyPlan
from app.db.models.goal import Goal

# assumes User is defined in models
from app.db.models.user import User

# Import real services
from app.services.core.behavior.behavioral_budget_allocator import (
    allocate_behavioral_budget,
)
from app.services.core.engine.budget_auto_adapter import adapt_category_weights
from app.services.core.engine.budget_forecast_engine import (
    DailyPlanData,
    GoalData,
    compute_forecast,
)
from app.services.core.engine.budget_logic import generate_budget_from_answers
from app.services.core.engine.budget_mode_selector import resolve_budget_mode
from app.services.core.engine.budget_suggestion_engine import suggest_budget_adjustments
from app.services.core.engine.user_budget_lines import PlanDoesNotFit
from app.services.core.income_classification_service import IncomeClassificationService
from app.services.monthly_plan_service import (
    base_totals_by_category,
    ensure_month_plan_async,
)
from app.services.obligation_lines import (
    month_commitments,
    month_is_keyed,
    paid_without_linking,
)
from app.utils.response_wrapper import success_response

from app.api.budget.services import fetch_remaining_budget  # isort:skip
from app.api.budget.services import fetch_spent_by_category  # isort:skip


router = APIRouter(prefix="/budget", tags=["budget"])


@router.get("/spent")
async def spent(
    year: Optional[int] = None,
    month: Optional[int] = None,
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Return spending amounts grouped by category."""
    if not isinstance(user, User):
        user = get_current_user()  # type: ignore
    if not isinstance(db, AsyncSession):
        raise TypeError("Expected AsyncSession")  # type: ignore

    now = datetime.now(timezone.utc)
    year = year or now.year
    month = month or now.month
    # fetch_spent_by_category is sync (BudgetTracker uses db.query) — bridge
    # via run_sync; the raw AsyncSession would raise inside the tracker.
    result = await db.run_sync(
        lambda sync_session: fetch_spent_by_category(sync_session, user.id, year, month)
    )
    return success_response(result)


@router.get("/remaining")
async def remaining(
    year: Optional[int] = None,
    month: Optional[int] = None,
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Return the remaining budget for the month."""
    if not isinstance(user, User):
        user = get_current_user()  # type: ignore
    if not isinstance(db, AsyncSession):
        raise TypeError("Expected AsyncSession")  # type: ignore

    now = datetime.now(timezone.utc)
    year = year or now.year
    month = month or now.month
    # fetch_remaining_budget is sync (BudgetTracker uses db.query) — bridge via
    # run_sync; calling it with the raw AsyncSession raised inside the tracker
    # and surfaced as a 500 on every dashboard load.
    result = await db.run_sync(
        lambda sync_session: fetch_remaining_budget(sync_session, user.id, year, month)
    )
    return success_response(result)


@router.get("/suggestions")
async def get_budget_suggestions(
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Get AI-powered budget suggestions based on actual spending patterns"""
    from collections import defaultdict
    from datetime import datetime, timedelta

    from app.db.models import DailyPlan, Transaction
    from app.db.models import User as UserModel

    # Get user's income
    result = await db.execute(select(UserModel).where(UserModel.id == user.id))
    user_data = result.scalar_one_or_none()
    user_income = (
        float(user_data.monthly_income) if user_data and user_data.monthly_income else 0
    )

    # Build calendar structure for last 30 days
    thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
    result = await db.execute(
        select(Transaction).where(
            Transaction.user_id == user.id, Transaction.spent_at >= thirty_days_ago
        )
    )
    transactions = result.scalars().all()

    # Get planned budgets for comparison
    result = await db.execute(
        select(DailyPlan).where(
            DailyPlan.user_id == user.id, DailyPlan.date >= thirty_days_ago.date()
        )
    )
    daily_plans = result.scalars().all()

    # Build calendar dict: date -> {actual_spending: {cat: amt}, planned_budget: {cat: amt}}
    calendar = defaultdict(
        lambda: {
            "actual_spending": defaultdict(lambda: Decimal("0")),
            "planned_budget": {},
        }
    )

    for txn in transactions:
        date_key = txn.spent_at.date().isoformat()
        category = txn.category or "other"
        if txn.amount is not None:
            calendar[date_key]["actual_spending"][category] += txn.amount

    for plan in daily_plans:
        date_key = plan.date.isoformat()
        if plan.plan_json and plan.plan_json.get("category_budgets"):
            calendar[date_key]["planned_budget"] = plan.plan_json.get(
                "category_budgets"
            )

    # Convert Decimal to float for suggestion engine (expects float)
    calendar_for_engine = {}
    for date_key, day_data in calendar.items():
        calendar_for_engine[date_key] = {
            "actual_spending": {
                cat: float(amt) for cat, amt in day_data["actual_spending"].items()
            },
            "planned_budget": day_data["planned_budget"],
        }

    # Call the actual suggestion engine
    suggestions_map = suggest_budget_adjustments(calendar_for_engine, user_income)

    # Convert to structured response
    suggestions_list = []
    total_potential_savings = 0.0

    for idx, (category, suggestion_text) in enumerate(suggestions_map.items(), start=1):
        # Calculate potential savings from actual vs planned data
        category_actual = sum(
            day["actual_spending"].get(category, 0) for day in calendar.values()
        )
        category_planned = sum(
            day["planned_budget"].get(category, 0) for day in calendar.values()
        )

        potential_savings = (
            max(0, category_actual - category_planned) if category_planned > 0 else 0
        )

        if potential_savings > 0:
            total_potential_savings += potential_savings
            suggestions_list.append(
                {
                    "id": idx,
                    "text": suggestion_text,
                    "category": category,
                    "potential_savings": round(potential_savings, 2),
                    "difficulty": "easy" if potential_savings < 50 else "moderate",
                }
            )

    # Find priority areas (top 3 overspending categories)
    category_totals = defaultdict(float)
    for day in calendar.values():
        for cat, amt in day["actual_spending"].items():
            # calendar amounts arrive as Decimal — float += Decimal raises
            category_totals[cat] += float(amt)

    priority_areas = sorted(category_totals.items(), key=lambda x: x[1], reverse=True)[
        :3
    ]
    priority_categories = [cat for cat, _ in priority_areas]

    return success_response(
        {
            "suggestions": (
                suggestions_list
                if suggestions_list
                else [
                    {
                        "id": 1,
                        "text": "Keep tracking expenses for personalized suggestions",
                        "category": "general",
                        "potential_savings": 0,
                        "difficulty": "easy",
                    }
                ]
            ),
            "total_potential_savings": round(total_potential_savings, 2),
            "priority_areas": (
                priority_categories if priority_categories else ["general"]
            ),
        }
    )


@router.get("/mode")
async def get_budget_mode(
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Get current budget mode based on user preferences and behavior"""
    from app.db.models import User as UserModel
    from app.db.models import UserPreference

    # Return manually set mode if the user has one saved
    result = await db.execute(
        select(UserPreference).where(UserPreference.user_id == user.id)
    )
    prefs = result.scalar_one_or_none()
    if prefs and prefs.budget_mode:
        return success_response({"mode": prefs.budget_mode})

    # Fallback: derive mode from user settings
    result = await db.execute(select(UserModel).where(UserModel.id == user.id))
    user_data = result.scalar_one_or_none()

    user_settings = {}
    if user_data:
        monthly_income = (
            float(user_data.monthly_income) if user_data.monthly_income else 0
        )
        user_settings["income_stability"] = (
            "high"
            if monthly_income > 100000
            else "medium" if monthly_income > 50000 else "low"
        )
        if prefs:
            user_settings["aggressive_savings"] = (
                prefs.behavioral_savings_target
                and prefs.behavioral_savings_target > 25.0
            )
            user_settings["has_family"] = False

    mode = resolve_budget_mode(user_settings)
    return success_response({"mode": mode})


@router.patch("/mode")
async def set_budget_mode(
    mode: str = Body(..., embed=True),
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Update the user's preferred budget mode (strict, flexible, behavioral, goal-oriented)."""
    from app.db.models import UserPreference

    allowed_modes = {"strict", "flexible", "behavioral", "goal-oriented", "default"}
    if mode not in allowed_modes:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=422, detail=f"Invalid mode. Allowed: {allowed_modes}"
        )

    result = await db.execute(
        select(UserPreference).where(UserPreference.user_id == user.id)
    )
    prefs = result.scalar_one_or_none()

    if prefs:
        prefs.budget_mode = mode
    else:
        prefs = UserPreference(user_id=user.id, budget_mode=mode)
        db.add(prefs)

    await db.commit()
    return success_response({"mode": mode})


@router.get("/redistribution_history")
async def get_redistribution_history(
    limit: int = 50,
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """
    Return real redistribution history from the redistribution_events table.

    Each entry shows exactly which category donated to which, when, and why.
    Persisted to PostgreSQL — survives server restarts.
    """
    from app.db.models.redistribution_event import RedistributionEvent

    limit = max(1, min(limit, 200))  # clamp: 1–200

    result = await db.execute(
        select(RedistributionEvent)
        .where(RedistributionEvent.user_id == user.id)
        .order_by(RedistributionEvent.created_at.desc())
        .limit(limit)
    )
    events = result.scalars().all()

    history_data = [
        {
            "id": str(e.id),
            "from_category": e.from_category,
            "to_category": e.to_category,
            "amount": float(e.amount),
            "reason": e.reason,
            "from_day": e.from_day.isoformat() if e.from_day else None,
            "created_at": e.created_at.isoformat(),
        }
        for e in events
    ]

    return success_response(
        {
            "count": len(history_data),
            "events": history_data,
        }
    )


@router.get("/forecast")
async def get_budget_forecast(
    year: Optional[int] = None,
    month: Optional[int] = None,
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """
    Forward projection: where does the user land at month-end at current pace?

    Returns:
    - current_daily_pace: avg spend per day since month start
    - safe_daily_limit: max spend per remaining day to finish at zero; null
      when no day is left after today (a month's last day, an ended month)
    - left_to_spend: what is left after savings and bills held (today, on
      the month's last day)
    - projected_month_end_balance: positive = surplus, negative = overshoot
    - status: "on_track" | "warning" | "danger" | "no_data"
    - categories_at_risk: categories burning > 120% of planned daily rate
    - all_categories: full per-category breakdown
    - goals: projection for each active savings goal
    """
    from app.services.core.engine.expense_tracker import local_day_of

    # "Today" and the default month are the USER's calendar day, as in
    # ChatGPT's get_budget_forecast (F-9): at 01:00 on the 1st in Sofia the
    # server's UTC date is still the previous month.
    today_local = local_day_of(datetime.now(timezone.utc), user.timezone)
    target_year = year or today_local.year
    target_month = month or today_local.month

    # Validate year/month ranges
    if not (1 <= target_month <= 12):
        from fastapi import HTTPException

        raise HTTPException(status_code=422, detail="month must be between 1 and 12")
    if not (2020 <= target_year <= 2030):
        from fastapi import HTTPException

        raise HTTPException(
            status_code=422, detail="year must be between 2020 and 2030"
        )

    days_in_month = monthrange(target_year, target_month)[1]
    month_start_dt = datetime(target_year, target_month, 1, 0, 0, 0)
    month_end_dt = datetime(target_year, target_month, days_in_month, 23, 59, 59)

    # ── Fetch DailyPlan rows for the month ───────────────────────────────────
    # With no rows compute_forecast short-circuits to status="no_data"; give it
    # the month first.
    await ensure_month_plan_async(db, user.id, target_year, target_month)

    result = await db.execute(
        select(DailyPlan).where(
            DailyPlan.user_id == user.id,
            DailyPlan.date >= month_start_dt,
            DailyPlan.date <= month_end_dt,
        )
    )
    plans = result.scalars().all()

    # ── Fetch active goals ───────────────────────────────────────────────────
    result = await db.execute(
        select(Goal).where(
            Goal.user_id == user.id,
            Goal.status == "active",
            Goal.deleted_at.is_(None),
        )
    )
    goals = result.scalars().all()

    # ── Build engine inputs (convert ORM objects to plain data classes) ──────
    plan_data = [
        DailyPlanData(
            date=(p.date.date() if isinstance(p.date, datetime) else p.date),
            category=p.category or "other",
            planned_amount=Decimal(str(p.planned_amount or 0)),
            spent_amount=Decimal(str(p.spent_amount or 0)),
        )
        for p in plans
    ]

    goal_data = [
        GoalData(
            goal_id=str(g.id),
            title=g.title,
            target_amount=Decimal(str(g.target_amount)),
            saved_amount=Decimal(str(g.saved_amount or 0)),
            monthly_contribution=(
                Decimal(str(g.monthly_contribution))
                if g.monthly_contribution is not None
                else None
            ),
            target_date=g.target_date,
        )
        for g in goals
    ]

    # ── What the month's bills still need (owner decision 2026-10-25) ────────
    # ChatGPT's get_budget_forecast rule (obligation_lines): each saved
    # payment's due dates this month and what the expenses linked to it paid,
    # and rent / utilities lines without a saved payment by category. Unpaid
    # bills are kept out of the safe daily limit. This app cannot link an
    # expense to a saved payment, and only a link pays one: spending recorded
    # on a bill's line uses only the line's money that is not a bill
    # (paid_without_linking), so it is never held twice and never releases a
    # bill. A bill paid in the app stays held until the user links that
    # expense in ChatGPT (owner decision 2026-11-21 on PR #288 review G0-01,
    # option 1).
    keyed = month_is_keyed(p.category for p in plans)
    commitments = await db.run_sync(
        lambda sync_session: month_commitments(
            sync_session,
            user.id,
            target_year,
            target_month,
            base_totals_by_category(plans),
            keyed,
        )
    )

    # ── Run pure computation ──────────────────────────────────────────────────
    forecast = compute_forecast(
        daily_plans=plan_data,
        goals=goal_data,
        year=target_year,
        month=target_month,
        today=today_local,
        commitments=commitments.needs,
        commitments_paid=paid_without_linking(
            commitments,
            {
                line: sum(
                    (p.spent_amount for p in plan_data if p.category == line),
                    Decimal("0"),
                )
                for line in commitments.paid
            },
        ),
    )

    return success_response(forecast.to_dict())


@router.get("/daily")
async def get_daily_budgets(
    year: Optional[int] = None,
    month: Optional[int] = None,
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Get daily budget breakdown for the month"""
    now = datetime.now(timezone.utc)
    year = year or now.year
    month = month or now.month

    # No rows for the month meant an empty list here, which the app renders as
    # a month with no budget. Materialize it first (idempotent, never raises).
    await ensure_month_plan_async(db, user.id, year, month)

    # Query daily plans for the month
    end_date = (
        datetime(year, month + 1 if month < 12 else 1, 1)
        if month < 12
        else datetime(year + 1, 1, 1)
    )
    result = await db.execute(
        select(DailyPlan)
        .where(
            DailyPlan.user_id == user.id,
            DailyPlan.date >= datetime(year, month, 1),
            DailyPlan.date < end_date,
        )
        .order_by(DailyPlan.date)
    )
    daily_plans = result.scalars().all()

    daily_budgets = [
        {
            "date": plan.date.isoformat(),
            "budget": float(plan.daily_budget) if plan.daily_budget else 0.0,
            "spent": float(plan.spent_amount) if plan.spent_amount else 0.0,
            "remaining": (
                float(plan.daily_budget - plan.spent_amount)
                if plan.daily_budget and plan.spent_amount
                else 0.0
            ),
            "status": plan.status or "neutral",
        }
        for plan in daily_plans
    ]

    return success_response(daily_budgets)


@router.post("/behavioral_allocation")
async def get_behavioral_budget_allocation(
    data: Dict[str, Any] = Body(...),
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Get budget allocation based on behavioral analysis"""
    # advisory display numbers — coerce once (Decimal * float raised in the
    # fallback); accept the documented key plus the older total_budget alias
    total_amount = float(
        data.get("total_amount") or data.get("total_budget") or user.monthly_income or 0
    )
    data.get("profile", {})

    # Use behavioral allocator service
    try:
        # allocate_behavioral_budget is sync (db.query) — bridge via run_sync;
        # the raw AsyncSession sent every request into the fallback branch.
        allocation = await db.run_sync(
            lambda s: allocate_behavioral_budget(
                user_id=user.id, total_budget=total_amount, db=s
            )
        )
        return success_response(allocation)
    except Exception:
        # Fallback to basic allocation if service fails
        basic_allocation = {
            "categories": {
                "food": total_amount * 0.30,
                "transportation": total_amount * 0.15,
                "utilities": total_amount * 0.10,
                "entertainment": total_amount * 0.10,
                "savings": total_amount * 0.20,
                "other": total_amount * 0.15,
            },
            "method": "basic_fallback",
            "confidence": 0.5,
        }
        return success_response(basic_allocation)


@router.post("/monthly")
async def get_monthly_budget(
    data: Dict[str, Any] = Body(...),
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Generate monthly budget based on user income and preferences"""
    year = data.get("year", datetime.now(timezone.utc).year)
    month = data.get("month", datetime.now(timezone.utc).month)
    user_answers = data.get("userAnswers", {})

    # Generate budget using the real engine, not hardcoded percentages
    monthly_income = user.monthly_income or data.get("monthly_income", 0)

    try:
        if user_answers and user_answers.get("monthly_income"):
            # Full engine path: answers contain income + goals + spending habits
            result = generate_budget_from_answers(user_answers)
            budget_data = {
                "month": f"{year}-{month:02d}",
                "total_income": float(result.get("total_income", monthly_income)),
                "total_budget": float(result.get("total_income", monthly_income)),
                "allocated": float(result.get("total_income", monthly_income)),
                "saved": float(result.get("savings_goal", 0)),
                "income_tier": result.get("income_tier", ""),
                "categories": {
                    cat: round(float(amt), 2)
                    for cat, amt in result.get("discretionary_breakdown", {}).items()
                },
            }
        else:
            # Fallback: classify income tier and use tier-specific weights
            svc = IncomeClassificationService()
            tier = svc.classify_income(float(monthly_income), region="US")
            weights = svc.get_budget_weights(tier, region="US")
            savings_weight = weights.get("savings", 0.10)
            budget_data = {
                "month": f"{year}-{month:02d}",
                "total_income": float(monthly_income),
                "total_budget": float(monthly_income),
                "allocated": float(monthly_income),
                "saved": round(float(monthly_income) * savings_weight, 2),
                "income_tier": tier.value if hasattr(tier, "value") else str(tier),
                "categories": {
                    cat: round(float(monthly_income) * w, 2)
                    for cat, w in weights.items()
                },
            }
    except PlanDoesNotFit as conflict:
        # Bills, the savings goal and the user's own lines exceed the income:
        # say so — never the fallback below, which would invent a savings
        # figure (independent review 2026-12-21: never lower a savings goal).
        from fastapi import HTTPException

        raise HTTPException(
            status_code=400,
            detail={
                "error": str(conflict),
                "code": "PLAN_DOES_NOT_FIT",
                **conflict.conflict.details(),
            },
        ) from None
    except Exception as exc:
        logger.error("budget monthly engine error: %s", exc)
        budget_data = {
            "month": f"{year}-{month:02d}",
            "total_income": float(monthly_income),
            "total_budget": float(monthly_income),
            "allocated": float(monthly_income),
            "saved": round(float(monthly_income) * 0.10, 2),
            "income_tier": "unknown",
            "categories": {},
        }

    return success_response(budget_data)


@router.get("/adaptations")
async def get_budget_adaptations(
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Get budget adaptation history and suggestions"""
    adaptations_data = {
        "recent_adaptations": [],
        "pending_suggestions": [],
        "auto_adapt_enabled": True,
    }
    return success_response(adaptations_data)


@router.post("/auto_adapt")
async def trigger_budget_adaptation(
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Trigger automatic budget adaptation based on spending patterns"""
    try:
        # Get user's current budget categories and weights
        default_weights = {
            "food": 0.30,
            "transportation": 0.15,
            "utilities": 0.10,
            "entertainment": 0.10,
            "savings": 0.20,
            "other": 0.15,
        }

        # Use budget auto-adapter service to adjust weights based on AI analysis
        adapted_weights = adapt_category_weights(
            user_id=user.id, default_weights=default_weights, db=db
        )

        # Check if weights actually changed
        weights_changed = adapted_weights != default_weights

        return success_response(
            {
                "adapted": weights_changed,
                "reason": (
                    "AI-based adaptation applied"
                    if weights_changed
                    else "No adaptation needed"
                ),
                "message": (
                    "Budget categories adjusted based on your spending patterns"
                    if weights_changed
                    else "Budget is currently optimal"
                ),
                "adapted_weights": adapted_weights if weights_changed else None,
            }
        )
    except Exception:
        return success_response(
            {
                "adapted": False,
                "reason": "No adaptation needed",
                "message": "Budget is currently optimal",
            }
        )


@router.get("/live_status")
async def get_live_budget_status(
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Get real-time budget status"""
    from app.core.category_priority import SET_ASIDE_CATEGORIES
    from app.core.date_utils import day_to_range
    from app.db.models import Transaction
    from app.services.core.engine.expense_tracker import (
        local_day_of,
        local_day_utc_window,
    )

    now = datetime.now(timezone.utc)
    # "Today" is the USER's calendar day, not the UTC date — at 01:00 in
    # Sofia the UTC date is still yesterday and every daily figure was off.
    today_local = local_day_of(now, user.timezone)

    # Materialize today's month before reading it — with no rows this endpoint
    # reported daily_budget 0.0 / status "neutral" for a user who has a budget.
    await ensure_month_plan_async(db, user.id, today_local.year, today_local.month)

    # Get today's plan rows. There is one DailyPlan row PER CATEGORY per day,
    # so scalar_one_or_none() raised MultipleResultsFound -> 500 on every
    # onboarded user. Aggregate across categories over the full day range
    # (DailyPlan.date is timestamptz; an equality against a date misses rows
    # stored at non-midnight times).
    day_start, day_end = day_to_range(today_local)
    # Today's spending plan: a line that sets money aside (savings, goal
    # reservations, investments) is not something to spend today — the same
    # rule as ChatGPT's get_budget_status.today (owner decision 2026-10-23, F-9).
    spending_line = or_(
        DailyPlan.category.is_(None),
        func.lower(func.trim(DailyPlan.category)).notin_(sorted(SET_ASIDE_CATEGORIES)),
    )
    result = await db.execute(
        select(
            func.coalesce(func.sum(DailyPlan.daily_budget), 0),
            func.coalesce(func.sum(DailyPlan.spent_amount), 0),
        ).where(
            DailyPlan.user_id == user.id,
            DailyPlan.date >= day_start,
            DailyPlan.date <= day_end,
            spending_line,
        )
    )
    daily_budget_total, spent_today_total = result.one()
    daily_budget_val = float(daily_budget_total or 0)
    spent_today_val = float(spent_today_total or 0)

    # Overall day status: worst category status for today (over > warning > good)
    status_result = await db.execute(
        select(DailyPlan.status).where(
            DailyPlan.user_id == user.id,
            DailyPlan.date >= day_start,
            DailyPlan.date <= day_end,
        )
    )
    statuses = [s for (s,) in status_result.all() if s]
    if "over" in statuses or "red" in statuses:
        day_status = "over"
    elif "warning" in statuses or "yellow" in statuses:
        day_status = "warning"
    elif statuses:
        day_status = "good"
    else:
        day_status = "neutral"

    # Calculate monthly spending from transactions (exclude soft-deleted).
    # Month boundary follows the user's local calendar month, expressed as
    # the UTC instant that local month began.
    month_start, _ = local_day_utc_window(today_local.replace(day=1), user.timezone)
    result = await db.execute(
        select(
            func.coalesce(func.sum(Transaction.amount), 0),
            func.count(Transaction.id),
        ).where(
            Transaction.user_id == user.id,
            Transaction.deleted_at.is_(None),
            Transaction.spent_at >= month_start,
            Transaction.spent_at < now,
        )
    )
    monthly_spent_total, transaction_count = result.one()
    monthly_spent = Decimal(monthly_spent_total or 0)
    monthly_budget = float(user.monthly_income) if user.monthly_income else 0.0
    on_track = (
        float(monthly_spent) <= (monthly_budget * (today_local.day / 30.0))
        if monthly_budget > 0
        else True
    )

    status_data = {
        "date": today_local.isoformat(),
        "daily_budget": daily_budget_val,
        "spent_today": spent_today_val,
        "remaining_today": daily_budget_val - spent_today_val,
        "status": day_status,
        "monthly_budget": monthly_budget,
        "monthly_spent": round(float(monthly_spent), 2),
        "transaction_count": int(transaction_count or 0),
        "on_track": on_track,
    }

    return success_response(status_data)


@router.patch("/automation_settings")
async def update_budget_automation_settings(
    settings: Dict[str, Any] = Body(...),
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Update budget automation preferences"""
    from app.db.models import UserPreference

    # Get or create user preference record
    result = await db.execute(
        select(UserPreference).where(UserPreference.user_id == user.id)
    )
    user_pref = result.scalar_one_or_none()

    if not user_pref:
        user_pref = UserPreference(user_id=user.id)
        db.add(user_pref)

    # Update automation settings
    if "auto_adapt_enabled" in settings:
        user_pref.auto_adapt_enabled = settings["auto_adapt_enabled"]
    if "redistribution_enabled" in settings:
        user_pref.redistribution_enabled = settings["redistribution_enabled"]
    if "ai_suggestions_enabled" in settings:
        user_pref.ai_suggestions_enabled = settings["ai_suggestions_enabled"]
    if "notification_threshold" in settings:
        user_pref.notification_threshold = {"value": settings["notification_threshold"]}
    if "budget_mode" in settings:
        user_pref.budget_mode = settings["budget_mode"]

    await db.commit()

    return success_response({"updated": True, "settings": settings})


@router.get("/automation_settings")
async def get_budget_automation_settings(
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Get budget automation preferences"""
    from app.db.models import UserPreference

    # Query user preferences
    result = await db.execute(
        select(UserPreference).where(UserPreference.user_id == user.id)
    )
    user_pref = result.scalar_one_or_none()

    if not user_pref:
        # Return default settings if not set
        default_settings = {
            "auto_adapt_enabled": True,
            "redistribution_enabled": True,
            "ai_suggestions_enabled": True,
            "notification_threshold": 0.8,
        }
        return success_response(default_settings)

    settings = {
        "auto_adapt_enabled": user_pref.auto_adapt_enabled,
        "redistribution_enabled": user_pref.redistribution_enabled,
        "ai_suggestions_enabled": user_pref.ai_suggestions_enabled,
        "notification_threshold": (
            user_pref.notification_threshold.get("value", 0.8)
            if user_pref.notification_threshold
            else 0.8
        ),
    }

    return success_response(settings)


@router.post("/alert/ignored", summary="Record that user ignored a budget alert")
async def record_alert_ignored(
    payload: dict,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
):
    """
    Mobile app calls this when user taps [Ignore] on a budget warning.
    Records the event so a 3-day follow-up reminder can be sent.
    """
    try:
        from app.services.core.engine.cron_task_followup_reminder import (
            record_ignored_alert,
        )

        category = payload.get("category", "")
        overspend_amount = float(payload.get("overspend_amount", 0))
        goal_title = payload.get("goal_title")
        record_ignored_alert(
            user_id=str(user.id),
            category=category,
            overspend_amount=overspend_amount,
            goal_title=goal_title,
        )
        return success_response({"recorded": True})
    except Exception as e:
        logger.error(f"Failed to record ignored alert: {e}")
        return success_response({"recorded": False})


@router.post("/income_based_recommendations")
async def get_income_based_budget_recommendations(
    data: Dict[str, Any] = Body(...),
    user: User = Depends(get_current_user),  # noqa: B008
    db: AsyncSession = Depends(get_async_db),  # noqa: B008
):
    """Get budget recommendations based on income level"""
    monthly_income = data.get("monthly_income", user.monthly_income or 0)

    recommendations = {
        "recommended_savings_rate": 0.20 if monthly_income > 3000 else 0.15,
        "emergency_fund_target": monthly_income * 6,
        "max_housing_cost": monthly_income * 0.30,
        "discretionary_budget": monthly_income * 0.30,
        "category_limits": {
            "food": monthly_income * 0.15,
            "transportation": monthly_income * 0.10,
            "utilities": monthly_income * 0.05,
            "entertainment": monthly_income * 0.10,
            "healthcare": monthly_income * 0.05,
            "savings": monthly_income * 0.20,
            "other": monthly_income * 0.05,
        },
    }

    return success_response(recommendations)

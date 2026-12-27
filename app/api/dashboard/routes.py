"""
Dashboard API Routes for MITA Main Screen

Provides comprehensive dashboard data including:
- Current balance and spending
- Daily budget targets by category
- Recent transactions
- Weekly spending overview
- AI insights preview
- Active goals with progress tracking (MODULE 5)
"""

import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.api.dependencies import get_current_user
from app.core.async_session import get_async_db
from app.core.date_utils import day_to_range
from app.db.models import ChallengeParticipation, DailyPlan, Goal, Transaction
from app.db.models.user import User
from app.services.core.engine.expense_tracker import local_day_of, local_day_utc_window
from app.services.month_forecast import app_month
from app.services.monthly_plan_service import ensure_months_span_async, months_covering
from app.utils.response_wrapper import success_response

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("")
async def get_dashboard(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
):
    """
    Get comprehensive dashboard data for Main Screen

    Returns:
    - balance: Current available balance
    - spent: Amount spent today
    - daily_targets: Budget targets by category with current spending
    - week: Weekly spending status overview
    - transactions: Recent transactions (last 10)
    - insights_preview: Preview of AI insights
    """
    try:
        user_id = user.id
        now = datetime.now(timezone.utc)
        # "Today" is the USER's calendar day, not the UTC date (J2/J3) — at
        # 01:00 in Sofia the UTC date is still yesterday, so today-spent,
        # category spending, DailyPlan targets and the week strip were all
        # reading the wrong day. Mirrors /budget/live_status.
        today = local_day_of(now, user.timezone)

        # Materialize the plan for every month this response reads before any
        # of it is read. Without it the first dashboard of a new month found no
        # DailyPlan rows and fell through to the monthly_income/30 placeholder
        # below — the "$0 of $0" the user actually saw.
        #
        # The week strip goes back six days, so on the 1st-6th this response
        # spans TWO months; ensuring only the current one would leave those
        # cells on the placeholder budget. Idempotent per month: an existing
        # month is returned untouched.
        await ensure_months_span_async(
            db,
            user_id,
            months_covering([today - timedelta(days=offset) for offset in (6, 0)]),
        )

        # Get user's monthly income
        monthly_income = float(user.monthly_income) if user.monthly_income else 0.0

        # Calculate current balance (simplified - should be based on actual account balance)
        # For now: monthly_income - spent_this_month, with the month starting
        # at the UTC instant the user's LOCAL month began. spent_at is
        # timestamptz — compare with AWARE UTC instants so the result does
        # not depend on the DB session timezone.
        month_start_naive, _ = local_day_utc_window(today.replace(day=1), user.timezone)
        month_start = month_start_naive.replace(tzinfo=timezone.utc)

        result = await db.execute(
            select(func.sum(Transaction.amount)).where(
                Transaction.user_id == user_id,
                Transaction.deleted_at.is_(None),
                Transaction.spent_at >= month_start,
                Transaction.spent_at < now,
            )
        )
        total_spent_this_month = result.scalar() or 0.0

        current_balance = monthly_income - float(total_spent_this_month)

        # Get today's spending over the UTC window of the user's local day
        today_start, today_end = (
            t.replace(tzinfo=timezone.utc)
            for t in local_day_utc_window(today, user.timezone)
        )

        result = await db.execute(
            select(func.sum(Transaction.amount)).where(
                Transaction.user_id == user_id,
                Transaction.deleted_at.is_(None),
                Transaction.spent_at >= today_start,
                Transaction.spent_at < today_end,
            )
        )
        today_spent = result.scalar() or 0.0

        # Get daily targets from DailyPlan for today (one row per category;
        # DailyPlan.date is a timestamp — filter the full day range, not
        # equality against a date)
        plan_day_start, plan_day_end = day_to_range(today)
        result = await db.execute(
            select(DailyPlan).where(
                DailyPlan.user_id == user_id,
                DailyPlan.date >= plan_day_start,
                DailyPlan.date <= plan_day_end,
            )
        )
        today_plans = result.scalars().all()

        # Get today's spending by category
        today_spending_by_category = {}
        result = await db.execute(
            select(Transaction.category, func.sum(Transaction.amount).label("total"))
            .where(
                Transaction.user_id == user_id,
                Transaction.deleted_at.is_(None),
                Transaction.spent_at >= today_start,
                Transaction.spent_at < today_end,
            )
            .group_by(Transaction.category)
        )
        today_transactions = result.all()

        for cat, total in today_transactions:
            today_spending_by_category[cat or "other"] = float(total)

        # Build daily targets
        daily_targets = []
        category_icons = {
            "food": "restaurant",
            "transportation": "directions_car",
            "entertainment": "movie",
            "shopping": "shopping_bag",
            "healthcare": "local_hospital",
            "utilities": "power",
            "other": "category",
        }

        category_colors = {
            "food": "#4CAF50",
            "transportation": "#2196F3",
            "entertainment": "#9C27B0",
            "shopping": "#FF9800",
            "healthcare": "#F44336",
            "utilities": "#607D8B",
            "other": "#9E9E9E",
        }

        if today_plans:
            # In a month the income does not cover, no target offers more than
            # the month has left (owner decision 2026-12-23).
            month = await db.run_sync(
                lambda s: app_month(s, user_id, today.year, today.month, today)
            )
            for plan in today_plans:
                category = plan.category or "other"
                planned_amount = float(
                    month.day_budget(
                        [
                            (
                                plan.category,
                                plan.planned_amount or Decimal("0"),
                                plan.spent_amount or Decimal("0"),
                            )
                        ]
                    )
                )
                spent_amount = today_spending_by_category.get(category, 0.0)

                daily_targets.append(
                    {
                        "category": category.title(),
                        "limit": planned_amount,
                        "spent": spent_amount,
                        "icon": category_icons.get(category.lower(), "category"),
                        "color": category_colors.get(category.lower(), "#9E9E9E"),
                    }
                )
        # No else-branch placeholder. This used to answer a day with no
        # DailyPlan rows with monthly_income / 30 split across four hardcoded
        # categories (Food & Dining 35 / Transportation 25 / Entertainment 20
        # / Shopping 20) — the same invented breakdown that was deleted from
        # the calendar day-details screen, and the same monthly_income / 30
        # placeholder the rollover work removed for the "month not
        # materialized" case.
        #
        # It still fired for a day whose plan is legitimately empty.
        # distribute_budget_over_days() spreads weekday-shaped categories
        # across weekdays, so a Saturday or Sunday can carry no rows at all —
        # and the dashboard then showed a $173.33 daily budget (5200 / 30) that
        # nothing had planned and that the user could overspend against.
        #
        # ensure_months_span_async() above guarantees the month is
        # materialized, so an empty today_plans means this day genuinely has no
        # allocation. main_screen._buildBudgetTargets() already renders an
        # empty state for an empty list.

        # Get weekly overview (last 7 days)
        week_data = []
        days_of_week = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

        for i in range(7):
            day_date = today - timedelta(days=6 - i)
            day_start, day_end = (
                t.replace(tzinfo=timezone.utc)
                for t in local_day_utc_window(day_date, user.timezone)
            )

            result = await db.execute(
                select(func.sum(Transaction.amount)).where(
                    Transaction.user_id == user_id,
                    Transaction.deleted_at.is_(None),
                    Transaction.spent_at >= day_start,
                    Transaction.spent_at < day_end,
                )
            )
            day_spent = result.scalar() or 0.0

            plan_start, plan_end = day_to_range(day_date)
            result = await db.execute(
                select(func.sum(DailyPlan.daily_budget)).where(
                    DailyPlan.user_id == user_id,
                    DailyPlan.date >= plan_start,
                    DailyPlan.date <= plan_end,
                )
            )
            # `or` also swallowed a real zero, so a day planned at 0.00 was
            # scored against monthly_income / 30 like any other. A day with no
            # allocation has no budget to be over or under — it is neutral,
            # the same value this endpoint's degraded response already uses.
            planned = result.scalar()
            day_budget = float(planned) if planned is not None else 0.0

            # Determine status
            if planned is None or day_budget <= 0:
                status = "neutral"
            elif float(day_spent) > day_budget:
                status = "over"
            elif float(day_spent) > day_budget * 0.9:
                status = "warning"
            else:
                status = "good"

            week_data.append(
                {
                    "day": days_of_week[day_date.weekday()],
                    "status": status,
                    "spent": float(day_spent),
                    "budget": float(day_budget),
                }
            )

        # Get recent transactions (last 10)
        result = await db.execute(
            select(Transaction)
            .where(
                Transaction.user_id == user_id,
                Transaction.deleted_at.is_(None),
            )
            .order_by(Transaction.spent_at.desc())
            .limit(10)
        )
        recent_transactions = result.scalars().all()

        transactions_data = []
        for txn in recent_transactions:
            transactions_data.append(
                {
                    "id": str(txn.id),
                    "amount": float(txn.amount) if txn.amount else 0.0,
                    "category": txn.category or "other",
                    "action": txn.description or "Transaction",
                    "date": txn.spent_at.isoformat(),
                    "icon": category_icons.get(
                        (txn.category or "other").lower(), "attach_money"
                    ),
                    "color": category_colors.get(
                        (txn.category or "other").lower(), "#9E9E9E"
                    ),
                }
            )

        # Simple insights preview
        insights_preview = {
            "text": "Track your expenses to receive personalized insights",
            "title": "Getting Started",
        }

        if total_spent_this_month > 0:
            spending_rate = (
                (float(total_spent_this_month) / monthly_income) * 100
                if monthly_income > 0
                else 0
            )

            if spending_rate > 80:
                insights_preview = {
                    "text": f"You've spent {spending_rate:.0f}% of your monthly budget. Consider reducing discretionary spending.",
                    "title": "Budget Alert",
                }
            elif spending_rate > 60:
                insights_preview = {
                    "text": f"You're on track! {spending_rate:.0f}% of budget used. Keep monitoring your spending.",
                    "title": "On Track",
                }
            else:
                insights_preview = {
                    "text": f"Great job! Only {spending_rate:.0f}% of budget used. You're managing well.",
                    "title": "Excellent",
                }

        # MODULE 5: Get active goals with progress
        goals_data = []
        goals_summary = {
            "total_active": 0,
            "near_completion": 0,
            "overdue": 0,
        }

        try:
            # Get active goals ordered by priority and progress
            result = await db.execute(
                select(Goal)
                .where(Goal.user_id == user_id, Goal.status == "active")
                .order_by(Goal.priority.desc(), Goal.progress.desc())
                .limit(5)  # Show top 5 goals on dashboard
            )
            active_goals = result.scalars().all()

            result = await db.execute(
                select(func.count(Goal.id)).where(
                    Goal.user_id == user_id, Goal.status == "active"
                )
            )
            goals_summary["total_active"] = result.scalar() or 0

            for goal in active_goals:
                progress = float(goal.progress or 0)

                # Check if near completion (>= 80%)
                if progress >= 80:
                    goals_summary["near_completion"] += 1

                # Check if overdue
                is_overdue = False
                if goal.target_date and goal.target_date < today:
                    is_overdue = True
                    goals_summary["overdue"] += 1

                goals_data.append(
                    {
                        "id": str(goal.id),
                        "title": goal.title,
                        "category": goal.category or "Other",
                        "target_amount": (
                            float(goal.target_amount) if goal.target_amount else 0.0
                        ),
                        "saved_amount": (
                            float(goal.saved_amount) if goal.saved_amount else 0.0
                        ),
                        "progress": progress,
                        "priority": goal.priority or "medium",
                        "is_overdue": is_overdue,
                        "target_date": (
                            goal.target_date.isoformat() if goal.target_date else None
                        ),
                        "remaining_amount": float(goal.target_amount or 0)
                        - float(goal.saved_amount or 0),
                    }
                )

        except Exception as e:
            logger.error(f"Error loading goals for dashboard: {str(e)}", exc_info=True)
            # Continue with empty goals data

        # MODULE 5: Get active challenges
        challenges_data = []
        challenges_summary = {
            "active_challenges": 0,
            "completed_this_month": 0,
            "current_streak": 0,
        }

        try:
            current_month = today.strftime("%Y-%m")

            # Get active challenge participations with eager-loaded challenges
            result = await db.execute(
                select(ChallengeParticipation)
                .options(joinedload(ChallengeParticipation.challenge))
                .where(
                    ChallengeParticipation.user_id == user_id,
                    ChallengeParticipation.status == "active",
                )
                .order_by(ChallengeParticipation.progress_percentage.desc())
                .limit(3)  # Show top 3 active challenges
            )
            active_participations = result.unique().scalars().all()

            result = await db.execute(
                select(func.count(ChallengeParticipation.id)).where(
                    ChallengeParticipation.user_id == user_id,
                    ChallengeParticipation.status == "active",
                )
            )
            challenges_summary["active_challenges"] = result.scalar() or 0

            result = await db.execute(
                select(func.count(ChallengeParticipation.id)).where(
                    ChallengeParticipation.user_id == user_id,
                    ChallengeParticipation.status == "completed",
                    ChallengeParticipation.month == current_month,
                )
            )
            challenges_summary["completed_this_month"] = result.scalar() or 0

            # Get max current streak
            result = await db.execute(
                select(func.max(ChallengeParticipation.current_streak)).where(
                    ChallengeParticipation.user_id == user_id,
                    ChallengeParticipation.status == "active",
                )
            )
            max_streak = result.scalar() or 0
            challenges_summary["current_streak"] = max_streak

            for participation in active_participations:
                # Access pre-loaded challenge via relationship (no query)
                if participation.challenge:
                    challenges_data.append(
                        {
                            "id": participation.challenge.id,
                            "name": participation.challenge.name,
                            "description": participation.challenge.description,
                            "type": participation.challenge.type,
                            "difficulty": participation.challenge.difficulty,
                            "duration_days": participation.challenge.duration_days,
                            "reward_points": participation.challenge.reward_points,
                            "progress_percentage": participation.progress_percentage,
                            "days_completed": participation.days_completed,
                            "current_streak": participation.current_streak,
                            "started_at": (
                                participation.started_at.isoformat()
                                if participation.started_at
                                else None
                            ),
                        }
                    )

        except Exception as e:
            logger.error(
                f"Error loading challenges for dashboard: {str(e)}", exc_info=True
            )
            # Continue with empty challenges data

        return success_response(
            {
                "balance": float(current_balance),
                "spent": float(today_spent),
                "daily_targets": daily_targets,
                "week": week_data,
                "transactions": transactions_data,
                "insights_preview": insights_preview,
                "user_income": monthly_income,
                "goals": goals_data,
                "goals_summary": goals_summary,
                "challenges": challenges_data,
                "challenges_summary": challenges_summary,
            }
        )

    except Exception as e:
        logger.error(f"Error generating dashboard data: {str(e)}", exc_info=True)

        # Return minimal fallback data
        return success_response(
            {
                "balance": 0.0,
                "spent": 0.0,
                "daily_targets": [],
                "week": [
                    {"day": d, "status": "neutral"}
                    for d in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
                ],
                "transactions": [],
                "insights_preview": {
                    "text": "Unable to load dashboard data. Please refresh.",
                    "title": "Error",
                },
                "goals": [],
                "goals_summary": {
                    "total_active": 0,
                    "near_completion": 0,
                    "overdue": 0,
                },
                "challenges": [],
                "challenges_summary": {
                    "active_challenges": 0,
                    "completed_this_month": 0,
                    "current_streak": 0,
                },
                "error": True,
            }
        )


@router.get("/quick-stats")
async def get_quick_stats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
):
    """
    Get quick statistics for dashboard widgets

    Returns:
    - monthly_spending: Total spent this month
    - daily_average: Average daily spending
    - top_category: Category with most spending
    - savings_rate: Percentage of income saved
    - goals_stats: Goals statistics (MODULE 5)
    """
    try:
        user_id = user.id
        now = datetime.now(timezone.utc)
        # User-local "today"/month window, matching /budget/live_status and
        # the main dashboard route (J2/J3 bucketing).
        today = local_day_of(now, user.timezone)
        month_start_naive, _ = local_day_utc_window(today.replace(day=1), user.timezone)
        month_start = month_start_naive.replace(tzinfo=timezone.utc)

        monthly_income = float(user.monthly_income) if user.monthly_income else 0.0

        # Monthly spending
        result = await db.execute(
            select(func.sum(Transaction.amount)).where(
                Transaction.user_id == user_id,
                Transaction.deleted_at.is_(None),
                Transaction.spent_at >= month_start,
                Transaction.spent_at < now,
            )
        )
        monthly_spending = result.scalar() or 0.0

        # Daily average
        days_in_month = today.day
        daily_average = (
            float(monthly_spending) / days_in_month if days_in_month > 0 else 0.0
        )

        # Top category
        result = await db.execute(
            select(Transaction.category, func.sum(Transaction.amount).label("total"))
            .where(
                Transaction.user_id == user_id,
                Transaction.deleted_at.is_(None),
                Transaction.spent_at >= month_start,
                Transaction.spent_at < now,
            )
            .group_by(Transaction.category)
            .order_by(func.sum(Transaction.amount).desc())
        )
        top_category_result = result.first()

        top_category = {
            "name": (
                (top_category_result[0] or "other").title()
                if top_category_result
                else "None"
            ),
            "amount": float(top_category_result[1]) if top_category_result else 0.0,
        }

        # Savings rate
        savings = monthly_income - float(monthly_spending)
        savings_rate = (savings / monthly_income * 100) if monthly_income > 0 else 0.0

        # MODULE 5: Goals statistics
        goals_stats = {
            "total_goals": 0,
            "active_goals": 0,
            "completed_goals": 0,
            "total_target_amount": 0.0,
            "total_saved_amount": 0.0,
            "average_progress": 0.0,
        }

        try:
            result = await db.execute(select(Goal).where(Goal.user_id == user_id))
            all_goals = result.scalars().all()
            goals_stats["total_goals"] = len(all_goals)

            active_goals = [g for g in all_goals if g.status == "active"]
            completed_goals = [g for g in all_goals if g.status == "completed"]

            goals_stats["active_goals"] = len(active_goals)
            goals_stats["completed_goals"] = len(completed_goals)

            if all_goals:
                goals_stats["total_target_amount"] = sum(
                    float(g.target_amount) if g.target_amount else 0.0
                    for g in all_goals
                )
                goals_stats["total_saved_amount"] = sum(
                    float(g.saved_amount) if g.saved_amount else 0.0 for g in all_goals
                )
                goals_stats["average_progress"] = sum(
                    float(g.progress or 0) for g in all_goals
                ) / len(all_goals)
        except Exception as e:
            logger.error(f"Error calculating goals stats: {str(e)}", exc_info=True)

        return success_response(
            {
                "monthly_spending": float(monthly_spending),
                "daily_average": daily_average,
                "top_category": top_category,
                "savings_rate": savings_rate,
                "savings_amount": savings,
                "goals_stats": goals_stats,
            }
        )

    except Exception as e:
        logger.error(f"Error generating quick stats: {str(e)}", exc_info=True)
        return success_response(
            {
                "monthly_spending": 0.0,
                "daily_average": 0.0,
                "top_category": {"name": "None", "amount": 0.0},
                "savings_rate": 0.0,
                "savings_amount": 0.0,
                "goals_stats": {
                    "total_goals": 0,
                    "active_goals": 0,
                    "completed_goals": 0,
                    "total_target_amount": 0.0,
                    "total_saved_amount": 0.0,
                    "average_progress": 0.0,
                },
                "error": True,
            }
        )

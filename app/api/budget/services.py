import logging
from datetime import datetime, timezone
from typing import Any, Dict
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.error_handler import MITAException
from app.services.core.engine.budget_tracker import BudgetTracker
from app.services.core.engine.expense_tracker import local_day_of, user_timezone_of
from app.services.month_forecast import app_month
from app.services.monthly_plan_service import ensure_month_plan_safe

logger = logging.getLogger(__name__)


def fetch_spent_by_category(
    db: Session, user_id: UUID, year: int, month: int
) -> Dict[str, Any]:
    """Fetch spending by category with proper error handling"""
    try:
        # Validate input parameters
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid user ID"
            )

        if not (1 <= month <= 12):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Month must be between 1 and 12",
            )

        if year < 2020 or year > 2030:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Year must be between 2020 and 2030",
            )

        # BudgetTracker groups DailyPlan rows by category for this month; with
        # no rows it returns {} and the client renders an empty budget. Make
        # sure the month exists first (idempotent, and safe: it never raises).
        ensure_month_plan_safe(db, user_id, year, month)

        tracker = BudgetTracker(db=db, user_id=user_id, year=year, month=month)
        result = tracker.get_spent()

        if result is None:
            logger.warning(
                f"No spending data found for user {user_id} in {year}-{month}"
            )
            return {}

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching spent by category for user {user_id}: {str(e)}")
        raise MITAException(
            message="Failed to fetch spending data",
            details={"user_id": user_id, "year": year, "month": month},
        )


def fetch_remaining_budget(
    db: Session, user_id: UUID, year: int, month: int
) -> Dict[str, Any]:
    """What is left of each budget. In a month the income does not cover, no
    budget has more left than the month (owner decision 2026-12-23)."""
    try:
        # Validate input parameters
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid user ID"
            )

        if not (1 <= month <= 12):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Month must be between 1 and 12",
            )

        if year < 2020 or year > 2030:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Year must be between 2020 and 2030",
            )

        ensure_month_plan_safe(db, user_id, year, month)

        tracker = BudgetTracker(db=db, user_id=user_id, year=year, month=month)
        result = tracker.get_remaining_per_category()

        if result is None:
            logger.warning(f"No budget data found for user {user_id} in {year}-{month}")
            return {}

        spent = tracker.get_spent()
        today = local_day_of(datetime.now(timezone.utc), user_timezone_of(db, user_id))
        found = app_month(db, user_id, year, month, today)
        return {
            line: found.left_of(line, left + spent[line], spent[line])
            for line, left in result.items()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching remaining budget for user {user_id}: {str(e)}")
        raise MITAException(
            message="Failed to fetch budget data",
            details={"user_id": user_id, "year": year, "month": month},
        )

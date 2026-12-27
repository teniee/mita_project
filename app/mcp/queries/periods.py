"""The user's local calendar: who they are, what "today" and "this month" mean."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional, Tuple
from uuid import UUID

from sqlalchemy.orm import Session

from app.db.models import McpUserProfile, User
from app.mcp.countries import country_code
from app.mcp.errors import AuthError, ValidationError
from app.services.core.engine.expense_tracker import local_day_of, local_day_utc_window
from app.services.core.engine.income_fit import income_on_file

MAX_RANGE_DAYS = 366
EARLIEST_SUPPORTED_YEAR = 2000


@dataclass(frozen=True)
class UserContext:
    """The authenticated user as the query layer sees them."""

    user_id: UUID
    timezone: str
    currency: str
    today: date  # the user's local calendar day
    name: Optional[str]
    email: str
    has_onboarded: bool
    # what the user stated, 0 included ("no income now"); None = never stated
    stated_monthly_income: Optional[Decimal]
    token_version: int
    # Setup state (app/mcp/queries/setup.py); defaults describe "nothing known".
    monthly_savings_target: Optional[Decimal] = None
    household_size: Optional[int] = None
    region: Optional[str] = None
    income_confirmed: bool = False
    next_income_date: Optional[date] = None
    currency_confirmed: bool = False
    timezone_confirmed: bool = False
    savings_confirmed: bool = False
    usage_analytics_enabled: bool = False
    # Personalized onboarding (0043): the country the user confirmed (None
    # until then — ChatGPT sign-up's "ZZ" and the app's registration default
    # are not statements), its source, the regional switch and the income
    # schedule, all as stated.
    country: Optional[str] = None
    country_source: Optional[str] = None
    regional_context_enabled: bool = True
    income_regularity: Optional[str] = None
    pay_frequency: Optional[str] = None
    pay_days: Tuple[int, ...] = ()
    minimum_monthly_income: Optional[Decimal] = None
    # 0046: children under 14 among the household (stated; None = not said)
    children_under_14: Optional[int] = None
    # 0047 (owner brief 2026-12-18, §6): the US state the user named (US-XX,
    # DC included) and the household's gross annual income in USD as they
    # stated it (one amount, or a range) — only for a confirmed US country
    us_state: Optional[str] = None
    household_gross_income_min: Optional[Decimal] = None
    household_gross_income_max: Optional[Decimal] = None
    household_gross_income_year: Optional[int] = None


def load_user_context(
    db: Session, user_id: UUID, *, now: Optional[datetime] = None
) -> UserContext:
    user = db.get(User, user_id)
    if user is None:
        # A valid token for an account that no longer exists.
        raise AuthError("This MITA account is no longer available. Reconnect MITA.")
    tz = user.timezone or "UTC"
    instant = now or datetime.now(timezone.utc)
    savings = user.savings_goal
    profile = db.get(McpUserProfile, user_id)
    income_confirmed = bool(profile and profile.income_confirmed_at)
    return UserContext(
        user_id=user.id,
        timezone=tz,
        currency=(user.currency or "USD").upper(),
        today=local_day_of(instant, tz),
        name=(user.name or "").strip() or None,
        email=user.email,
        has_onboarded=bool(user.has_onboarded),
        stated_monthly_income=income_on_file(
            user.monthly_income, bool(user.has_onboarded) or income_confirmed
        ),
        token_version=int(user.token_version or 1),
        monthly_savings_target=(Decimal(str(savings)) if savings is not None else None),
        household_size=profile.household_size if profile else None,
        region=(user.region or user.country or None),
        income_confirmed=income_confirmed,
        next_income_date=profile.next_income_date if profile else None,
        currency_confirmed=bool(profile and profile.currency_confirmed_at),
        timezone_confirmed=bool(profile and profile.timezone_confirmed_at),
        savings_confirmed=bool(profile and profile.savings_confirmed_at),
        usage_analytics_enabled=bool(profile and profile.usage_analytics_enabled),
        country=(
            country_code(user.country)
            if profile is not None and profile.country_confirmed_at is not None
            else None
        ),
        country_source=(
            profile.country_source
            if profile is not None and profile.country_confirmed_at is not None
            else None
        ),
        regional_context_enabled=(
            bool(profile.regional_context_enabled)
            if profile is not None and profile.regional_context_enabled is not None
            else True
        ),
        income_regularity=profile.income_regularity if profile else None,
        pay_frequency=profile.pay_frequency if profile else None,
        pay_days=tuple(int(d) for d in (profile.pay_days or ())) if profile else (),
        minimum_monthly_income=(
            Decimal(str(profile.minimum_monthly_income))
            if profile is not None and profile.minimum_monthly_income is not None
            else None
        ),
        children_under_14=profile.children_under_14 if profile else None,
        us_state=profile.us_state if profile else None,
        household_gross_income_min=(
            Decimal(str(profile.household_gross_income_min))
            if profile is not None and profile.household_gross_income_min is not None
            else None
        ),
        household_gross_income_max=(
            Decimal(str(profile.household_gross_income_max))
            if profile is not None and profile.household_gross_income_max is not None
            else None
        ),
        household_gross_income_year=(
            profile.household_gross_income_year if profile else None
        ),
    )


def utc_window(start: date, end_inclusive: date, tz: str) -> Tuple[datetime, datetime]:
    """Naive-UTC ``[from, to)`` covering local days ``start..end_inclusive``."""
    lower, _ = local_day_utc_window(start, tz)
    upper, _ = local_day_utc_window(end_inclusive + timedelta(days=1), tz)
    return lower, upper


def resolve_date_range(
    ctx: UserContext,
    start: Optional[date],
    end: Optional[date],
    *,
    default_days: int = 30,
) -> Tuple[date, date]:
    """Inclusive local date range. ``end`` defaults to the user's today and
    ``start`` to ``default_days`` days before ``end``."""
    if end is None:
        end = ctx.today
    if start is None:
        start = end - timedelta(days=default_days - 1)
    if start > end:
        raise ValidationError("start_date must be on or before end_date.")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise ValidationError(
            f"The date range can cover at most {MAX_RANGE_DAYS} days."
        )
    if start.year < EARLIEST_SUPPORTED_YEAR:
        raise ValidationError(
            f"Dates before {EARLIEST_SUPPORTED_YEAR} are not supported."
        )
    return start, end


def resolve_month(
    ctx: UserContext, year: Optional[int], month: Optional[int]
) -> Tuple[int, int]:
    """A calendar month; defaults to the user's current local month."""
    if (year is None) != (month is None):
        raise ValidationError(
            "Provide both year and month, or neither for the current month."
        )
    if year is None or month is None:
        return ctx.today.year, ctx.today.month
    if not 1 <= month <= 12:
        raise ValidationError("month must be between 1 and 12.")
    if not EARLIEST_SUPPORTED_YEAR <= year <= ctx.today.year + 1:
        raise ValidationError(
            f"year must be between {EARLIEST_SUPPORTED_YEAR} and {ctx.today.year + 1}."
        )
    return year, month


def month_days(year: int, month: int) -> Tuple[date, date]:
    last = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last)


def month_position(ctx: UserContext, year: int, month: int) -> str:
    """'past' | 'current' | 'future' relative to the user's local today."""
    key = (year, month)
    today_key = (ctx.today.year, ctx.today.month)
    if key < today_key:
        return "past"
    if key > today_key:
        return "future"
    return "current"


def days_elapsed(ctx: UserContext, year: int, month: int) -> int:
    """Days of the month already begun in the user's timezone (today counts)."""
    position = month_position(ctx, year, month)
    if position == "past":
        return month_days(year, month)[1].day
    if position == "future":
        return 0
    return ctx.today.day

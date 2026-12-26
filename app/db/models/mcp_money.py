"""Optional facts provided through MITA, kept separately from plan income."""

import uuid

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from .base import Base


def owner(pk=False):
    return Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=pk,
        nullable=False,
    )


class MonthRule(Base):
    __tablename__ = "mcp_month_rules"
    user_id = owner(True)
    month = Column(Date, primary_key=True)
    line_key = Column(String(50), primary_key=True)
    replaces = Column(JSONB, nullable=False)
    counts = Column(JSONB(none_as_null=True))


class MoneyRequest(Base):
    __tablename__ = "mcp_money_requests"
    user_id = owner(True)
    key_hash = Column(String(64), primary_key=True)
    request_hash = Column(String(64), nullable=False)
    resource_id = Column(UUID(as_uuid=True), nullable=False)


class Event:
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    day = Column(Date, nullable=False)
    amount = Column(Numeric(14, 2), nullable=False)
    currency = Column(String(3), nullable=False)
    version = Column(Integer, nullable=False, default=1)
    recorded_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.clock_timestamp()
    )
    cancelled_at = Column(DateTime(timezone=True))


class Checkpoint(Event, Base):
    __tablename__ = "mcp_balance_checkpoints"
    user_id = owner()
    checked_at = Column(DateTime(timezone=True), nullable=False)
    zone = Column(String(64), nullable=False)
    complete = Column(Boolean, nullable=False)
    included_savings = Column(Numeric(14, 2), nullable=False)


class Receipt(Event, Base):
    __tablename__ = "mcp_income_receipts"
    user_id = owner()
    received_at = Column(DateTime(timezone=True))
    kind = Column(String(12), nullable=False)
    boundary_id = Column(UUID(as_uuid=True))
    included = Column(Boolean)

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import relationship

from .base import Base


class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )

    # MODULE 5: Goal Integration - Link transaction to a savings goal
    goal_id = Column(
        UUID(as_uuid=True), ForeignKey("goals.id"), nullable=True, index=True
    )

    # Basic transaction data
    category = Column(
        String(50), nullable=False, index=True
    )  # Index for category filtering
    amount = Column(
        Numeric(precision=12, scale=2), nullable=False
    )  # Precise decimal for money
    currency = Column(String(3), default="USD")
    description = Column(String(500), nullable=True)  # Optional description

    # Merchant and location data
    merchant = Column(String(200), nullable=True)  # Merchant name
    location = Column(String(200), nullable=True)  # Transaction location

    # Tags for categorization and filtering
    tags = Column(ARRAY(String), nullable=True)  # Array of tags

    one_off = Column(Boolean)
    balance_boundary_id = Column(UUID(as_uuid=True))
    included_in_balance = Column(Boolean)

    # Recurring transaction tracking
    is_recurring = Column(Boolean, default=False, nullable=False)

    # OCR confidence score (for receipt-based transactions)
    confidence_score = Column(Float, nullable=True)  # 0.0 to 1.0

    # Receipt/attachment URL
    receipt_url = Column(String(500), nullable=True)  # URL to receipt image

    # Notes field for additional information
    notes = Column(Text, nullable=True)  # Extended notes

    # Timestamps
    spent_at = Column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )
    created_at = Column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    deleted_at = Column(
        DateTime(timezone=True), nullable=True, default=None, index=True
    )  # Soft delete support

    # Relationships
    user = relationship("User", back_populates="transactions")
    goal = relationship(
        "Goal", backref="transactions"
    )  # Link to Goal for savings tracking

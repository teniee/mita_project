"""Obligation reviews, an end date for saved payments, the US state and the
household's gross income, and the user's decisions on proposed windows.

Revision ID: 0047
Revises: 0046
Create Date: 2026-12-18

Owner brief 2026-12-18 (docs/chatgpt-app/release-2.12/). Additive only: no
existing row changes, no backfill of any kind — a saved payment with no review
row is "unconfirmed" by derivation, never stamped as confirmed (§4: never
assign origin = app or user_confirmed to legacy rows in bulk).

``scheduled_expenses.ends_on`` — a saved payment the user stopped paying from
a date: no due date on or after it (``monthly_obligations.due_dates_in_month``).
NULL = it runs on. The legacy processor never fires a row on or after it.

``mcp_obligation_reviews`` — what the user said about a saved payment, one row
per decision, never the conversation: ``stated`` (saved from the user's words
by ``add_recurring_expense``), ``confirmed`` (still current), ``corrected``
(wrong from the start: amount, name or day changed in place), ``changed``
(changed from a date: the old row ends, a successor starts), ``not_mine``
(never the user's: cancelled), ``stopped`` (ended from a date). ``before`` /
``after`` hold the row's own columns, so ``undone`` restores them exactly.
Origin (who wrote the row: ``scheduled_expenses.origin``) and reliability
(what the user confirmed: this table) stay apart.

``mcp_user_profiles.us_state`` (ISO 3166-2 ``US-XX``, DC included, no
territory) and ``household_gross_income_min`` / ``_max`` / ``_year`` — the
whole household's yearly income before tax, stated as an amount or a range,
in USD of that year, ONLY for comparing with the Census distribution of the
state. Optional, never needed for a budget (built on the stated net income).

``mcp_window_decisions`` — the user's answer to MITA's proposed windows for
one line of one month: ``accepted``, ``changed`` (their own windows),
``rejected`` (never proposed again for that month), ``limit_only`` ("no
dates, only a limit"). One row per user, month and line.

Grants: scripts/mcp/mcp_service_role.sql (column-level UPDATE on
``scheduled_expenses``; the two new tables). Cost: metadata-only ADD COLUMNs;
two small new tables.

Downgrade drops what this adds. A payment stopped from a date runs on again,
corrected rows keep their corrected values (the reviews that could undo them
are dropped with the table).
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision = "0047"
down_revision = "0046"
branch_labels = None
depends_on = None

REVIEW_ACTIONS = (
    "stated",
    "confirmed",
    "corrected",
    "changed",
    "not_mine",
    "stopped",
    "undone",
)
WINDOW_DECISIONS = ("accepted", "changed", "rejected", "limit_only")


def upgrade():
    op.add_column("scheduled_expenses", sa.Column("ends_on", sa.Date(), nullable=True))

    op.create_table(
        "mcp_obligation_reviews",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "scheduled_expense_id",
            UUID(as_uuid=True),
            sa.ForeignKey("scheduled_expenses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("before", JSONB(), nullable=True),
        sa.Column("after", JSONB(), nullable=True),
        sa.Column("successor_id", UUID(as_uuid=True), nullable=True),
        sa.Column(
            "undoes_id",
            UUID(as_uuid=True),
            sa.ForeignKey("mcp_obligation_reviews.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("undone_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "action IN (" + ", ".join(f"'{a}'" for a in REVIEW_ACTIONS) + ")",
            name="ck_mcp_obligation_reviews_action",
        ),
    )
    op.create_index(
        "ix_mcp_obligation_reviews_user_expense",
        "mcp_obligation_reviews",
        ["user_id", "scheduled_expense_id", "created_at"],
    )

    op.add_column(
        "mcp_user_profiles", sa.Column("us_state", sa.String(5), nullable=True)
    )
    op.add_column(
        "mcp_user_profiles",
        sa.Column("household_gross_income_min", sa.Numeric(14, 2), nullable=True),
    )
    op.add_column(
        "mcp_user_profiles",
        sa.Column("household_gross_income_max", sa.Numeric(14, 2), nullable=True),
    )
    op.add_column(
        "mcp_user_profiles",
        sa.Column("household_gross_income_year", sa.SmallInteger(), nullable=True),
    )
    op.create_check_constraint(
        "ck_mcp_user_profiles_us_state",
        "mcp_user_profiles",
        "us_state IS NULL OR us_state ~ '^US-[A-Z]{2}$'",
    )
    op.create_check_constraint(
        "ck_mcp_user_profiles_gross_income",
        "mcp_user_profiles",
        "(household_gross_income_min IS NULL) = (household_gross_income_year IS NULL) "
        "AND (household_gross_income_max IS NULL OR "
        "(household_gross_income_min IS NOT NULL "
        "AND household_gross_income_max >= household_gross_income_min)) "
        "AND (household_gross_income_min IS NULL OR household_gross_income_min >= 0)",
    )

    op.create_table(
        "mcp_window_decisions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("line", sa.String(140), nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("windows", JSONB(), nullable=False, server_default="[]"),
        sa.Column("plan_revision", sa.String(64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "decision IN (" + ", ".join(f"'{d}'" for d in WINDOW_DECISIONS) + ")",
            name="ck_mcp_window_decisions_decision",
        ),
        sa.CheckConstraint(
            "EXTRACT(DAY FROM month) = 1", name="ck_mcp_window_decisions_month"
        ),
        sa.UniqueConstraint(
            "user_id", "month", "line", name="uq_mcp_window_decisions_line"
        ),
    )


def downgrade():
    op.drop_table("mcp_window_decisions")
    op.drop_constraint(
        "ck_mcp_user_profiles_gross_income", "mcp_user_profiles", type_="check"
    )
    op.drop_constraint(
        "ck_mcp_user_profiles_us_state", "mcp_user_profiles", type_="check"
    )
    for column in (
        "household_gross_income_year",
        "household_gross_income_max",
        "household_gross_income_min",
        "us_state",
    ):
        op.drop_column("mcp_user_profiles", column)
    op.drop_index(
        "ix_mcp_obligation_reviews_user_expense", table_name="mcp_obligation_reviews"
    )
    op.drop_table("mcp_obligation_reviews")
    op.drop_column("scheduled_expenses", "ends_on")

"""Household composition: how many of the household are children under 14.

Revision ID: 0046
Revises: 0045
Create Date: 2026-12-01

Owner brief 2026-12-01 (economic personalization,
docs/chatgpt-app/economic-personalization.md). Additive only: one nullable
column and one CHECK on ``mcp_user_profiles``; no existing row changes.

``children_under_14`` — what the user stated: how many of the
``household_size`` people the budget covers are children under 14. The
official surveys MITA classifies a household against count people on the
modified OECD scale (1 for the first adult, 0.5 for each other person aged
14 or over, 0.3 for each child under 14), so the number of children changes
the household's adult equivalents. NULL means never stated: MITA then counts
everyone else as aged 14 or over and says its income class is provisional.
At least one person is 14 or over (the user), so the count is at most
``household_size - 1``, and it needs a household size.

Written by the MCP service (``update_financial_profile``); the MCP role's
table-level grant on ``mcp_user_profiles`` already covers the column
(scripts/mcp/mcp_service_role.sql) — no grant changes.

Cost: ``ADD COLUMN`` of a nullable column is metadata-only on PostgreSQL 11+;
the CHECK scans the table once while it is added.

Downgrade drops the column and its CHECK: households count every other member
as aged 14 or over again (provisional), exactly as before the user said.
"""

import sqlalchemy as sa

from alembic import op

revision = "0046"
down_revision = "0045"
branch_labels = None
depends_on = None

CHECK_NAME = "ck_mcp_user_profiles_children_under_14"
CHECK = (
    "children_under_14 IS NULL OR (household_size IS NOT NULL "
    "AND children_under_14 >= 0 AND children_under_14 <= household_size - 1)"
)


def upgrade():
    op.add_column(
        "mcp_user_profiles",
        sa.Column("children_under_14", sa.SmallInteger(), nullable=True),
    )
    op.create_check_constraint(CHECK_NAME, "mcp_user_profiles", CHECK)


def downgrade():
    op.drop_constraint(CHECK_NAME, "mcp_user_profiles", type_="check")
    op.drop_column("mcp_user_profiles", "children_under_14")

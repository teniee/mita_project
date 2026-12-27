"""Freeze the effective legacy mappings for each saved month before any edits."""

from alembic import op

revision = "0049"
down_revision = "0048"
branch_labels = depends_on = None


def upgrade():
    op.execute(
        """
    CREATE TABLE mcp_month_rules (
        user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        month date NOT NULL CHECK (extract(day from month)=1),
        line_key varchar(50) NOT NULL,
        replaces jsonb NOT NULL CHECK(jsonb_typeof(replaces)='array'),
        counts jsonb CHECK(counts IS NULL OR jsonb_typeof(counts)='array'),
        PRIMARY KEY(user_id,month,line_key)
    )"""
    )


def downgrade():
    op.execute(
        "DO $$ BEGIN IF EXISTS (SELECT 1 FROM mcp_month_rules WHERE TRUE) THEN RAISE EXCEPTION 'Keep saved mappings. Roll back service only.'; END IF; END $$"
    )
    op.drop_table("mcp_month_rules")

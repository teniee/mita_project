"""Reported checkpoints, confirmed receipts and an expected date. No assumed cash."""

from alembic import op

revision = "0050"
down_revision = "0049"
branch_labels = depends_on = None


def upgrade():
    op.execute(
        """CREATE TABLE mcp_balance_checkpoints(
        id uuid PRIMARY KEY, user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        amount numeric(14,2) NOT NULL, currency varchar(3) NOT NULL, zone varchar(64) NOT NULL,
        checked_at timestamptz NOT NULL, day date NOT NULL,
        complete boolean NOT NULL, included_savings numeric(14,2) NOT NULL CHECK (included_savings>=0),
        version integer NOT NULL DEFAULT 1, cancelled_at timestamptz,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        UNIQUE (user_id, id))"""
    )
    op.execute(
        "CREATE INDEX ix_money_latest ON mcp_balance_checkpoints(user_id,checked_at DESC)"
    )
    op.execute(
        """CREATE TABLE mcp_income_receipts(
        id uuid PRIMARY KEY, user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        amount numeric(14,2) NOT NULL CHECK(amount>0), currency varchar(3) NOT NULL,
        day date NOT NULL, received_at timestamptz,
        kind varchar(12) NOT NULL CHECK(kind IN ('pay','other','refund')),
        boundary_id uuid, included boolean,
        version integer NOT NULL DEFAULT 1, cancelled_at timestamptz,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        CHECK((boundary_id IS NULL) = (included IS NULL)),
        FOREIGN KEY(user_id,boundary_id) REFERENCES mcp_balance_checkpoints(user_id,id) ON DELETE CASCADE)"""
    )
    op.execute("CREATE INDEX ix_income_dates ON mcp_income_receipts(user_id,day)")
    op.execute(
        """ALTER TABLE transactions ADD COLUMN balance_boundary_id uuid,
        ADD COLUMN included_in_balance boolean,
        ADD CONSTRAINT ck_transaction_boundary CHECK ((balance_boundary_id IS NULL) = (included_in_balance IS NULL))"""
    )
    op.execute(
        """ALTER TABLE mcp_user_profiles ADD COLUMN next_income_date date,
        ADD COLUMN income_date_confirmed_at timestamptz,
        ADD COLUMN income_date_source varchar(16)"""
    )
    op.execute(
        """CREATE TABLE mcp_money_requests(
        user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        key_hash varchar(64) NOT NULL, request_hash varchar(64) NOT NULL,
        resource_id uuid NOT NULL, PRIMARY KEY(user_id,key_hash))"""
    )


def downgrade():
    op.execute(
        """DO $$ BEGIN IF EXISTS (SELECT 1 FROM mcp_balance_checkpoints)
        OR EXISTS(SELECT 1 FROM mcp_income_receipts)
        OR EXISTS(SELECT 1 FROM mcp_user_profiles WHERE next_income_date IS NOT NULL)
        THEN RAISE EXCEPTION 'Keep real-money data. Roll back service only.'; END IF; END $$"""
    )
    op.drop_table("mcp_money_requests")
    op.execute(
        "ALTER TABLE mcp_user_profiles DROP COLUMN next_income_date,DROP COLUMN income_date_confirmed_at,DROP COLUMN income_date_source"
    )
    op.execute(
        "ALTER TABLE transactions DROP COLUMN balance_boundary_id,DROP COLUMN included_in_balance"
    )
    op.drop_table("mcp_income_receipts")
    op.drop_table("mcp_balance_checkpoints")

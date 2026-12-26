"""Stated frequency only. Unknown is not a recurring expense."""

import sqlalchemy as sa

from alembic import op

revision = "0048"
down_revision = "0047"
branch_labels = depends_on = None


def upgrade():
    op.add_column("transactions", sa.Column("one_off", sa.Boolean()))


def downgrade():
    op.execute(
        "DO $$ BEGIN IF EXISTS (SELECT 1 FROM transactions WHERE one_off IS NOT NULL) THEN RAISE EXCEPTION 'Keep stated frequency data. Roll back service only.'; END IF; END $$"
    )
    op.drop_column("transactions", "one_off")

"""Support released assignments and invalidate old quotations.

Revision ID: 91c8d55e4f20
Revises: 08c33deeeb19
Create Date: 2026-12-12 18:45:00
"""

from alembic import op
import sqlalchemy as sa


revision = "91c8d55e4f20"
down_revision = "08c33deeeb19"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("quotations") as batch_op:
        batch_op.drop_constraint("ck_quotations_status", type_="check")
        batch_op.create_check_constraint(
            "ck_quotations_status",
            "status IN ('PROPOSED', 'ACCEPTED', 'DECLINED', 'SUPERSEDED', 'VOIDED')",
        )


def downgrade():
    op.execute(sa.text("UPDATE quotations SET status = 'SUPERSEDED' WHERE status = 'VOIDED'"))
    with op.batch_alter_table("quotations") as batch_op:
        batch_op.drop_constraint("ck_quotations_status", type_="check")
        batch_op.create_check_constraint(
            "ck_quotations_status",
            "status IN ('PROPOSED', 'ACCEPTED', 'DECLINED', 'SUPERSEDED')",
        )

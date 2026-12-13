"""Add is_demo flags to provider_profiles and breakdown_requests.

Revision ID: a7c9e21b4f08
Revises: 62fa1c4d2e90
Create Date: 2026-12-13 17:46:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "a7c9e21b4f08"
down_revision = "62fa1c4d2e90"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "provider_profiles",
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index(op.f("ix_provider_profiles_is_demo"), "provider_profiles", ["is_demo"], unique=False)

    op.add_column(
        "breakdown_requests",
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index(op.f("ix_breakdown_requests_is_demo"), "breakdown_requests", ["is_demo"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_breakdown_requests_is_demo"), table_name="breakdown_requests")
    op.drop_column("breakdown_requests", "is_demo")

    op.drop_index(op.f("ix_provider_profiles_is_demo"), table_name="provider_profiles")
    op.drop_column("provider_profiles", "is_demo")

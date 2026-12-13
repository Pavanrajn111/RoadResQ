"""Provider verification documents and complaint tracking.

Revision ID: 62fa1c4d2e90
Revises: 4b4af013d9ec
Create Date: 2026-12-12 19:10:00
"""

from alembic import op
import sqlalchemy as sa


revision = "62fa1c4d2e90"
down_revision = "4b4af013d9ec"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "provider_documents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("provider_id", sa.Integer(), nullable=False),
        sa.Column("document_type", sa.String(length=20), nullable=False),
        sa.Column("stored_filename", sa.String(length=255), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("review_note", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "document_type IN ('ID', 'SHOP_PHOTO', 'LICENSE')",
            name="ck_provider_document_type",
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="ck_provider_document_status",
        ),
        sa.ForeignKeyConstraint(["provider_id"], ["provider_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider_id", "document_type", name="uq_provider_document_type"),
    )
    with op.batch_alter_table("provider_documents") as batch_op:
        batch_op.create_index("ix_provider_documents_provider_id", ["provider_id"], unique=False)

    op.create_table(
        "complaints",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("request_id", sa.Integer(), nullable=False),
        sa.Column("reporter_user_id", sa.Integer(), nullable=False),
        sa.Column("subject", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("admin_note", sa.Text(), nullable=True),
        sa.Column("resolved_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('OPEN', 'IN_REVIEW', 'RESOLVED')",
            name="ck_complaints_status",
        ),
        sa.ForeignKeyConstraint(["request_id"], ["breakdown_requests.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reporter_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("complaints") as batch_op:
        batch_op.create_index("ix_complaints_request_id", ["request_id"], unique=False)
        batch_op.create_index("ix_complaints_reporter_user_id", ["reporter_user_id"], unique=False)
        batch_op.create_index("ix_complaints_status", ["status"], unique=False)


def downgrade():
    with op.batch_alter_table("complaints") as batch_op:
        batch_op.drop_index("ix_complaints_status")
        batch_op.drop_index("ix_complaints_reporter_user_id")
        batch_op.drop_index("ix_complaints_request_id")
    op.drop_table("complaints")
    with op.batch_alter_table("provider_documents") as batch_op:
        batch_op.drop_index("ix_provider_documents_provider_id")
    op.drop_table("provider_documents")

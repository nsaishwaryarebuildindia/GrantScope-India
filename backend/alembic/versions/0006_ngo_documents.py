"""Add private NGO registration documents table.

Revision ID: 0006_ngo_documents
Revises: 0005_ngo_verification_and_preferences
Create Date: 2026-12-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0006_ngo_documents"
down_revision: str | None = "0005_ngo_verification_and_preferences"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ngo_documents",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "ngo_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("ngo_users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("document_type", sa.String(length=20), nullable=False),
        sa.Column("object_key", sa.String(length=500), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column(
            "security_scan_status",
            sa.String(length=30),
            nullable=False,
            server_default="unscanned",
        ),
        sa.Column(
            "verification_status",
            sa.String(length=20),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "verified_by_admin_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("admin_users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("object_key", name="uq_ngo_documents_object_key"),
        sa.UniqueConstraint("ngo_user_id", "document_type", name="uq_ngo_document_type"),
    )
    op.create_index("ix_ngo_documents_ngo_user_id", "ngo_documents", ["ngo_user_id"])


def downgrade() -> None:
    op.drop_index("ix_ngo_documents_ngo_user_id", table_name="ngo_documents")
    op.drop_table("ngo_documents")

"""Add linkedin_connections and linkedin_ingested_posts tables.

Revision ID: 0004_linkedin_integration
Revises: 0003_contact_submissions
Create Date: 2026-12-30
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0004_linkedin_integration"
down_revision: str | None = "0003_contact_submissions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "linkedin_connections",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_urn", sa.String(length=120), nullable=False),
        sa.Column("organization_name", sa.String(length=255), nullable=False),
        sa.Column(
            "connected_by_admin_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("admin_users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("access_token_encrypted", sa.Text(), nullable=True),
        sa.Column("refresh_token_encrypted", sa.Text(), nullable=True),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("refresh_token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scopes", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="disconnected"),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_successful_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organization_urn", name="uq_linkedin_connections_organization_urn"),
    )
    op.create_index("ix_linkedin_connections_status", "linkedin_connections", ["status"])

    op.create_table(
        "linkedin_ingested_posts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "connection_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("linkedin_connections.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("post_urn", sa.String(length=200), nullable=False),
        sa.Column("post_url", sa.Text(), nullable=True),
        sa.Column("published_at_linkedin", sa.DateTime(timezone=True), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("extraction_status", sa.String(length=30), nullable=False, server_default="queued"),
        sa.Column(
            "opportunity_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("opportunities.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("post_urn", name="uq_linkedin_ingested_posts_post_urn"),
    )
    op.create_index(
        "ix_linkedin_ingested_posts_connection_id",
        "linkedin_ingested_posts",
        ["connection_id"],
    )
    op.create_index(
        "ix_linkedin_ingested_posts_post_urn",
        "linkedin_ingested_posts",
        ["post_urn"],
    )
    op.create_index(
        "ix_linkedin_ingested_posts_content_hash",
        "linkedin_ingested_posts",
        ["content_hash"],
    )
    op.create_index(
        "ix_linkedin_ingested_posts_extraction_status",
        "linkedin_ingested_posts",
        ["extraction_status"],
    )


def downgrade() -> None:
    op.drop_table("linkedin_ingested_posts")
    op.drop_table("linkedin_connections")

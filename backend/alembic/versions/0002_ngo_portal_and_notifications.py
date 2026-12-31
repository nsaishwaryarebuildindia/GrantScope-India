"""Add NGO portal, saved opportunities, application tracking, and notifications tables.

Revision ID: 0002_ngo_notifications
Revises: 0001_initial_schema
Create Date: 2026-12-30
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_ngo_notifications"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "ngo_users",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("email", name="uq_ngo_users_email"),
    )
    op.create_index("ix_ngo_users_email", "ngo_users", ["email"], unique=True)

    op.create_table(
        "ngo_profiles",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "ngo_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("ngo_users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("organisation_name", sa.String(length=255), nullable=False),
        sa.Column("organisation_type", sa.String(length=80), nullable=False),
        sa.Column("registration_type", sa.String(length=100), nullable=True),
        sa.Column("registration_number", sa.String(length=100), nullable=True),
        sa.Column("year_established", sa.Integer(), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("districts", JSON_TYPE, nullable=True),
        sa.Column("focus_sectors", JSON_TYPE, nullable=True),
        sa.Column("capabilities_summary", sa.Text(), nullable=True),
        sa.Column("annual_budget_band", sa.String(length=100), nullable=True),
        sa.Column("website_url", sa.Text(), nullable=True),
        sa.Column("has_12a", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("has_80g", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("has_csr1", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("has_fcra", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("ngo_user_id", name="uq_ngo_profiles_ngo_user_id"),
    )

    op.create_table(
        "saved_opportunities",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "ngo_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("ngo_users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "opportunity_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("opportunities.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("ngo_user_id", "opportunity_id", name="uq_saved_ngo_opportunity"),
    )
    op.create_index("ix_saved_opportunities_ngo_user_id", "saved_opportunities", ["ngo_user_id"])
    op.create_index("ix_saved_opportunities_opportunity_id", "saved_opportunities", ["opportunity_id"])

    op.create_table(
        "opportunity_applications",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "ngo_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("ngo_users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "opportunity_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("opportunities.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("ngo_user_id", "opportunity_id", name="uq_application_ngo_opportunity"),
    )
    op.create_index("ix_opportunity_applications_ngo_user_id", "opportunity_applications", ["ngo_user_id"])
    op.create_index("ix_opportunity_applications_opportunity_id", "opportunity_applications", ["opportunity_id"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("recipient_type", sa.String(length=20), nullable=False),
        sa.Column("recipient_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "related_opportunity_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("opportunities.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("channel", sa.String(length=30), nullable=False),
        sa.Column("delivery_status", sa.String(length=30), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_notifications_recipient_type", "notifications", ["recipient_type"])
    op.create_index("ix_notifications_recipient_id", "notifications", ["recipient_id"])


def downgrade() -> None:
    op.drop_table("notifications")
    op.drop_table("opportunity_applications")
    op.drop_table("saved_opportunities")
    op.drop_table("ngo_profiles")
    op.drop_table("ngo_users")

"""Add NGO email verification and notification preference columns.

Revision ID: 0005_ngo_verification_and_preferences
Revises: 0004_linkedin_integration
Create Date: 2026-12-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0005_ngo_verification_and_preferences"
down_revision: str | None = "0004_linkedin_integration"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Additive columns preserving existing NGO accounts safely as verified & opted-in."""
    op.add_column(
        "ngo_users",
        sa.Column(
            "is_email_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.add_column(
        "ngo_users",
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "ngo_users",
        sa.Column(
            "notify_funding_alerts",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.add_column(
        "ngo_users",
        sa.Column(
            "notify_application_updates",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )


def downgrade() -> None:
    """Remove additive verification and notification preference columns."""
    op.drop_column("ngo_users", "notify_application_updates")
    op.drop_column("ngo_users", "notify_funding_alerts")
    op.drop_column("ngo_users", "email_verified_at")
    op.drop_column("ngo_users", "is_email_verified")

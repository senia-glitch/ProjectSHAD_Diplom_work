"""Onboarding progress per user and scenario.

Revision ID: 20261212_onboarding_progress
Revises: 20261212_pd_consents
"""
from alembic import op
import sqlalchemy as sa

revision = "20261212_onboarding_progress"
down_revision = "20261212_pd_consents"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "onboarding_progress",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("scenario_key", sa.String(length=64), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "scenario_key"),
    )


def downgrade():
    op.drop_table("onboarding_progress")

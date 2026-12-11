"""Consents to personal data processing (152-FZ).

Revision ID: 20261212_pd_consents
Revises: 20261211_platform_settings
"""
from alembic import op
import sqlalchemy as sa

revision = "20261212_pd_consents"
down_revision = "20261211_platform_settings"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "pd_consents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pd_consents_user_id", "pd_consents", ["user_id"])


def downgrade():
    op.drop_index("ix_pd_consents_user_id", table_name="pd_consents")
    op.drop_table("pd_consents")

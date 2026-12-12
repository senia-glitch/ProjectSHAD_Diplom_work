"""Keep the exact published policy text for new consents.

Revision ID: 20261212_pd_consent_snapshot
Revises: 20261212_onboarding_progress
"""
from alembic import op
import sqlalchemy as sa

revision = "20261212_pd_consent_snapshot"
down_revision = "20261212_onboarding_progress"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("pd_consents", sa.Column("policy_text", sa.Text(), nullable=True))
    op.create_index("uq_pd_consents_snapshot", "pd_consents", ["user_id", "policy_version"], unique=True,
                    postgresql_where=sa.text("policy_text IS NOT NULL"))


def downgrade():
    op.drop_index("uq_pd_consents_snapshot", table_name="pd_consents")
    op.drop_column("pd_consents", "policy_text")

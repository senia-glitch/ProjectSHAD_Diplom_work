"""Global platform settings edited by the owner in the admin panel.

Revision ID: 20261211_platform_settings
Revises: 20261206_homework
"""
from alembic import op
import sqlalchemy as sa

revision = "20261211_platform_settings"
down_revision = "20261206_homework"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "platform_settings",
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade():
    op.drop_table("platform_settings")

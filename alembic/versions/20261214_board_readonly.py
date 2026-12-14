"""Board members: view-only mode set by the board creator.

Revision ID: 20261214_board_readonly
Revises: 20261214_board_objects
"""
from alembic import op
import sqlalchemy as sa

revision = "20261214_board_readonly"
down_revision = "20261214_board_objects"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("board_members", sa.Column("readonly", sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade():
    op.drop_column("board_members", "readonly")

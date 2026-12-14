"""Board objects: opacity and text labels.

Revision ID: 20261214_board_objects
Revises: 20261214_board_images
"""
from alembic import op
import sqlalchemy as sa

revision = "20261214_board_objects"
down_revision = "20261214_board_images"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("board_strokes", sa.Column("opacity", sa.SmallInteger(), server_default="100", nullable=False))
    op.add_column("board_strokes", sa.Column("text", sa.Text(), nullable=True))


def downgrade():
    op.drop_column("board_strokes", "text")
    op.drop_column("board_strokes", "opacity")

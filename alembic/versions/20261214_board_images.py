"""Pictures on boards: pasted screenshots and photos.

Revision ID: 20261214_board_images
Revises: 20261212_pd_consent_snapshot
"""
from alembic import op
import sqlalchemy as sa

revision = "20261214_board_images"
down_revision = "20261212_pd_consent_snapshot"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("board_strokes", sa.Column("image", sa.String(length=40), nullable=True))
    op.create_table(
        "board_images",
        sa.Column("board_id", sa.String(length=40), nullable=False),
        sa.Column("image_key", sa.String(length=40), nullable=False),
        sa.Column("author_key", sa.String(length=40), nullable=False),
        sa.Column("mime", sa.String(length=16), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["board_id"], ["boards.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("board_id", "image_key"),
    )


def downgrade():
    op.drop_table("board_images")
    op.drop_column("board_strokes", "image")

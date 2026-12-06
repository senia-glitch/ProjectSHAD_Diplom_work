"""Lesson summaries and homework fields of roadmap cards.

Revision ID: 20261206_homework
Revises: 20261201_roadmap
"""
from alembic import op
import sqlalchemy as sa

revision = "20261206_homework"
down_revision = "20261201_roadmap"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("roadmap_cards", sa.Column("is_homework", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("roadmap_cards", sa.Column("due_date", sa.Date(), nullable=True))
    op.add_column("roadmap_cards", sa.Column("done_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("roadmap_cards", sa.Column("done_note", sa.Text(), nullable=True))
    op.create_index("ix_roadmap_cards_student_homework", "roadmap_cards", ["student_user_id"],
                    postgresql_where=sa.text("is_homework"))
    op.create_table(
        "lesson_summaries",
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("lesson_id"),
    )


def downgrade():
    op.drop_table("lesson_summaries")
    op.drop_index("ix_roadmap_cards_student_homework", table_name="roadmap_cards")
    op.drop_column("roadmap_cards", "done_note")
    op.drop_column("roadmap_cards", "done_at")
    op.drop_column("roadmap_cards", "due_date")
    op.drop_column("roadmap_cards", "is_homework")

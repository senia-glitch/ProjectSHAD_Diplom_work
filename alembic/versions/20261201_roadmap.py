"""Student roadmap: cards on four lanes and marks of lessons that already issued a card.

Revision ID: 20261201_roadmap
Revises: 20261130_chat
"""
from alembic import op
import sqlalchemy as sa

revision = "20261201_roadmap"
down_revision = "20261130_chat"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "roadmap_cards",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("tutor_user_id", sa.Integer(), nullable=False),
        sa.Column("student_user_id", sa.Integer(), nullable=False),
        sa.Column("lane", sa.String(length=16), server_default="inbox", nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), server_default="", nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=True),
        sa.Column("quiz_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tutor_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["quiz_id"], ["quizzes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_roadmap_cards_pair_position", "roadmap_cards",
                    ["tutor_user_id", "student_user_id", "position"])
    op.create_table(
        "roadmap_lesson_marks",
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("student_user_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("lesson_id", "student_user_id"),
    )


def downgrade():
    op.drop_table("roadmap_lesson_marks")
    op.drop_index("ix_roadmap_cards_pair_position", table_name="roadmap_cards")
    op.drop_table("roadmap_cards")

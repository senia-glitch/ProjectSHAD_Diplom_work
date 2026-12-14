"""Board modes («только я редактирую», новые участники — просмотр) and member names.

Revision ID: 20261215_board_modes
Revises: 20261215_password_resets
"""
from alembic import op
import sqlalchemy as sa

revision = "20261215_board_modes"
down_revision = "20261215_password_resets"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("boards", sa.Column("edit_lock", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("boards", sa.Column("new_readonly", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("board_members", sa.Column("user_id", sa.Integer(), nullable=True))
    op.add_column("board_members", sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key("board_members_user_id_fkey", "board_members", "users", ["user_id"], ["id"],
                          ondelete="CASCADE")
    op.create_index("ix_board_members_user_id", "board_members", ["user_id"])


def downgrade():
    op.drop_index("ix_board_members_user_id", table_name="board_members")
    op.drop_constraint("board_members_user_id_fkey", "board_members", type_="foreignkey")
    op.drop_column("board_members", "last_seen_at")
    op.drop_column("board_members", "user_id")
    op.drop_column("boards", "new_readonly")
    op.drop_column("boards", "edit_lock")

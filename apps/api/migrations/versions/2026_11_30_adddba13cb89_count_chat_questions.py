"""count chat questions"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "adddba13cb89"
down_revision: str | None = "fcaf5688822a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "chat_turns",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_chat_turns_created_at"), "chat_turns", ["created_at"], unique=False)
    op.create_index("ix_chat_turns_user_id_created_at", "chat_turns", ["user_id", "created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_chat_turns_user_id_created_at", table_name="chat_turns")
    op.drop_index(op.f("ix_chat_turns_created_at"), table_name="chat_turns")
    op.drop_table("chat_turns")

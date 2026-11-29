"""add inbox tokens and inbox messages"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "fcaf5688822a"
down_revision: str | None = "2f80ebaf362f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "inbox_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("sender", sa.String(length=255), nullable=False),
        sa.Column("subject", sa.String(length=500), nullable=False),
        sa.Column("queued", sa.Integer(), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inbox_messages_user_id_received_at", "inbox_messages", ["user_id", "received_at"], unique=False)
    op.add_column("users", sa.Column("inbox_token", sa.String(length=32), nullable=True))
    op.create_unique_constraint("users_inbox_token_key", "users", ["inbox_token"])


def downgrade() -> None:
    op.execute("DELETE FROM documents WHERE origin = 'email'")
    op.drop_constraint("users_inbox_token_key", "users", type_="unique")
    op.drop_column("users", "inbox_token")
    op.drop_index("ix_inbox_messages_user_id_received_at", table_name="inbox_messages")
    op.drop_table("inbox_messages")

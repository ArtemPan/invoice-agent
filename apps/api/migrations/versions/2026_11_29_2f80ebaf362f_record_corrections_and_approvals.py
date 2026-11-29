"""record corrections and approvals"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "2f80ebaf362f"
down_revision: str | None = "8b65c42ddff4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("corrected_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("documents", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.execute("UPDATE documents SET status = 'valid' WHERE status = 'approved'")
    op.drop_column("documents", "approved_at")
    op.drop_column("documents", "corrected_at")

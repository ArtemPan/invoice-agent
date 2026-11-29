"""add discount and tax rate to invoices"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "8b65c42ddff4"
down_revision: str | None = "ccec758855b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("invoices", sa.Column("discount", sa.Numeric(precision=14, scale=2), nullable=True))
    op.add_column("invoices", sa.Column("tax_rate", sa.Numeric(precision=5, scale=2), nullable=True))


def downgrade() -> None:
    op.drop_column("invoices", "tax_rate")
    op.drop_column("invoices", "discount")

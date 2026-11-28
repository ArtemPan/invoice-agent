"""add accounts, sessions and stored files"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "ccec758855b4"
down_revision: str | None = "c99f67cd5818"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CLI_USER_ID = "00000000-0000-4000-8000-000000000001"
SHOWCASE_USER_ID = "00000000-0000-4000-8000-000000000002"


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum("guest", "member", "system", name="userkind", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index(op.f("ix_users_expires_at"), "users", ["expires_at"], unique=False)
    op.execute(f"INSERT INTO users (id, kind) VALUES ('{CLI_USER_ID}', 'system'), ('{SHOWCASE_USER_ID}', 'system')")

    op.create_table(
        "sessions",
        sa.Column("token_digest", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("token_digest"),
    )
    op.create_index(op.f("ix_sessions_expires_at"), "sessions", ["expires_at"], unique=False)
    op.create_index(op.f("ix_sessions_user_id"), "sessions", ["user_id"], unique=False)

    op.create_table(
        "failed_logins",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_failed_logins_email_attempted_at", "failed_logins", ["email", "attempted_at"], unique=False)

    op.create_table(
        "stored_files",
        sa.Column("key", sa.String(length=255), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )

    op.add_column("documents", sa.Column("owner_id", sa.Uuid(), nullable=True))
    op.add_column(
        "documents",
        sa.Column(
            "origin",
            sa.Enum("upload", "sample", name="documentorigin", native_enum=False, length=20),
            server_default="upload",
            nullable=False,
        ),
    )
    op.alter_column("documents", "origin", server_default=None)
    op.execute(f"UPDATE documents SET owner_id = '{CLI_USER_ID}'")
    op.alter_column("documents", "owner_id", nullable=False)
    op.create_foreign_key("fk_documents_owner_id_users", "documents", "users", ["owner_id"], ["id"], ondelete="CASCADE")
    op.drop_constraint("documents_sha256_key", "documents", type_="unique")
    op.create_unique_constraint("uq_documents_owner_id_sha256", "documents", ["owner_id", "sha256"])
    op.create_index("ix_documents_owner_id_created_at", "documents", ["owner_id", "created_at"], unique=False)
    op.create_index("ix_documents_storage_key", "documents", ["storage_key"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_documents_storage_key", table_name="documents")
    op.drop_index("ix_documents_owner_id_created_at", table_name="documents")
    op.drop_constraint("uq_documents_owner_id_sha256", "documents", type_="unique")
    op.execute(
        "DELETE FROM documents WHERE id NOT IN "
        "(SELECT DISTINCT ON (sha256) id FROM documents ORDER BY sha256, origin = 'sample', created_at)"
    )
    op.create_unique_constraint("documents_sha256_key", "documents", ["sha256"])
    op.drop_constraint("fk_documents_owner_id_users", "documents", type_="foreignkey")
    op.drop_column("documents", "origin")
    op.drop_column("documents", "owner_id")
    op.drop_table("stored_files")
    op.drop_index("ix_failed_logins_email_attempted_at", table_name="failed_logins")
    op.drop_table("failed_logins")
    op.drop_index(op.f("ix_sessions_user_id"), table_name="sessions")
    op.drop_index(op.f("ix_sessions_expires_at"), table_name="sessions")
    op.drop_table("sessions")
    op.drop_index(op.f("ix_users_expires_at"), table_name="users")
    op.drop_table("users")

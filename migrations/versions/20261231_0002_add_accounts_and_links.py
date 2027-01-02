"""Add accounts and links"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("role", sa.Enum("owner", "guest", name="role"), nullable=False),
        sa.Column("password_hash", sa.String(), nullable=True),
        sa.Column("privacy_accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("adult_confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role = 'owner' OR (password_hash IS NOT NULL"
            " AND privacy_accepted_at IS NOT NULL AND adult_confirmed_at IS NOT NULL)",
            name=op.f("accounts_guest_complete_check"),
        ),
        sa.CheckConstraint("email = lower(email)", name=op.f("accounts_email_lowercase_check")),
        sa.PrimaryKeyConstraint("id", name=op.f("accounts_pkey")),
        sa.UniqueConstraint("email", name=op.f("accounts_email_key")),
    )
    op.create_index(
        "accounts_one_owner_idx",
        "accounts",
        ["role"],
        unique=True,
        postgresql_where=sa.text("role = 'owner'"),
    )
    op.create_table(
        "links",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Enum("invitation", "password", name="link_kind"), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("refusals", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("links_pkey")),
        sa.UniqueConstraint("token_hash", name=op.f("links_token_hash_key")),
    )


def downgrade() -> None:
    op.drop_table("links")
    op.drop_index("accounts_one_owner_idx", table_name="accounts")
    op.drop_table("accounts")
    # O Alembic não apaga os tipos sozinho, e criar as tabelas de novo falharia
    op.execute("DROP TYPE link_kind")
    op.execute("DROP TYPE role")

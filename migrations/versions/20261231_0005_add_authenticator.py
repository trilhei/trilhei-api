"""Add authenticator"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("accounts", sa.Column("authenticator_key", sa.LargeBinary(), nullable=True))
    op.add_column("accounts", sa.Column("authenticator_step", sa.BigInteger(), nullable=True))
    op.create_check_constraint(
        op.f("accounts_authenticator_has_key_check"),
        "accounts",
        "authenticator_step IS NULL OR authenticator_key IS NOT NULL",
    )
    op.add_column(
        "sessions",
        sa.Column("limited", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )


def downgrade() -> None:
    # Sem a coluna, uma sessão limitada passaria a valer para tudo
    op.execute("DELETE FROM sessions WHERE limited")
    op.drop_column("sessions", "limited")
    op.drop_constraint(op.f("accounts_authenticator_has_key_check"), "accounts")
    op.drop_column("accounts", "authenticator_step")
    op.drop_column("accounts", "authenticator_key")

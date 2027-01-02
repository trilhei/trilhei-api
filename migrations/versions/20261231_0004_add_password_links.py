"""Add password links"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("links", sa.Column("account_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("links_account_id_fkey"),
        "links",
        "accounts",
        ["account_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(op.f("links_account_id_idx"), "links", ["account_id"])
    op.create_check_constraint(
        op.f("links_only_password_has_account_check"),
        "links",
        "(kind = 'password') = (account_id IS NOT NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("links_only_password_has_account_check"), "links")
    # Sem a coluna, um link de senha não diz de quem é
    op.execute("DELETE FROM links WHERE kind = 'password'")
    op.drop_column("links", "account_id")

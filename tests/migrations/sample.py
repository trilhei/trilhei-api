"""Tabela de exemplo, que só existe no banco dos testes"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "sample"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = "0001"


def upgrade() -> None:
    op.create_table("sample", sa.Column("id", sa.Uuid, primary_key=True))


def downgrade() -> None:
    op.drop_table("sample")

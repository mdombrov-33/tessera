"""initialize artifact metadata and pgvector

Revision ID: 90bdba8edef3
Revises:
Create Date: 2026-12-10 08:51:02.552402

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "90bdba8edef3"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "artifacts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("scope_id", sa.String(128), nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
    )
    op.create_index("ix_artifacts_scope_id", "artifacts", ["scope_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_artifacts_scope_id", table_name="artifacts")
    op.drop_table("artifacts")

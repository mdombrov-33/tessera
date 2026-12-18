"""bind evidence to environments

Revision ID: f1a2bae72b69
Revises: a9ef9a83acb9
Create Date: 2026-12-18 19:56:26.296933

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f1a2bae72b69"
down_revision: str | Sequence[str] | None = "a9ef9a83acb9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    for table in ("ingestion_credentials", "evidence_traces"):
        op.add_column(table, sa.Column("environment_id", sa.String(length=36), nullable=True))
        op.create_foreign_key(
            f"fk_{table}_environment", table, "environments", ["environment_id"], ["id"]
        )


def downgrade() -> None:
    """Downgrade schema."""
    for table in ("ingestion_credentials", "evidence_traces"):
        op.drop_constraint(f"fk_{table}_environment", table, type_="foreignkey")
        op.drop_column(table, "environment_id")

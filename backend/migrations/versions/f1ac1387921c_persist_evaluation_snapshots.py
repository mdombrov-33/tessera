"""persist evaluation snapshots

Revision ID: f1ac1387921c
Revises: 1c69e699a938
Create Date: 2026-12-17 23:11:05.053956

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f1ac1387921c"
down_revision: str | Sequence[str] | None = "1c69e699a938"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "evaluation_snapshots",
        sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id"), primary_key=True),
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("snapshot_json", sa.JSON(), nullable=False),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("evaluation_snapshots")

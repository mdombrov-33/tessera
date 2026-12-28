"""allow unscoped explorer captures

Revision ID: 2fb40ae16491
Revises: d8fae392a5d7
Create Date: 2026-12-21 22:12:43.610467

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2fb40ae16491"
down_revision: str | Sequence[str] | None = "d8fae392a5d7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column(
        "evidence_explorer_captures", "environment_id", existing_type=sa.String(36), nullable=True
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column(
        "evidence_explorer_captures", "environment_id", existing_type=sa.String(36), nullable=False
    )

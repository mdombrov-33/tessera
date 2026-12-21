"""add explorer captures

Revision ID: 5e71f94ace9d
Revises: f1a2bae72b69
Create Date: 2026-12-21 20:57:16.968412

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "5e71f94ace9d"
down_revision: Union[str, Sequence[str], None] = "f1a2bae72b69"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "evidence_explorer_captures",
        sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id"), primary_key=True),
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("trace_id", sa.String(255), nullable=False),
        sa.Column("environment_id", sa.String(36), nullable=False),
        sa.Column("trace_revision", sa.Integer(), nullable=False),
        sa.Column("span_ids", sa.JSON(), nullable=False),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("evidence_explorer_captures")

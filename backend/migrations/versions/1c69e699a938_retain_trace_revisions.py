"""retain trace revisions

Revision ID: 1c69e699a938
Revises: 3e67f7d5a150
Create Date: 2026-12-17 23:08:57.894283

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "1c69e699a938"
down_revision: str | Sequence[str] | None = "3e67f7d5a150"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "evidence_trace_revisions",
        sa.Column("project_id", sa.String(36), primary_key=True),
        sa.Column("trace_id", sa.String(255), primary_key=True),
        sa.Column("revision", sa.Integer(), primary_key=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id", "trace_id"], ["evidence_traces.project_id", "evidence_traces.id"]
        ),
    )
    op.execute(
        "INSERT INTO evidence_trace_revisions (project_id, trace_id, revision, metadata_json) "
        "SELECT project_id, id, COALESCE((metadata_json ->> 'revision')::integer, 1), "
        "metadata_json FROM evidence_traces"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("evidence_trace_revisions")

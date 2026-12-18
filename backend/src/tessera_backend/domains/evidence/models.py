"""Persistence for project-scoped ingestion credentials and metadata."""

from sqlalchemy import JSON, ForeignKey, ForeignKeyConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from tessera_backend.database import Base


class IngestionCredential(Base):
    __tablename__ = "ingestion_credentials"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)


class StoredTrace(Base):
    __tablename__ = "evidence_traces"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    metadata_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)


class StoredTraceRevision(Base):
    __tablename__ = "evidence_trace_revisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "trace_id"], ["evidence_traces.project_id", "evidence_traces.id"]
        ),
    )

    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    metadata_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)


class StoredEvaluationSnapshot(Base):
    __tablename__ = "evaluation_snapshots"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    snapshot_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)


class StoredSpan(Base):
    __tablename__ = "evidence_spans"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "trace_id"], ["evidence_traces.project_id", "evidence_traces.id"]
        ),
    )

    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    metadata_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)

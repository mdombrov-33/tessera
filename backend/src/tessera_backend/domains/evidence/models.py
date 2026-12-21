"""Persistence for project-scoped evidence metadata and snapshots."""

from sqlalchemy import JSON, ForeignKey, ForeignKeyConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from tessera_backend.database import Base


class StoredTrace(Base):
    __tablename__ = "evidence_traces"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    environment_id: Mapped[str | None] = mapped_column(ForeignKey("environments.id"), nullable=True)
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


class StoredOtlpProvenance(Base):
    __tablename__ = "evidence_otlp_provenance"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "trace_id", "span_id"],
            ["evidence_spans.project_id", "evidence_spans.trace_id", "evidence_spans.id"],
        ),
    )

    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    span_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    mapping_version: Mapped[str] = mapped_column(String(64), nullable=False)
    diagnostics_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)


class StoredExplorerCapture(Base):
    __tablename__ = "evidence_explorer_captures"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(255), nullable=False)
    environment_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    trace_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    span_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)


class StoredExplorerCaptureSpan(Base):
    __tablename__ = "evidence_explorer_capture_spans"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "capture_id"],
            ["evidence_explorer_captures.project_id", "evidence_explorer_captures.id"],
            ondelete="CASCADE",
        ),
    )

    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    capture_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    span_id: Mapped[str] = mapped_column(String(255), primary_key=True)

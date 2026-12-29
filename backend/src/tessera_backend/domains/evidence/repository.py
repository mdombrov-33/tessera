"""Persistence of current metadata, retained revisions and snapshot selections."""

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from tessera_backend.domains.evidence.contracts import EvaluationSnapshot
from tessera_backend.domains.evidence.ingestion_contract import (
    MAX_TRACE_REVISION,
    IngestSpan,
    IngestTrace,
    SpanSummary,
    TraceSummary,
)
from tessera_backend.domains.evidence.models import (
    StoredEvaluationSnapshot,
    StoredSpan,
    StoredTrace,
    StoredTraceRevision,
)


class EvidenceRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def trace(self, project_id: str, trace_id: str) -> IngestTrace | None:
        row = self.session.get(StoredTrace, (project_id, trace_id))
        return IngestTrace.model_validate(row.metadata_json) if row else None

    def span(self, project_id: str, trace_id: str, span_id: str) -> IngestSpan | None:
        row = self.session.get(StoredSpan, (project_id, trace_id, span_id))
        return IngestSpan.model_validate(row.metadata_json) if row else None

    def save_revision(
        self, project_id: str, trace: IngestTrace, environment_id: str | None = None
    ) -> None:
        data = trace.model_dump(mode="json")
        existing = self.session.get(StoredTrace, (project_id, trace.id))
        if existing:
            existing.metadata_json = data
        else:
            self.session.add(
                StoredTrace(
                    project_id=project_id,
                    id=trace.id,
                    metadata_json=data,
                    environment_id=environment_id,
                )
            )
            self.session.flush()
        self.session.add(
            StoredTraceRevision(
                project_id=project_id,
                trace_id=trace.id,
                revision=trace.revision,
                metadata_json=data,
            )
        )

    def add_span(self, project_id: str, span: IngestSpan) -> None:
        self.session.add(
            StoredSpan(
                project_id=project_id,
                trace_id=span.trace_id,
                id=span.id,
                metadata_json=span.model_dump(mode="json"),
            )
        )

    def traces(
        self,
        project_id: str,
        limit: int,
        after: str | None,
        environment_id: str | None = None,
        unscoped: bool = False,
        session_id: str | None = None,
        id_prefix: str | None = None,
        outcome: str | None = None,
    ) -> list[TraceSummary]:
        query = select(StoredTrace).where(StoredTrace.project_id == project_id)
        if unscoped:
            query = query.where(StoredTrace.environment_id.is_(None))
        elif environment_id is not None:
            query = query.where(StoredTrace.environment_id == environment_id)
        if session_id is not None:
            query = query.where(StoredTrace.metadata_json["session_id"].as_string() == session_id)
        if id_prefix:
            query = query.where(StoredTrace.id.startswith(id_prefix, autoescape=True))
        if outcome:
            query = query.where(StoredTrace.metadata_json["outcome"].as_string() == outcome)
        if after:
            query = query.where(StoredTrace.id > after)
        return [
            TraceSummary.model_validate(
                {k: v for k, v in row.metadata_json.items() if k != "content"}
            )
            for row in self.session.scalars(query.order_by(StoredTrace.id).limit(limit))
        ]

    def sessions(
        self,
        project_id: str,
        limit: int,
        after: str | None,
        environment_id: str | None,
        unscoped: bool,
    ) -> list[str]:
        session_id = StoredTrace.metadata_json["session_id"].as_string()
        query = select(session_id).where(
            StoredTrace.project_id == project_id, session_id.is_not(None)
        )
        if unscoped:
            query = query.where(StoredTrace.environment_id.is_(None))
        else:
            query = query.where(StoredTrace.environment_id == environment_id)
        if after:
            query = query.where(session_id > after)
        return list(self.session.scalars(query.distinct().order_by(session_id).limit(limit)))

    def spans(
        self, project_id: str, trace_id: str, limit: int, after: str | None
    ) -> list[SpanSummary]:
        query = select(StoredSpan).where(
            StoredSpan.project_id == project_id, StoredSpan.trace_id == trace_id
        )
        if after:
            query = query.where(StoredSpan.id > after)
        return self._span_summaries(query.order_by(StoredSpan.id).limit(limit))

    def capture_spans(self, project_id: str, trace_id: str, ids: list[str]) -> list[SpanSummary]:
        query = select(StoredSpan).where(
            StoredSpan.project_id == project_id,
            StoredSpan.trace_id == trace_id,
            StoredSpan.id.in_(ids),
        )
        return self._span_summaries(query.order_by(StoredSpan.id))

    def _span_summaries(self, query: Select[StoredSpan]) -> list[SpanSummary]:
        return [
            SpanSummary.model_validate(
                {k: v for k, v in row.metadata_json.items() if k != "content"}
            )
            for row in self.session.scalars(query)
        ]

    def trace_revision(self, project_id: str, trace_id: str, revision: int) -> IngestTrace | None:
        if not 1 <= revision <= MAX_TRACE_REVISION:
            return None
        row = self.session.get(StoredTraceRevision, (project_id, trace_id, revision))
        return IngestTrace.model_validate(row.metadata_json) if row else None

    def span_version(
        self, project_id: str, trace_id: str, span_id: str, version: str
    ) -> IngestSpan | None:
        return self.span(project_id, trace_id, span_id) if version == "1" else None

    def add_snapshot(self, snapshot: EvaluationSnapshot) -> None:
        self.session.add(
            StoredEvaluationSnapshot(
                project_id=snapshot.project_id,
                id=snapshot.id,
                snapshot_json=snapshot.model_dump(mode="json"),
            )
        )

    def snapshot(self, project_id: str, snapshot_id: str) -> EvaluationSnapshot | None:
        row = self.session.get(StoredEvaluationSnapshot, (project_id, snapshot_id))
        return EvaluationSnapshot.model_validate(row.snapshot_json) if row else None

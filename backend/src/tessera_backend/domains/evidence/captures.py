"""Explicit immutable selections of current explorer evidence."""

import uuid

from pydantic import BaseModel
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.evidence.errors import EvidenceNotFound, InvalidEvidenceLimit
from tessera_backend.domains.evidence.ingestion_contract import IngestSpan, IngestTrace
from tessera_backend.domains.evidence.models import StoredExplorerCapture, StoredTrace
from tessera_backend.domains.evidence.repository import EvidenceRepository
from tessera_backend.domains.identity.projects import lock_project_for_write, require_project_access


class CreateCapture(BaseModel):
    environment_id: str


class ExplorerCapture(BaseModel):
    id: str
    trace: IngestTrace
    spans: list[IngestSpan]


def _resolve(session: Session, capture: StoredExplorerCapture) -> ExplorerCapture:
    repo = EvidenceRepository(session)
    trace = repo.trace_revision(capture.project_id, capture.trace_id, capture.trace_revision)
    spans = [
        repo.span_version(capture.project_id, capture.trace_id, span_id, "1")
        for span_id in capture.span_ids
    ]
    if trace is None or any(span is None for span in spans):
        raise EvidenceNotFound("Capture evidence unavailable")
    return ExplorerCapture(
        id=capture.id, trace=trace, spans=[span for span in spans if span is not None]
    )


class CaptureService:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def create(self, actor: str, project: str, trace_id: str, environment: str) -> ExplorerCapture:
        with Session(self.engine) as session, session.begin():
            require_project_access(session, actor, project)
            if not lock_project_for_write(session, project):
                raise EvidenceNotFound("Trace not found")
            stored = session.get(StoredTrace, (project, trace_id))
            if stored is None or stored.environment_id != environment:
                raise EvidenceNotFound("Trace not found")
            repo = EvidenceRepository(session)
            trace = repo.trace(project, trace_id)
            if trace is None:
                raise EvidenceNotFound("Trace not found")
            spans = repo.spans(project, trace_id, 1001, None)
            if len(spans) > 1000:
                raise InvalidEvidenceLimit("Capture exceeds 1000 spans")
            capture = StoredExplorerCapture(
                project_id=project,
                id=str(uuid.uuid4()),
                trace_id=trace_id,
                environment_id=environment,
                trace_revision=trace.revision,
                span_ids=[span.id for span in spans],
            )
            session.add(capture)
            return _resolve(session, capture)

    def read(
        self, actor: str, project: str, trace_id: str, capture_id: str, environment: str
    ) -> ExplorerCapture:
        with Session(self.engine) as session:
            require_project_access(session, actor, project)
            capture = session.get(StoredExplorerCapture, (project, capture_id))
            trace = session.get(StoredTrace, (project, trace_id))
            if (
                capture is None
                or capture.trace_id != trace_id
                or capture.environment_id != environment
                or trace is None
                or trace.environment_id != environment
            ):
                raise EvidenceNotFound("Capture not found")
            return _resolve(session, capture)

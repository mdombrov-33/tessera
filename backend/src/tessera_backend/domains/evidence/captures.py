"""Explicit immutable selections of current explorer evidence."""

import uuid
from typing import Self

from pydantic import BaseModel, model_validator
from sqlalchemy import insert, literal, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.evidence.errors import EvidenceNotFound
from tessera_backend.domains.evidence.ingestion_contract import IngestSpan, IngestTrace
from tessera_backend.domains.evidence.models import (
    StoredExplorerCapture,
    StoredExplorerCaptureSpan,
    StoredSpan,
    StoredTrace,
)
from tessera_backend.domains.evidence.repository import EvidenceRepository
from tessera_backend.domains.evidence.scope import has_evidence_scope
from tessera_backend.domains.identity.projects import lock_project_for_write, require_project_access


class CreateCapture(BaseModel):
    environment_id: str | None = None
    unscoped: bool = False

    @model_validator(mode="after")
    def check_scope(self) -> Self:
        if not has_evidence_scope(self.environment_id, self.unscoped):
            raise ValueError("Choose one evidence scope")
        return self


class ExplorerCapture(BaseModel):
    id: str
    trace: IngestTrace
    spans: list[IngestSpan]
    selected_span: IngestSpan | None = None


def create_locked_capture(
    session: Session, project: str, trace_id: str, environment: str | None
) -> str:
    """Capture evidence inside the caller's authorized, project-locked transaction.

    The caller must hold the project write lock until the transaction ends. This
    lets another domain commit its own selection and its evidence atomically.
    """
    stored = session.get(StoredTrace, (project, trace_id))
    if stored is None or stored.environment_id != environment:
        raise EvidenceNotFound("Trace not found")
    trace = EvidenceRepository(session).trace(project, trace_id)
    if trace is None:
        raise EvidenceNotFound("Trace not found")
    capture = StoredExplorerCapture(
        project_id=project,
        id=str(uuid.uuid4()),
        trace_id=trace_id,
        environment_id=environment,
        trace_revision=trace.revision,
        span_ids=[],
    )
    session.add(capture)
    session.flush()
    session.execute(
        insert(StoredExplorerCaptureSpan).from_select(
            ["project_id", "capture_id", "span_id"],
            select(StoredSpan.project_id, literal(capture.id), StoredSpan.id).where(
                StoredSpan.project_id == project, StoredSpan.trace_id == trace_id
            ),
        )
    )
    return capture.id


def _resolve(
    session: Session,
    capture: StoredExplorerCapture,
    after: str | None = None,
    selected: str | None = None,
) -> ExplorerCapture:
    repo = EvidenceRepository(session)
    trace = repo.trace_revision(capture.project_id, capture.trace_id, capture.trace_revision)
    query = select(StoredExplorerCaptureSpan.span_id).where(
        StoredExplorerCaptureSpan.project_id == capture.project_id,
        StoredExplorerCaptureSpan.capture_id == capture.id,
    )
    if after:
        query = query.where(StoredExplorerCaptureSpan.span_id > after)
    ids = list(session.scalars(query.order_by(StoredExplorerCaptureSpan.span_id).limit(50)))
    spans = [
        repo.span_version(capture.project_id, capture.trace_id, span_id, "1") for span_id in ids
    ]
    selected_span = None
    if selected and session.get(
        StoredExplorerCaptureSpan, (capture.project_id, capture.id, selected)
    ):
        selected_span = repo.span_version(capture.project_id, capture.trace_id, selected, "1")
        if selected_span is None:
            raise EvidenceNotFound("Capture evidence unavailable")
    if trace is None or any(span is None for span in spans):
        raise EvidenceNotFound("Capture evidence unavailable")
    return ExplorerCapture(
        id=capture.id,
        trace=trace,
        spans=[span for span in spans if span is not None],
        selected_span=selected_span,
    )


class CaptureService:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def create(
        self, actor: str, project: str, trace_id: str, environment: str | None
    ) -> ExplorerCapture:
        with Session(self.engine) as session, session.begin():
            require_project_access(session, actor, project)
            if not lock_project_for_write(session, project):
                raise EvidenceNotFound("Trace not found")
            capture_id = create_locked_capture(session, project, trace_id, environment)
            capture = session.get(StoredExplorerCapture, (project, capture_id))
            assert capture is not None
            return _resolve(session, capture)

    def read(
        self,
        actor: str,
        project: str,
        trace_id: str,
        capture_id: str,
        environment: str | None,
        after: str | None = None,
        selected: str | None = None,
    ) -> ExplorerCapture:
        with Session(self.engine) as session:
            require_project_access(session, actor, project)
            return read_capture(
                session, project, trace_id, capture_id, environment, after, selected
            )


def read_capture(
    session: Session,
    project: str,
    trace_id: str,
    capture_id: str,
    environment: str | None,
    after: str | None = None,
    selected: str | None = None,
) -> ExplorerCapture:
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
    return _resolve(session, capture, after, selected)

"""Native evidence ingestion and authorized metadata retrieval."""

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.evidence.errors import (
    EvidenceConflict,
    EvidenceNotFound,
    InvalidEvidenceLimit,
)
from tessera_backend.domains.evidence.ingestion_contract import (
    IngestBatch,
    IngestSpan,
    IngestTrace,
    SpanSummary,
    TraceSummary,
)
from tessera_backend.domains.evidence.models import StoredTrace
from tessera_backend.domains.evidence.repository import EvidenceRepository
from tessera_backend.domains.evidence.trace_revisions import should_store_trace_revision
from tessera_backend.domains.identity.credentials import authorize_ingestion
from tessera_backend.domains.identity.projects import (
    content_enabled,
    require_project_access,
    set_content_capture,
)


class EvidenceService:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def configure_content(self, actor: str, project: str, environment: str, enabled: bool) -> None:
        with Session(self._engine) as session, session.begin():
            set_content_capture(session, actor, project, environment, enabled)

    def ingest(self, project_id: str, token: str, batch: IngestBatch) -> None:
        with Session(self._engine) as session, session.begin():
            environment_id = authorize_ingestion(session, project_id, token)
            if (
                any(trace.content is not None for trace in batch.traces)
                or any(span.content is not None for span in batch.spans)
            ) and not content_enabled(session, project_id, environment_id):
                raise EvidenceConflict("Content capture is disabled for this environment")
            repo = EvidenceRepository(session)
            for trace in batch.traces:
                stored = session.get(StoredTrace, (project_id, trace.id))
                if stored is not None and stored.environment_id != environment_id:
                    raise EvidenceConflict("conflicting environment")
                if should_store_trace_revision(repo.trace(project_id, trace.id), trace):
                    repo.save_revision(project_id, trace, environment_id)
            session.flush()
            for span in batch.spans:
                stored = session.get(StoredTrace, (project_id, span.trace_id))
                if stored is not None and stored.environment_id != environment_id:
                    raise EvidenceConflict("conflicting environment")
                if repo.trace(project_id, span.trace_id) is None:
                    raise EvidenceConflict("trace does not exist")
                existing = repo.span(project_id, span.trace_id, span.id)
                if existing is not None and existing.model_dump(mode="json") != span.model_dump(
                    mode="json"
                ):
                    raise EvidenceConflict("conflicting record")
                if existing is None:
                    repo.add_span(project_id, span)

    def read(
        self,
        actor_id: str,
        project_id: str,
        limit: int,
        after: str | None,
        environment_id: str | None = None,
        unscoped: bool = False,
        session_id: str | None = None,
        id_prefix: str | None = None,
        outcome: str | None = None,
    ) -> list[TraceSummary]:
        with Session(self._engine) as session:
            require_project_access(session, actor_id, project_id)
            if not 1 <= limit <= 100:
                raise InvalidEvidenceLimit("Invalid limit")
            return EvidenceRepository(session).traces(
                project_id, limit, after, environment_id, unscoped, session_id, id_prefix, outcome
            )

    def sessions(
        self,
        actor_id: str,
        project_id: str,
        limit: int,
        after: str | None,
        environment_id: str | None,
        unscoped: bool,
    ) -> list[str]:
        with Session(self._engine) as session:
            require_project_access(session, actor_id, project_id)
            if not 1 <= limit <= 100:
                raise InvalidEvidenceLimit("Invalid limit")
            return EvidenceRepository(session).sessions(
                project_id, limit, after, environment_id, unscoped
            )

    def spans(
        self,
        actor_id: str,
        project_id: str,
        trace_id: str,
        limit: int,
        after: str | None,
        environment_id: str | None = None,
        unscoped: bool = False,
    ) -> list[SpanSummary]:
        with Session(self._engine) as session:
            require_project_access(session, actor_id, project_id)
            self._require_environment(session, project_id, trace_id, environment_id, unscoped)
            if not 1 <= limit <= 100:
                raise InvalidEvidenceLimit("Invalid limit")
            return EvidenceRepository(session).spans(project_id, trace_id, limit, after)

    def current_trace(
        self,
        actor_id: str,
        project_id: str,
        trace_id: str,
        environment_id: str | None = None,
        unscoped: bool = False,
    ) -> IngestTrace:
        with Session(self._engine) as session:
            require_project_access(session, actor_id, project_id)
            self._require_environment(session, project_id, trace_id, environment_id, unscoped)
            result = EvidenceRepository(session).trace(project_id, trace_id)
            if result is None:
                raise EvidenceNotFound("Trace not found")
            return result

    def current_span(
        self,
        actor_id: str,
        project_id: str,
        trace_id: str,
        span_id: str,
        environment_id: str | None = None,
        unscoped: bool = False,
    ) -> IngestSpan:
        with Session(self._engine) as session:
            require_project_access(session, actor_id, project_id)
            self._require_environment(session, project_id, trace_id, environment_id, unscoped)
            result = EvidenceRepository(session).span(project_id, trace_id, span_id)
            if result is None:
                raise EvidenceNotFound("Span not found")
            return result

    def trace_revision(
        self,
        actor_id: str,
        project_id: str,
        trace_id: str,
        revision: int,
        environment_id: str | None = None,
        unscoped: bool = False,
    ) -> IngestTrace:
        with Session(self._engine) as session:
            require_project_access(session, actor_id, project_id)
            self._require_environment(session, project_id, trace_id, environment_id, unscoped)
            result = EvidenceRepository(session).trace_revision(project_id, trace_id, revision)
            if result is None:
                raise EvidenceNotFound("Trace revision not found")
            return result

    @staticmethod
    def _require_environment(
        session: Session,
        project_id: str,
        trace_id: str,
        environment_id: str | None,
        unscoped: bool = False,
    ) -> None:
        if environment_id is not None or unscoped:
            trace = session.get(StoredTrace, (project_id, trace_id))
            if trace is None or trace.environment_id != environment_id:
                raise EvidenceNotFound("Trace not found")

    def span_version(
        self,
        actor_id: str,
        project_id: str,
        trace_id: str,
        span_id: str,
        version: str,
        environment_id: str | None = None,
        unscoped: bool = False,
    ) -> IngestSpan:
        with Session(self._engine) as session:
            require_project_access(session, actor_id, project_id)
            self._require_environment(session, project_id, trace_id, environment_id, unscoped)
            result = EvidenceRepository(session).span_version(
                project_id, trace_id, span_id, version
            )
            if result is None:
                raise EvidenceNotFound("Span version not found")
            return result

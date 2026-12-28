"""Transactional ingestion and authorized inspection of OTLP metadata."""

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.evidence.ingestion_contract import IngestTrace
from tessera_backend.domains.evidence.models import StoredOtlpProvenance, StoredTrace
from tessera_backend.domains.evidence.otlp_mapping import MAPPING_VERSION, NormalizedSpan
from tessera_backend.domains.evidence.repository import EvidenceRepository
from tessera_backend.domains.identity.credentials import authorize_ingestion
from tessera_backend.domains.identity.projects import require_project_access


class OtlpService:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def ingest(self, project_id: str, token: str, spans: list[NormalizedSpan]) -> int:
        rejected = 0
        with Session(self._engine) as session, session.begin():
            environment_id = authorize_ingestion(session, project_id, token)
            repo = EvidenceRepository(session)
            for item in spans:
                span = item.span
                trace = repo.trace(project_id, span.trace_id)
                stored = session.get(StoredTrace, (project_id, span.trace_id))
                if stored is not None and stored.environment_id != environment_id:
                    rejected += 1
                    continue
                if trace is not None:
                    known_source = session.scalar(
                        select(StoredOtlpProvenance.span_id)
                        .where(
                            StoredOtlpProvenance.project_id == project_id,
                            StoredOtlpProvenance.trace_id == span.trace_id,
                        )
                        .limit(1)
                    )
                    if known_source is None:
                        rejected += 1
                        continue
                existing = repo.span(project_id, span.trace_id, span.id)
                provenance = session.get(StoredOtlpProvenance, (project_id, span.trace_id, span.id))
                diagnostics = {
                    "kind": item.kind,
                    "status": item.status,
                    "excluded_categories": list(item.excluded_categories),
                }
                if existing is not None:
                    if (
                        provenance is None
                        or provenance.mapping_version != MAPPING_VERSION
                        or provenance.diagnostics_json != diagnostics
                        or existing != span
                    ):
                        rejected += 1
                    continue
                if trace is None:
                    repo.save_revision(project_id, IngestTrace(id=span.trace_id), environment_id)
                repo.add_span(project_id, span)
                session.flush()
                session.add(
                    StoredOtlpProvenance(
                        project_id=project_id,
                        trace_id=span.trace_id,
                        span_id=span.id,
                        mapping_version=MAPPING_VERSION,
                        diagnostics_json=diagnostics,
                    )
                )
                session.flush()
        return rejected

    def diagnostics(
        self,
        actor_id: str,
        project_id: str,
        trace_id: str,
        span_id: str,
        environment_id: str | None = None,
        unscoped: bool = False,
    ) -> dict[str, object] | None:
        with Session(self._engine) as session:
            require_project_access(session, actor_id, project_id)
            if environment_id is not None or unscoped:
                from tessera_backend.domains.evidence.models import StoredTrace

                trace = session.get(StoredTrace, (project_id, trace_id))
                if trace is None or trace.environment_id != environment_id:
                    return None
            row = session.get(StoredOtlpProvenance, (project_id, trace_id, span_id))
            if row is None:
                return None
            span = EvidenceRepository(session).span(project_id, trace_id, span_id)
            observed = [span.semantic_type] if span and span.semantic_type else []
            status = row.diagnostics_json.get("status")
            return {
                "mapping_version": row.mapping_version,
                "status_name": {0: "unset", 1: "ok", 2: "error"}.get(status, "unknown")
                if isinstance(status, int)
                else "unknown",
                "observed_capabilities": observed,
                "unobserved_capabilities": [
                    capability
                    for capability in ("generation", "tool", "retrieval")
                    if capability not in observed
                ],
                **row.diagnostics_json,
            }

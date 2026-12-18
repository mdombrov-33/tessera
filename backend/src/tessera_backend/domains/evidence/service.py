"""Persistence and credential operations for native evidence ingestion."""

import hashlib
import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.evidence.ingestion_contract import IngestBatch, IngestTrace
from tessera_backend.domains.evidence.models import (
    IngestionCredential,
    StoredSpan,
    StoredTrace,
    StoredTraceRevision,
)
from tessera_backend.domains.evidence.trace_revisions import should_store_trace_revision
from tessera_backend.domains.identity.projects import lock_project_for_write, owns_project


class EvidenceService:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def create_credential(self, actor_id: str, project_id: str) -> tuple[str, str]:
        token = secrets.token_urlsafe(32)
        credential_id = str(uuid.uuid4())
        with Session(self.engine) as session, session.begin():
            if not owns_project(session, actor_id, project_id):
                raise PermissionError("project not found")
            session.add(
                IngestionCredential(
                    id=credential_id,
                    project_id=project_id,
                    token_hash=hashlib.sha256(token.encode()).hexdigest(),
                )
            )
        return credential_id, token

    def revoke_credential(self, actor_id: str, project_id: str, credential_id: str) -> None:
        with Session(self.engine) as session, session.begin():
            if not owns_project(session, actor_id, project_id):
                raise PermissionError("project not found")
            lock_project_for_write(session, project_id)
            credential = session.get(IngestionCredential, credential_id)
            if not credential or credential.project_id != project_id:
                raise LookupError("credential not found")
            session.delete(credential)

    def ingest(self, project_id: str, token: str, batch: IngestBatch) -> None:
        if not token or len(token) > 256:
            raise PermissionError("invalid credential")
        digest = hashlib.sha256(token.encode()).hexdigest()
        with Session(self.engine) as session, session.begin():
            # Serialize project writes so concurrent retries and conflicts are deterministic.
            project_exists = lock_project_for_write(session, project_id)
            credential = session.scalar(
                select(IngestionCredential).where(
                    IngestionCredential.project_id == project_id,
                    IngestionCredential.token_hash == digest,
                )
            )
            if not project_exists or credential is None:
                raise PermissionError("invalid credential")
            for trace in batch.traces:
                existing = session.get(StoredTrace, (project_id, trace.id))
                previous = IngestTrace.model_validate(existing.metadata_json) if existing else None
                if not should_store_trace_revision(previous, trace):
                    continue
                data = trace.model_dump(mode="json")
                if existing:
                    existing.metadata_json = data
                else:
                    session.add(StoredTrace(project_id=project_id, id=trace.id, metadata_json=data))
                    session.flush()
                session.add(
                    StoredTraceRevision(
                        project_id=project_id,
                        trace_id=trace.id,
                        revision=trace.revision,
                        metadata_json=data,
                    )
                )
            session.flush()
            for span in batch.spans:
                if session.get(StoredTrace, (project_id, span.trace_id)) is None:
                    raise ValueError("trace does not exist")
                data = span.model_dump(mode="json")
                existing_span = session.get(StoredSpan, (project_id, span.trace_id, span.id))
                if existing_span and existing_span.metadata_json != data:
                    raise ValueError("conflicting record")
                if not existing_span:
                    session.add(
                        StoredSpan(
                            project_id=project_id,
                            trace_id=span.trace_id,
                            id=span.id,
                            metadata_json=data,
                        )
                    )

    def read(self, project_id: str, limit: int, after: str | None) -> list[dict[str, object]]:
        with Session(self.engine) as session:
            query = select(StoredTrace).where(StoredTrace.project_id == project_id)
            if after:
                query = query.where(StoredTrace.id > after)
            traces = session.scalars(query.order_by(StoredTrace.id).limit(limit)).all()
            return [
                IngestTrace.model_validate(trace.metadata_json).model_dump(mode="json")
                for trace in traces
            ]

    def spans(
        self, project_id: str, trace_id: str, limit: int, after: str | None
    ) -> list[dict[str, object]]:
        with Session(self.engine) as session:
            query = select(StoredSpan).where(
                StoredSpan.project_id == project_id, StoredSpan.trace_id == trace_id
            )
            if after:
                query = query.where(StoredSpan.id > after)
            return [
                span.metadata_json
                for span in session.scalars(query.order_by(StoredSpan.id).limit(limit)).all()
            ]

    def trace_revision(
        self, project_id: str, trace_id: str, revision: int
    ) -> dict[str, object] | None:
        if not 1 <= revision <= 2147483647:
            return None
        with Session(self.engine) as session:
            stored = session.get(StoredTraceRevision, (project_id, trace_id, revision))
            return (
                IngestTrace.model_validate(stored.metadata_json).model_dump(mode="json")
                if stored
                else None
            )

    def span_version(
        self, project_id: str, trace_id: str, span_id: str, version: str
    ) -> dict[str, object] | None:
        if version != "1":
            return None
        with Session(self.engine) as session:
            stored = session.get(StoredSpan, (project_id, trace_id, span_id))
            return stored.metadata_json if stored else None

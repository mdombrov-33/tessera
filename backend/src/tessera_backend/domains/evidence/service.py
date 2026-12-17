"""Persistence and credential operations for native evidence ingestion."""

import hashlib
import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.evidence.ingestion_contract import IngestBatch, IngestTrace
from tessera_backend.domains.evidence.models import IngestionCredential, StoredSpan, StoredTrace
from tessera_backend.domains.identity.models import Project, Workspace


class EvidenceService:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def create_credential(self, actor_id: str, project_id: str) -> tuple[str, str]:
        token = secrets.token_urlsafe(32)
        credential_id = str(uuid.uuid4())
        with Session(self.engine) as session, session.begin():
            self._require_owner(session, actor_id, project_id)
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
            self._require_owner(session, actor_id, project_id)
            session.scalar(select(Project).where(Project.id == project_id).with_for_update())
            credential = session.get(IngestionCredential, credential_id)
            if not credential or credential.project_id != project_id:
                raise LookupError("credential not found")
            session.delete(credential)

    @staticmethod
    def _require_owner(session: Session, actor_id: str, project_id: str) -> None:
        project = session.get(Project, project_id)
        workspace = session.get(Workspace, project.workspace_id) if project else None
        if workspace is None or workspace.owner_id != actor_id:
            raise PermissionError("project not found")

    def ingest(self, project_id: str, token: str, batch: IngestBatch) -> None:
        if not token or len(token) > 256:
            raise PermissionError("invalid credential")
        digest = hashlib.sha256(token.encode()).hexdigest()
        with Session(self.engine) as session, session.begin():
            # Serialize project writes so concurrent retries and conflicts are deterministic.
            project = session.scalar(
                select(Project).where(Project.id == project_id).with_for_update()
            )
            credential = session.scalar(
                select(IngestionCredential).where(
                    IngestionCredential.project_id == project_id,
                    IngestionCredential.token_hash == digest,
                )
            )
            if project is None or credential is None:
                raise PermissionError("invalid credential")
            for trace in batch.traces:
                data = trace.model_dump(mode="json")
                existing = session.get(StoredTrace, (project_id, trace.id))
                if existing:
                    previous = IngestTrace.model_validate(existing.metadata_json)
                    if trace == previous:
                        continue
                    if not _valid_trace_update(previous, trace):
                        raise ValueError("conflicting record")
                    existing.metadata_json = data
                else:
                    if trace.revision != 1:
                        raise ValueError("conflicting record")
                    session.add(StoredTrace(project_id=project_id, id=trace.id, metadata_json=data))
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


def _valid_trace_update(previous: IngestTrace, incoming: IngestTrace) -> bool:
    if incoming.revision != previous.revision + 1:
        return False
    if previous.outcome in {"succeeded", "failed", "cancelled"}:
        return False
    if previous.outcome == "running" and incoming.outcome == "unknown":
        return False
    if previous.started_at is not None and incoming.started_at != previous.started_at:
        return False
    if previous.ended_at is not None and incoming.ended_at != previous.ended_at:
        return False
    return incoming.model_dump(exclude={"revision"}) != previous.model_dump(exclude={"revision"})

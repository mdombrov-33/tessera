"""Explicit, project-scoped selections of retained evidence."""

import uuid

from pydantic import Field
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.evidence.contracts import (
    Availability,
    Contract,
    EvaluationSnapshot,
    EvidenceVersion,
    Reference,
)
from tessera_backend.domains.evidence.models import (
    StoredEvaluationSnapshot,
    StoredSpan,
    StoredTrace,
    StoredTraceRevision,
)
from tessera_backend.domains.identity.projects import lock_project_for_write


class SnapshotSelection(Contract):
    target: Reference
    version_id: str = Field(min_length=1, max_length=255)


class CreateSnapshot(Contract):
    target: Reference
    evidence: tuple[SnapshotSelection, ...] = Field(min_length=1, max_length=100)


class SnapshotService:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def create(self, project_id: str, selection: CreateSnapshot) -> EvaluationSnapshot:
        with Session(self.engine) as session, session.begin():
            if not lock_project_for_write(session, project_id):
                raise ValueError("Invalid selection")
            target = selection.target
            if target.project_id != project_id or target.kind not in ("trace", "span"):
                raise ValueError("Invalid selection")
            trace_id = target.id if target.kind == "trace" else target.trace_id
            if trace_id is None or session.get(StoredTrace, (project_id, trace_id)) is None:
                raise ValueError("Invalid selection")
            if (
                target.kind == "span"
                and session.get(StoredSpan, (project_id, trace_id, target.id)) is None
            ):
                raise ValueError("Invalid selection")
            versions: list[EvidenceVersion] = []
            seen: set[tuple[str, str]] = set()
            for item in selection.evidence:
                ref = item.target
                key = (ref.kind, ref.id)
                if ref.project_id != project_id or key in seen:
                    raise ValueError("Invalid selection")
                seen.add(key)
                if ref.kind == "trace" and ref.id == trace_id:
                    try:
                        revision = int(item.version_id)
                    except ValueError as exc:
                        raise ValueError("Invalid selection") from exc
                    valid = (
                        1 <= revision <= 2147483647
                        and str(revision) == item.version_id
                        and session.get(StoredTraceRevision, (project_id, trace_id, revision))
                        is not None
                    )
                elif ref.kind == "span" and ref.trace_id == trace_id:
                    valid = (
                        item.version_id == "1"
                        and session.get(StoredSpan, (project_id, trace_id, ref.id)) is not None
                    )
                else:
                    valid = False
                if not valid:
                    raise ValueError("Invalid selection")
                versions.append(
                    EvidenceVersion(
                        target=ref,
                        version_id=item.version_id,
                        availability=Availability(state="available"),
                    )
                )
            snapshot = EvaluationSnapshot(
                schema_version=1,
                project_id=project_id,
                id=str(uuid.uuid4()),
                target=target,
                evidence=tuple(versions),
            )
            session.add(
                StoredEvaluationSnapshot(
                    project_id=project_id,
                    id=snapshot.id,
                    snapshot_json=snapshot.model_dump(mode="json"),
                )
            )
            return snapshot

    def read(self, project_id: str, snapshot_id: str) -> EvaluationSnapshot | None:
        with Session(self.engine) as session:
            stored = session.get(StoredEvaluationSnapshot, (project_id, snapshot_id))
            return EvaluationSnapshot.model_validate(stored.snapshot_json) if stored else None

"""Create immutable, explicit selections of retained evidence."""

import uuid

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.evidence.contracts import (
    Availability,
    EvaluationSnapshot,
    EvidenceVersion,
)
from tessera_backend.domains.evidence.errors import EvidenceNotFound, InvalidSnapshotSelection
from tessera_backend.domains.evidence.repository import EvidenceRepository
from tessera_backend.domains.evidence.snapshot_contract import CreateSnapshot
from tessera_backend.domains.identity.projects import lock_project_for_write, require_project_access


class SnapshotService:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def create(
        self, actor_id: str, project_id: str, selection: CreateSnapshot
    ) -> EvaluationSnapshot:
        with Session(self._engine) as session, session.begin():
            require_project_access(session, actor_id, project_id)
            if not lock_project_for_write(session, project_id):
                raise InvalidSnapshotSelection("Invalid selection")
            repo = EvidenceRepository(session)
            target = selection.target
            if target.project_id != project_id or target.kind not in ("trace", "span"):
                raise InvalidSnapshotSelection("Invalid selection")
            trace_id = target.id if target.kind == "trace" else target.trace_id
            if trace_id is None or "\x00" in trace_id or repo.trace(project_id, trace_id) is None:
                raise InvalidSnapshotSelection("Invalid selection")
            if target.kind == "span" and (
                "\x00" in target.id or repo.span(project_id, trace_id, target.id) is None
            ):
                raise InvalidSnapshotSelection("Invalid selection")
            versions: list[EvidenceVersion] = []
            seen: set[tuple[str, str]] = set()
            for item in selection.evidence:
                ref = item.target
                key = (ref.kind, ref.id)
                if ref.project_id != project_id or key in seen:
                    raise InvalidSnapshotSelection("Invalid selection")
                seen.add(key)
                if ref.kind == "trace" and ref.id == trace_id:
                    try:
                        revision = int(item.version_id)
                    except ValueError as exc:
                        raise InvalidSnapshotSelection("Invalid selection") from exc
                    valid = (
                        str(revision) == item.version_id
                        and repo.trace_revision(project_id, trace_id, revision) is not None
                    )
                elif ref.kind == "span" and ref.trace_id == trace_id and "\x00" not in ref.id:
                    valid = (
                        repo.span_version(project_id, trace_id, ref.id, item.version_id) is not None
                    )
                else:
                    valid = False
                if not valid:
                    raise InvalidSnapshotSelection("Invalid selection")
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
            repo.add_snapshot(snapshot)
            return snapshot

    def read(self, actor_id: str, project_id: str, snapshot_id: str) -> EvaluationSnapshot:
        with Session(self._engine) as session:
            require_project_access(session, actor_id, project_id)
            result = EvidenceRepository(session).snapshot(project_id, snapshot_id)
            if result is None:
                raise EvidenceNotFound("Snapshot not found")
            return result

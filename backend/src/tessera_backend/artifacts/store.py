"""Internal artifact operations; callers must supply a server-side authorizer."""

import hashlib
import os
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.artifacts.models import Artifact


@dataclass(frozen=True)
class ConsistencyReport:
    missing_content: frozenset[str]
    unreferenced_content: frozenset[str]


class ArtifactCommitUncertain(RuntimeError):
    def __init__(self, artifact_id: str):
        super().__init__("artifact commit outcome is uncertain; inspect before retrying")
        self.artifact_id = artifact_id


class ArtifactStore:
    def __init__(self, engine: Engine, root: Path, authorize: Callable[[str, str], bool]):
        self.engine = engine
        self.root = root
        self.authorize = authorize

    def put(self, scope: str, content: bytes) -> str:
        if not self.authorize(scope, "write"):
            raise PermissionError("artifact access denied")
        artifact_id = str(uuid.uuid4())
        if not self.root.is_dir():
            raise FileNotFoundError("artifact root must be provisioned before use")
        path = self.root / artifact_id
        created = False
        commit_started = False
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as f:
                created = True
                f.write(content)
                f.flush()
                os.fsync(f.fileno())
            directory_fd = os.open(self.root, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
            with Session(self.engine) as session, session.begin():
                session.add(
                    Artifact(
                        id=artifact_id,
                        scope_id=scope,
                        checksum=hashlib.sha256(content).hexdigest(),
                        size=len(content),
                    )
                )
                session.flush()
                commit_started = True
        except BaseException as error:
            # A failed commit can have an unknown outcome; retain the file.
            if created and not commit_started:
                path.unlink(missing_ok=True)
            if commit_started and isinstance(error, Exception):
                raise ArtifactCommitUncertain(artifact_id) from error
            raise
        return artifact_id

    def get(self, scope: str, artifact_id: str) -> bytes:
        if not self.authorize(scope, "read"):
            raise PermissionError("artifact access denied")
        with Session(self.engine) as session:
            artifact = session.scalar(
                select(Artifact).where(Artifact.id == artifact_id, Artifact.scope_id == scope)
            )
            if artifact is None:
                raise FileNotFoundError("artifact not found")
            content = (self.root / artifact.id).read_bytes()
            if (
                len(content) != artifact.size
                or hashlib.sha256(content).hexdigest() != artifact.checksum
            ):
                raise OSError("artifact integrity check failed")
            return content

    def inspect_consistency(self) -> ConsistencyReport:
        """Inspect a quiescent, dedicated store; never delete content automatically."""
        if not self.authorize("*", "reconcile"):
            raise PermissionError("artifact maintenance access denied")
        with Session(self.engine) as session:
            references = set(session.scalars(select(Artifact.id)).all())
        files = {entry.name for entry in self.root.iterdir()} if self.root.exists() else set()
        return ConsistencyReport(
            missing_content=frozenset(references - files),
            unreferenced_content=frozenset(files - references),
        )

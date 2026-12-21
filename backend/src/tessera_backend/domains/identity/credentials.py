"""Project-scoped ingestion credential lifecycle and transactional verification."""

import hashlib
import secrets
import uuid

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.errors import ProjectNotFound
from tessera_backend.domains.identity.errors import CredentialNotFound, InvalidCredential
from tessera_backend.domains.identity.models import Environment
from tessera_backend.domains.identity.repository import CredentialRepository, IdentityRepository


class IngestionCredentialService:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def create(
        self, actor_id: str, project_id: str, environment_id: str | None = None
    ) -> tuple[str, str]:
        token = secrets.token_urlsafe(32)
        credential_id = str(uuid.uuid4())
        with Session(self._engine) as session, session.begin():
            if not IdentityRepository(session).owns_project(actor_id, project_id):
                raise ProjectNotFound("Project not found")
            if environment_id is not None:
                environment = session.get(Environment, environment_id)
                if environment is None or environment.project_id != project_id:
                    raise ProjectNotFound("Environment not found")
            CredentialRepository(session).add(
                credential_id,
                project_id,
                hashlib.sha256(token.encode()).hexdigest(),
                environment_id,
            )
        return credential_id, token

    def revoke(self, actor_id: str, project_id: str, credential_id: str) -> None:
        with Session(self._engine) as session, session.begin():
            identity = IdentityRepository(session)
            if not identity.owns_project(actor_id, project_id):
                raise CredentialNotFound("Credential not found")
            identity.lock_project(project_id)
            if not CredentialRepository(session).delete(project_id, credential_id):
                raise CredentialNotFound("Credential not found")


def authorize_ingestion(session: Session, project_id: str, token: str) -> str | None:
    """Hold the project lock until the caller commits ingestion."""
    if not token or len(token) > 256:
        raise InvalidCredential("Invalid credential")
    if not IdentityRepository(session).lock_project(project_id):
        raise InvalidCredential("Invalid credential")
    credential = CredentialRepository(session).credential(
        project_id, hashlib.sha256(token.encode()).hexdigest()
    )
    if credential is None:
        raise InvalidCredential("Invalid credential")
    return credential.environment_id

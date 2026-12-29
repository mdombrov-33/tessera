"""Project-scoped ingestion credential lifecycle and transactional verification."""

import hashlib
import secrets
import uuid

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.errors import ProjectNotFound
from tessera_backend.domains.identity.contracts import ApplicationConnection
from tessera_backend.domains.identity.errors import (
    CredentialNotFound,
    InvalidAccount,
    InvalidCredential,
)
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

    def connect(self, actor_id: str, data: ApplicationConnection) -> None:
        """Provision once using the client's durable IDs and a one-way token digest."""
        with Session(self._engine) as session, session.begin():
            identity = IdentityRepository(session)
            credentials = CredentialRepository(session)
            identity.lock_provisioning()
            owner = identity.personal_owner()
            if owner is None or owner.actor_id != actor_id:
                raise ProjectNotFound("Project not found")
            project = identity.project(data.project_id)
            if project is None:
                if not data.create_project:
                    raise ProjectNotFound("Project not found")
                identity.add_project(data.project_id, owner.workspace_id, data.project_name)
                identity.add_default_application(data.project_id, str(uuid.uuid4()))
            elif (
                not identity.owns_project(actor_id, data.project_id)
                or project.name != data.project_name
            ):
                raise ProjectNotFound("Project not found")
            identity.lock_project(data.project_id)
            environment = identity.environment(data.environment_id)
            if environment is None:
                if not data.create_environment:
                    raise ProjectNotFound("Environment not found")
                if any(
                    e.name == data.environment_name
                    for p in identity.accessible_projects(actor_id)
                    if p.id == data.project_id
                    for e in p.environments
                ):
                    raise InvalidAccount("Environment name already in use")
                identity.add_environment(
                    data.project_id,
                    data.environment_id,
                    data.environment_name,
                    data.capture_content,
                )
            elif (
                environment.project_id != data.project_id
                or environment.name != data.environment_name
                or (data.capture_content and not environment.capture_content)
            ):
                raise InvalidAccount(
                    "Environment or content policy differs from the requested connection"
                )
            existing = credentials.by_id(data.credential_id)
            if existing is not None:
                if (existing.project_id, existing.environment_id, existing.token_hash) != (
                    data.project_id,
                    data.environment_id,
                    data.token_hash,
                ):
                    raise InvalidAccount("Connection conflict")
                return
            if credentials.exists(data.project_id, data.token_hash):
                raise InvalidAccount("Connection conflict")
            credentials.add(
                data.credential_id, data.project_id, data.token_hash, data.environment_id
            )

    def check(self, project_id: str, environment_id: str, token: str) -> None:
        with Session(self._engine) as session, session.begin():
            if authorize_ingestion(session, project_id, token) != environment_id:
                raise InvalidCredential("Invalid credential")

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

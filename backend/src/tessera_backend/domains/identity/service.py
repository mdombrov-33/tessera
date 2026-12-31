"""Identity provisioning, project scope and membership operations."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.errors import ProjectNotFound
from tessera_backend.domains.identity.contracts import (
    AccessibleProject,
    PersonalOwner,
    ProjectGrant,
)
from tessera_backend.domains.identity.errors import InvalidAccount, InvalidInvitation
from tessera_backend.domains.identity.passwords import (
    hash_password,
    normalize_username,
    validate_credentials,
    verify_password,
)
from tessera_backend.domains.identity.repository import IdentityRepository


class IdentityService:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def personal_owner(self) -> PersonalOwner:
        with Session(self._engine) as session:
            owner = IdentityRepository(session).personal_owner()
            if owner is not None:
                return owner
        with Session(self._engine) as session, session.begin():
            repo = IdentityRepository(session)
            repo.lock_provisioning()
            installation = repo.installation()
            if installation is None:
                actor_id, workspace_id, project_id = (str(uuid.uuid4()) for _ in range(3))
                repo.add_actor(actor_id, "Local owner")
                repo.add_workspace(workspace_id, actor_id, "Personal")
                repo.add_project(project_id, workspace_id, "Default")
                installation = repo.add_installation(actor_id, workspace_id, project_id)
            application = repo.default_application(installation.project_id)
            if application is None:
                application = repo.add_default_application(
                    installation.project_id, str(uuid.uuid4())
                )
            environment = repo.default_environment(installation.project_id)
            if environment is None:
                environment = repo.add_default_environment(
                    installation.project_id, str(uuid.uuid4())
                )
            return PersonalOwner(
                installation.actor_id,
                installation.workspace_id,
                installation.project_id,
                application.id,
                environment.id,
            )

    def bootstrap_shared_owner(self, username: str, password: str) -> None:
        username = normalize_username(username)
        validate_credentials(username, password)
        owner = self.personal_owner()
        password_hash = hash_password(password)
        with Session(self._engine) as session, session.begin():
            repo = IdentityRepository(session)
            repo.lock_provisioning()
            repo.lock_username(username)
            if repo.has_account():
                raise InvalidAccount("shared owner already bootstrapped")
            repo.add_account(username, owner.actor_id, password_hash)

    def has_shared_owner(self) -> bool:
        with Session(self._engine) as session:
            return IdentityRepository(session).has_account()

    def can_access_project(self, actor_id: str, project_id: str) -> bool:
        with Session(self._engine) as session:
            return IdentityRepository(session).can_access_project(actor_id, project_id)

    def can_access_environment(self, actor_id: str, project_id: str, environment_id: str) -> bool:
        with Session(self._engine) as session:
            return IdentityRepository(session).can_access_environment(
                actor_id, project_id, environment_id
            )

    def accessible_projects(self, actor_id: str) -> list[AccessibleProject]:
        with Session(self._engine) as session:
            return IdentityRepository(session).accessible_projects(actor_id)

    def create_project(self, actor_id: str, workspace_id: str, name: str) -> str:
        if not name.strip() or len(name) > 255:
            raise InvalidAccount("invalid project name")
        with Session(self._engine) as session, session.begin():
            repo = IdentityRepository(session)
            if not repo.owns_workspace(actor_id, workspace_id):
                raise ProjectNotFound("Project not found")
            project_id = str(uuid.uuid4())
            repo.add_project(project_id, workspace_id, name.strip())
            return project_id

    def invite(self, actor_id: str, project_id: str) -> str:
        token = secrets.token_urlsafe(32)
        with Session(self._engine) as session, session.begin():
            repo = IdentityRepository(session)
            if not repo.owns_project(actor_id, project_id):
                raise ProjectNotFound("Project not found")
            repo.add_invitation(
                hashlib.sha256(token.encode()).hexdigest(),
                project_id,
                actor_id,
                datetime.now(UTC) + timedelta(hours=24),
            )
        return token

    def accept_invitation(self, token: str, username: str, password: str) -> str:
        username = normalize_username(username)
        try:
            validate_credentials(username, password)
        except InvalidAccount as exc:
            raise InvalidInvitation("Invalid invitation or credentials") from exc
        if len(token) > 256:
            raise InvalidInvitation("Invalid invitation or credentials")
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        password_hash = hash_password(password)
        with Session(self._engine) as session, session.begin():
            repo = IdentityRepository(session)
            # Serialize distinct invitations for the same normalized account, even
            # when no account row exists yet.
            repo.lock_username(username)
            invitation = repo.invitation_for_update(token_hash)
            if not invitation or invitation.expires_at <= datetime.now(UTC):
                raise InvalidInvitation("Invalid invitation or credentials")
            account = repo.account(username, lock=True)
            if account:
                if not verify_password(password, account.password_hash):
                    raise InvalidInvitation("Invalid invitation or credentials")
                actor_id = account.actor_id
            else:
                actor_id = str(uuid.uuid4())
                repo.add_actor(actor_id, username)
                repo.add_account(username, actor_id, password_hash)
            if repo.has_membership(actor_id, invitation.project_id):
                raise InvalidInvitation("Invalid invitation or credentials")
            repo.add_grant(
                str(uuid.uuid4()),
                actor_id,
                invitation.project_id,
                invitation.issued_by,
                datetime.now(UTC),
                "reviewer",
            )
            repo.consume_invitation(invitation)
            return actor_id

    def project_access_history(self, actor_id: str, project_id: str) -> list[ProjectGrant]:
        with Session(self._engine) as session:
            repo = IdentityRepository(session)
            if not repo.owns_project(actor_id, project_id):
                raise ProjectNotFound("Project not found")
            return repo.project_grants(project_id)

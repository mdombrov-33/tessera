import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from pwdlib import PasswordHash
from sqlalchemy import delete, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.identity.models import (
    AccessGrant,
    Account,
    Actor,
    Application,
    Environment,
    Invitation,
    LoginSession,
    LoginThrottle,
    PersonalInstallation,
    Project,
    ProjectMembership,
    Workspace,
)

_passwords = PasswordHash.recommended()
_dummy_hash = _passwords.hash("not an account password")


@dataclass(frozen=True)
class PersonalOwner:
    actor_id: str
    workspace_id: str
    project_id: str
    application_id: str
    environment_id: str


@dataclass(frozen=True)
class ProjectGrant:
    actor_id: str
    granted_by: str | None
    granted_at: datetime | None
    role: str


@dataclass(frozen=True)
class AccessibleEnvironment:
    id: str
    name: str


@dataclass(frozen=True)
class AccessibleProject:
    id: str
    name: str
    environments: list[AccessibleEnvironment]


class IdentityService:
    def __init__(self, engine: Engine):
        self.engine = engine

    def personal_owner(self) -> PersonalOwner:
        with Session(self.engine) as session, session.begin():
            # Serialize first-run provisioning across concurrent server processes.
            session.execute(text("SELECT pg_advisory_xact_lock(74657373657261)"))
            installation = session.get(PersonalInstallation, "default")
            if installation is None:
                actor_id, workspace_id, project_id = (str(uuid.uuid4()) for _ in range(3))
                session.add(Actor(id=actor_id, kind="human", display_name="Local owner"))
                session.flush()
                session.add(Workspace(id=workspace_id, owner_id=actor_id, name="Personal"))
                session.flush()
                session.add(Project(id=project_id, workspace_id=workspace_id, name="Default"))
                session.flush()
                installation = PersonalInstallation(
                    id="default",
                    actor_id=actor_id,
                    workspace_id=workspace_id,
                    project_id=project_id,
                )
                session.add(installation)
                session.flush()
            application = session.scalar(
                select(Application).where(
                    Application.project_id == installation.project_id, Application.name == "Default"
                )
            )
            if application is None:
                application = Application(
                    id=str(uuid.uuid4()), project_id=installation.project_id, name="Default"
                )
                session.add(application)
            environment = session.scalar(
                select(Environment).where(
                    Environment.project_id == installation.project_id, Environment.name == "Default"
                )
            )
            if environment is None:
                environment = Environment(
                    id=str(uuid.uuid4()), project_id=installation.project_id, name="Default"
                )
                session.add(environment)
            return PersonalOwner(
                installation.actor_id,
                installation.workspace_id,
                installation.project_id,
                application.id,
                environment.id,
            )

    def bootstrap_shared_owner(self, username: str, password: str) -> None:
        """Link the personal owner once; invoke only from trusted local bootstrap."""
        username = username.strip().lower()
        if not username or len(username) > 255 or len(password) < 12 or len(password) > 1024:
            raise ValueError("invalid account credentials")
        owner = self.personal_owner()
        password_hash = _passwords.hash(password)
        with Session(self.engine) as session, session.begin():
            session.execute(text("SELECT pg_advisory_xact_lock(74657373657261)"))
            if session.scalar(select(Account.username).limit(1)) is not None:
                raise ValueError("shared owner already bootstrapped")
            session.add(
                Account(username=username, actor_id=owner.actor_id, password_hash=password_hash)
            )

    def reset_local_owner_password(self, username: str, password: str) -> None:
        """Recover an existing local owner from the trusted installation console."""
        if not 12 <= len(password) <= 1024 or "\r" in password or "\n" in password:
            raise ValueError("invalid owner password")
        password_hash = _passwords.hash(password)
        with Session(self.engine) as session, session.begin():
            installation = session.get(PersonalInstallation, "default")
            account = session.scalar(
                select(Account)
                .where(Account.username == username.strip().lower())
                .with_for_update()
            )
            if installation is None or account is None or account.actor_id != installation.actor_id:
                raise ValueError("local owner account does not exist")
            account.password_hash = password_hash
            session.execute(delete(LoginSession).where(LoginSession.actor_id == account.actor_id))

    def authenticate(self, username: str, password: str) -> str | None:
        with Session(self.engine) as session:
            account = session.get(Account, username.strip().lower())
            valid = _passwords.verify(password, account.password_hash if account else _dummy_hash)
            return account.actor_id if account and valid else None

    def can_access_project(self, actor_id: str, project_id: str) -> bool:
        with Session(self.engine) as session:
            project = session.get(Project, project_id)
            if project is None:
                return False
            workspace = session.get(Workspace, project.workspace_id)
            return bool(
                workspace
                and workspace.owner_id == actor_id
                or session.get(ProjectMembership, (actor_id, project_id))
            )

    def accessible_projects(self, actor_id: str) -> list[AccessibleProject]:
        with Session(self.engine) as session:
            membership = select(ProjectMembership.project_id).where(
                ProjectMembership.actor_id == actor_id
            )
            projects = session.scalars(
                select(Project)
                .join(Workspace, Project.workspace_id == Workspace.id)
                .where((Workspace.owner_id == actor_id) | Project.id.in_(membership))
                .order_by(Project.name, Project.id)
            ).all()
            ids = [project.id for project in projects]
            environments = session.scalars(
                select(Environment)
                .where(Environment.project_id.in_(ids))
                .order_by(Environment.name, Environment.id)
            ).all()
            return [
                AccessibleProject(
                    p.id,
                    p.name,
                    [
                        AccessibleEnvironment(e.id, e.name)
                        for e in environments
                        if e.project_id == p.id
                    ],
                )
                for p in projects
            ]

    def create_project(self, actor_id: str, workspace_id: str, name: str) -> str:
        if not name.strip() or len(name) > 255:
            raise ValueError("invalid project name")
        with Session(self.engine) as session, session.begin():
            workspace = session.get(Workspace, workspace_id)
            if workspace is None or workspace.owner_id != actor_id:
                raise PermissionError("project creation denied")
            project_id = str(uuid.uuid4())
            session.add(Project(id=project_id, workspace_id=workspace_id, name=name.strip()))
            return project_id

    def invite(self, actor_id: str, project_id: str) -> str:
        token = secrets.token_urlsafe(32)
        with Session(self.engine) as session, session.begin():
            project = session.get(Project, project_id)
            workspace = session.get(Workspace, project.workspace_id) if project else None
            if not workspace or workspace.owner_id != actor_id:
                raise PermissionError("invitation denied")
            session.add(
                Invitation(
                    token_hash=hashlib.sha256(token.encode()).hexdigest(),
                    project_id=project_id,
                    issued_by=actor_id,
                    expires_at=datetime.now(UTC) + timedelta(hours=24),
                )
            )
        return token

    def accept_invitation(self, token: str, username: str, password: str) -> str:
        username = username.strip().lower()
        if not username or len(username) > 255 or len(password) < 12 or len(password) > 1024:
            raise ValueError("invalid account credentials")
        if len(token) > 256:
            raise ValueError("invalid invitation")
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        password_hash = _passwords.hash(password)
        with Session(self.engine) as session, session.begin():
            invitation = session.scalar(
                select(Invitation).where(Invitation.token_hash == token_hash).with_for_update()
            )
            if not invitation or invitation.expires_at <= datetime.now(UTC):
                raise ValueError("invalid invitation")
            account = session.get(Account, username)
            if account:
                if not _passwords.verify(password, account.password_hash):
                    raise ValueError("invalid invitation or credentials")
                actor_id = account.actor_id
            else:
                actor_id = str(uuid.uuid4())
                session.add(Actor(id=actor_id, kind="human", display_name=username))
                session.flush()
                session.add(
                    Account(username=username, actor_id=actor_id, password_hash=password_hash)
                )
            if session.get(ProjectMembership, (actor_id, invitation.project_id)):
                raise ValueError("project membership already exists")
            session.add(
                ProjectMembership(
                    actor_id=actor_id, project_id=invitation.project_id, role="reviewer"
                )
            )
            session.add(
                AccessGrant(
                    id=str(uuid.uuid4()),
                    actor_id=actor_id,
                    project_id=invitation.project_id,
                    granted_by=invitation.issued_by,
                    granted_at=datetime.now(UTC),
                    role="reviewer",
                )
            )
            session.delete(invitation)
            return actor_id

    def project_access_history(self, actor_id: str, project_id: str) -> list[ProjectGrant]:
        with Session(self.engine) as session:
            project = session.get(Project, project_id)
            workspace = session.get(Workspace, project.workspace_id) if project else None
            if not workspace or workspace.owner_id != actor_id:
                raise PermissionError("access history denied")
            grants = session.scalars(
                select(AccessGrant)
                .where(AccessGrant.project_id == project_id)
                .order_by(AccessGrant.granted_at)
            ).all()
            return [ProjectGrant(g.actor_id, g.granted_by, g.granted_at, g.role) for g in grants]

    def has_shared_owner(self) -> bool:
        with Session(self.engine) as session:
            return session.scalar(select(Account.username).limit(1)) is not None

    def allow_auth_attempt(self, peer: str) -> bool:
        key = hashlib.sha256(peer.encode()).hexdigest()
        now = datetime.now(UTC)
        with Session(self.engine) as session, session.begin():
            session.execute(
                insert(LoginThrottle)
                .values(key=key, attempts=0, reset_at=now + timedelta(minutes=1))
                .on_conflict_do_nothing()
            )
            throttle = session.scalar(
                select(LoginThrottle).where(LoginThrottle.key == key).with_for_update()
            )
            assert throttle is not None
            if throttle.reset_at <= now:
                throttle.attempts = 0
                throttle.reset_at = now + timedelta(minutes=1)
            if throttle.attempts >= 5:
                return False
            throttle.attempts += 1
            return True

    def login(self, username: str, password: str, peer: str) -> tuple[str, str] | None:
        if not self.allow_auth_attempt(peer):
            return None
        now = datetime.now(UTC)
        if len(username) > 255 or len(password) > 1024:
            return None
        actor_id = self.authenticate(username, password)
        if actor_id is None:
            return None
        token = secrets.token_urlsafe(32)
        csrf = secrets.token_urlsafe(32)
        with Session(self.engine) as session, session.begin():
            session.add(
                LoginSession(
                    token_hash=hashlib.sha256(token.encode()).hexdigest(),
                    actor_id=actor_id,
                    csrf_token=csrf,
                    expires_at=now + timedelta(hours=8),
                )
            )
        return token, csrf

    def session_identity(self, token: str) -> tuple[str, str] | None:
        if not token or len(token) > 256:
            return None
        with Session(self.engine) as session:
            record = session.get(LoginSession, hashlib.sha256(token.encode()).hexdigest())
            if record is None or record.expires_at <= datetime.now(UTC):
                return None
            return record.actor_id, record.csrf_token

    def logout(self, token: str) -> None:
        with Session(self.engine) as session, session.begin():
            record = session.get(LoginSession, hashlib.sha256(token.encode()).hexdigest())
            if record:
                session.delete(record)

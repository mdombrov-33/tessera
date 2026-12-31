"""Identity queries and row operations in a caller-owned transaction."""

from datetime import datetime

from sqlalchemy import Select, delete, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from tessera_backend.domains.identity.contracts import (
    AccessibleEnvironment,
    AccessibleProject,
    PersonalOwner,
    ProjectGrant,
)
from tessera_backend.domains.identity.models import (
    AccessGrant,
    Account,
    Actor,
    Application,
    Environment,
    IngestionCredential,
    Invitation,
    LoginSession,
    LoginThrottle,
    PersonalInstallation,
    Project,
    ProjectMembership,
    Workspace,
)


class IdentityRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def lock_provisioning(self) -> None:
        self.session.execute(text("SELECT pg_advisory_xact_lock(74657373657261)"))

    def lock_username(self, username: str) -> None:
        # A row for this account may not exist yet.
        self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:username, 0))"),
            {"username": username},
        )

    def installation(self) -> PersonalInstallation | None:
        return self.session.get(PersonalInstallation, "default")

    def default_application(self, project_id: str) -> Application | None:
        return self.session.scalar(
            select(Application).where(
                Application.project_id == project_id, Application.name == "Default"
            )
        )

    def default_environment(self, project_id: str) -> Environment | None:
        return self.session.scalar(
            select(Environment).where(
                Environment.project_id == project_id, Environment.name == "Default"
            )
        )

    def personal_owner(self) -> PersonalOwner | None:
        installation = self.installation()
        if installation is None:
            return None
        application = self.default_application(installation.project_id)
        environment = self.default_environment(installation.project_id)
        if application is None or environment is None:
            return None
        return PersonalOwner(
            installation.actor_id,
            installation.workspace_id,
            installation.project_id,
            application.id,
            environment.id,
        )

    def add_actor(self, actor_id: str, display_name: str) -> None:
        self.session.add(Actor(id=actor_id, kind="human", display_name=display_name))
        self.session.flush()

    def add_workspace(self, workspace_id: str, owner_id: str, name: str) -> None:
        self.session.add(Workspace(id=workspace_id, owner_id=owner_id, name=name))
        self.session.flush()

    def project(self, project_id: str) -> Project | None:
        return self.session.get(Project, project_id)

    def environment(self, environment_id: str) -> Environment | None:
        return self.session.get(Environment, environment_id)

    def add_environment(
        self, project_id: str, environment_id: str, name: str, capture: bool
    ) -> None:
        self.session.add(
            Environment(
                id=environment_id, project_id=project_id, name=name, capture_content=capture
            )
        )
        self.session.flush()

    def add_project(self, project_id: str, workspace_id: str, name: str) -> None:
        self.session.add(Project(id=project_id, workspace_id=workspace_id, name=name))
        self.session.flush()

    def add_installation(
        self, actor_id: str, workspace_id: str, project_id: str
    ) -> PersonalInstallation:
        installation = PersonalInstallation(
            id="default", actor_id=actor_id, workspace_id=workspace_id, project_id=project_id
        )
        self.session.add(installation)
        self.session.flush()
        return installation

    def add_default_application(self, project_id: str, application_id: str) -> Application:
        application = Application(id=application_id, project_id=project_id, name="Default")
        self.session.add(application)
        return application

    def add_default_environment(self, project_id: str, environment_id: str) -> Environment:
        environment = Environment(id=environment_id, project_id=project_id, name="Default")
        self.session.add(environment)
        return environment

    def has_account(self) -> bool:
        return self.session.scalar(select(Account.username).limit(1)) is not None

    def account(self, username: str, *, lock: bool = False) -> Account | None:
        return self.session.get(Account, username, with_for_update=lock)

    def add_account(self, username: str, actor_id: str, password_hash: str) -> None:
        self.session.add(Account(username=username, actor_id=actor_id, password_hash=password_hash))

    def owns_workspace(self, actor_id: str, workspace_id: str) -> bool:
        workspace = self.session.get(Workspace, workspace_id)
        return workspace is not None and workspace.owner_id == actor_id

    def owns_project(self, actor_id: str, project_id: str) -> bool:
        project = self.session.get(Project, project_id)
        return project is not None and self.owns_workspace(actor_id, project.workspace_id)

    def lock_project(self, project_id: str) -> bool:
        return self.session.get(Project, project_id, with_for_update=True) is not None

    def _accessible_projects(self, actor_id: str) -> Select[Project]:
        membership = select(ProjectMembership.project_id).where(
            ProjectMembership.actor_id == actor_id
        )
        return (
            select(Project)
            .join(Workspace, Project.workspace_id == Workspace.id)
            .where((Workspace.owner_id == actor_id) | Project.id.in_(membership))
        )

    def can_access_project(self, actor_id: str, project_id: str) -> bool:
        return (
            self.session.scalar(self._accessible_projects(actor_id).where(Project.id == project_id))
            is not None
        )

    def can_access_environment(self, actor_id: str, project_id: str, environment_id: str) -> bool:
        scope = (
            self._accessible_projects(actor_id)
            .join(Environment, Environment.project_id == Project.id)
            .where(Project.id == project_id, Environment.id == environment_id)
        )
        return self.session.scalar(scope) is not None

    def accessible_projects(self, actor_id: str) -> list[AccessibleProject]:
        projects = self.session.scalars(
            self._accessible_projects(actor_id).order_by(Project.name, Project.id)
        ).all()
        environments = self.session.scalars(
            select(Environment)
            .where(Environment.project_id.in_([p.id for p in projects]))
            .order_by(Environment.name, Environment.id)
        ).all()
        by_project: dict[str, list[AccessibleEnvironment]] = {}
        for environment in environments:
            by_project.setdefault(environment.project_id, []).append(
                AccessibleEnvironment(environment.id, environment.name)
            )
        return [AccessibleProject(p.id, p.name, by_project.get(p.id, [])) for p in projects]

    def add_invitation(
        self, token_hash: str, project_id: str, issued_by: str, expires_at: datetime
    ) -> None:
        self.session.add(
            Invitation(
                token_hash=token_hash,
                project_id=project_id,
                issued_by=issued_by,
                expires_at=expires_at,
            )
        )

    def invitation_for_update(self, token_hash: str) -> Invitation | None:
        return self.session.get(Invitation, token_hash, with_for_update=True)

    def has_membership(self, actor_id: str, project_id: str) -> bool:
        return self.session.get(ProjectMembership, (actor_id, project_id)) is not None

    def add_grant(
        self,
        grant_id: str,
        actor_id: str,
        project_id: str,
        granted_by: str,
        granted_at: datetime,
        role: str,
    ) -> None:
        self.session.add(ProjectMembership(actor_id=actor_id, project_id=project_id, role=role))
        self.session.add(
            AccessGrant(
                id=grant_id,
                actor_id=actor_id,
                project_id=project_id,
                granted_by=granted_by,
                granted_at=granted_at,
                role=role,
            )
        )

    def consume_invitation(self, invitation: Invitation) -> None:
        self.session.delete(invitation)

    def project_grants(self, project_id: str) -> list[ProjectGrant]:
        grants = self.session.scalars(
            select(AccessGrant)
            .where(AccessGrant.project_id == project_id)
            .order_by(AccessGrant.granted_at)
        ).all()
        return [ProjectGrant(g.actor_id, g.granted_by, g.granted_at, g.role) for g in grants]


class SessionRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def throttle_for_update(self, key: str, reset_at: datetime) -> LoginThrottle:
        self.session.execute(
            insert(LoginThrottle)
            .values(key=key, attempts=0, reset_at=reset_at)
            .on_conflict_do_nothing()
        )
        record = self.session.get(LoginThrottle, key, with_for_update=True)
        assert record is not None
        return record

    def add_session(
        self, token_hash: str, actor_id: str, csrf_token: str, expires_at: datetime
    ) -> None:
        self.session.add(
            LoginSession(
                token_hash=token_hash,
                actor_id=actor_id,
                csrf_token=csrf_token,
                expires_at=expires_at,
            )
        )

    def get_session(self, token_hash: str) -> LoginSession | None:
        return self.session.get(LoginSession, token_hash)

    def delete_session(self, token_hash: str) -> None:
        self.session.execute(delete(LoginSession).where(LoginSession.token_hash == token_hash))

    def delete_actor_sessions(self, actor_id: str) -> None:
        self.session.execute(delete(LoginSession).where(LoginSession.actor_id == actor_id))


class CredentialRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def by_id(self, credential_id: str) -> IngestionCredential | None:
        return self.session.get(IngestionCredential, credential_id)

    def add(
        self,
        credential_id: str,
        project_id: str,
        token_hash: str,
        environment_id: str | None = None,
    ) -> None:
        self.session.add(
            IngestionCredential(
                id=credential_id,
                project_id=project_id,
                token_hash=token_hash,
                environment_id=environment_id,
            )
        )

    def exists(self, project_id: str, token_hash: str) -> bool:
        return (
            self.session.scalar(
                select(IngestionCredential.id).where(
                    IngestionCredential.project_id == project_id,
                    IngestionCredential.token_hash == token_hash,
                )
            )
            is not None
        )

    def credential(self, project_id: str, token_hash: str) -> IngestionCredential | None:
        return self.session.scalar(
            select(IngestionCredential).where(
                IngestionCredential.project_id == project_id,
                IngestionCredential.token_hash == token_hash,
            )
        )

    def delete(self, project_id: str, credential_id: str) -> bool:
        credential = self.session.get(IngestionCredential, credential_id)
        if credential is None or credential.project_id != project_id:
            return False
        self.session.delete(credential)
        return True

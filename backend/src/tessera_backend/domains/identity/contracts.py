from dataclasses import dataclass
from datetime import datetime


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


@dataclass(frozen=True)
class SessionIdentity:
    actor_id: str
    csrf_token: str


@dataclass(frozen=True)
class ApplicationConnection:
    project_id: str
    environment_id: str
    credential_id: str
    token_hash: str
    project_name: str
    environment_name: str
    capture_content: bool
    create_project: bool
    create_environment: bool

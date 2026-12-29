"""Public project operations within a caller-owned transaction."""

from sqlalchemy.orm import Session

from tessera_backend.domains.errors import ProjectNotFound
from tessera_backend.domains.identity.models import Environment
from tessera_backend.domains.identity.repository import IdentityRepository


def lock_project_for_write(session: Session, project_id: str) -> bool:
    """Lock the project row until the caller's transaction ends."""
    return IdentityRepository(session).lock_project(project_id)


def require_project_access(session: Session, actor_id: str, project_id: str) -> None:
    if not IdentityRepository(session).can_access_project(actor_id, project_id):
        raise ProjectNotFound("Project not found")


def content_enabled(session: Session, project: str, environment_id: str | None) -> bool:
    if environment_id is None:
        return False
    environment = session.get(Environment, environment_id)
    return bool(environment and environment.project_id == project and environment.capture_content)


def set_content_capture(
    session: Session, actor: str, project: str, environment_id: str, enabled: bool
) -> None:
    repo = IdentityRepository(session)
    if not repo.lock_project(project) or not repo.owns_project(actor, project):
        raise ProjectNotFound("Project not found")
    environment = session.get(Environment, environment_id)
    if environment is None or environment.project_id != project:
        raise ProjectNotFound("Environment not found")
    environment.capture_content = enabled

"""Public project operations within a caller-owned transaction."""

from sqlalchemy.orm import Session

from tessera_backend.domains.errors import ProjectNotFound
from tessera_backend.domains.identity.repository import IdentityRepository


def lock_project_for_write(session: Session, project_id: str) -> bool:
    """Lock the project row until the caller's transaction ends."""
    return IdentityRepository(session).lock_project(project_id)


def require_project_access(session: Session, actor_id: str, project_id: str) -> None:
    if not IdentityRepository(session).can_access_project(actor_id, project_id):
        raise ProjectNotFound("Project not found")

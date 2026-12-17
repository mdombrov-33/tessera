"""Project ownership and write coordination within the caller's transaction."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessera_backend.domains.identity.models import Project, Workspace


def owns_project(session: Session, actor_id: str, project_id: str) -> bool:
    project = session.get(Project, project_id)
    workspace = session.get(Workspace, project.workspace_id) if project else None
    return workspace is not None and workspace.owner_id == actor_id


def lock_project_for_write(session: Session, project_id: str) -> bool:
    """Lock the project row until the caller's transaction ends."""
    return (
        session.scalar(select(Project).where(Project.id == project_id).with_for_update())
        is not None
    )

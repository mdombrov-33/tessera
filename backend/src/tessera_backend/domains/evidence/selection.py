"""Transaction-aware evidence selection for other domains."""

from sqlalchemy.orm import Session

from tessera_backend.domains.evidence.ingestion_contract import TraceSummary
from tessera_backend.domains.evidence.repository import EvidenceRepository


def select_locked_traces(
    session: Session,
    project: str,
    environment: str | None,
    session_id: str | None,
    id_prefix: str | None,
    outcome: str | None,
    maximum: int,
) -> list[TraceSummary]:
    """Resolve a bounded frame while the caller holds the project write lock.

    The caller must authorize the project, choose one scope and hold the lock
    until its transaction ends. A result longer than maximum indicates that
    the frame was truncated and must be rejected, not sampled.
    """
    repo = EvidenceRepository(session)
    result: list[TraceSummary] = []
    after: str | None = None
    while len(result) <= maximum:
        page = repo.traces(
            project,
            min(100, maximum + 1 - len(result)),
            after,
            environment,
            environment is None,
            session_id,
            id_prefix,
            outcome,
        )
        result.extend(page)
        if not page or len(page) < min(100, maximum + 1 - (len(result) - len(page))):
            break
        after = page[-1].id
    return result

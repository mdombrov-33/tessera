"""Decide whether submitted trace metadata changes the current revision."""

from tessera_backend.domains.evidence.errors import EvidenceConflict
from tessera_backend.domains.evidence.ingestion_contract import IngestTrace


def should_store_trace_revision(previous: IngestTrace | None, incoming: IngestTrace) -> bool:
    """Return false for identical retries and raise for conflicting revisions."""
    if previous is None:
        valid = incoming.revision == 1
    elif incoming == previous:
        return False
    else:
        valid = _valid_trace_update(previous, incoming)
    if not valid:
        raise EvidenceConflict("conflicting record")
    return True


def _valid_trace_update(previous: IngestTrace, incoming: IngestTrace) -> bool:
    if incoming.session_id != previous.session_id:
        return False
    if incoming.revision != previous.revision + 1:
        return False
    if previous.outcome in {"succeeded", "failed", "cancelled"}:
        return False
    if previous.outcome == "running" and incoming.outcome == "unknown":
        return False
    if previous.started_at is not None and incoming.started_at != previous.started_at:
        return False
    if previous.ended_at is not None and incoming.ended_at != previous.ended_at:
        return False
    return incoming.model_dump(exclude={"revision"}) != previous.model_dump(exclude={"revision"})

from pydantic import Field

from tessera_backend.domains.evidence.contracts import Contract, Reference


class SnapshotSelection(Contract):
    target: Reference
    version_id: str = Field(min_length=1, max_length=255)


class CreateSnapshot(Contract):
    target: Reference
    evidence: tuple[SnapshotSelection, ...] = Field(min_length=1, max_length=100)

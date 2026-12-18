from tessera_backend.domains.errors import DomainError


class EvidenceConflict(DomainError, ValueError):
    pass


class InvalidSnapshotSelection(DomainError, ValueError):
    pass


class EvidenceNotFound(DomainError, LookupError):
    pass


class InvalidEvidenceLimit(DomainError):
    pass

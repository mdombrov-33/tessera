"""Expected application failures. Exception messages are safe, fixed descriptions."""


class DomainError(Exception):
    """A failure the caller can handle without exposing internal details."""


class ProjectNotFound(DomainError, PermissionError):
    pass

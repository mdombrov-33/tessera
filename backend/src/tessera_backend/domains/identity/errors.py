from tessera_backend.domains.errors import DomainError


class InvalidAccount(DomainError, ValueError):
    pass


class InvalidInvitation(DomainError, ValueError):
    pass


class InvalidCredential(DomainError, PermissionError):
    pass


class CredentialNotFound(DomainError, LookupError):
    pass


class RateLimitExceeded(DomainError):
    pass

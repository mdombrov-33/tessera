from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from tessera_backend.domains.analysis.service import InvalidCohort, StudyNotFound
from tessera_backend.domains.annotation.service import RevisionConflict
from tessera_backend.domains.errors import DomainError, ProjectNotFound
from tessera_backend.domains.evidence.errors import (
    EvidenceConflict,
    EvidenceNotFound,
    InvalidEvidenceLimit,
    InvalidSnapshotSelection,
)
from tessera_backend.domains.identity.errors import (
    CredentialNotFound,
    InvalidAccount,
    InvalidCredential,
    InvalidInvitation,
    RateLimitExceeded,
)

_STATUS = {
    ProjectNotFound: 404,
    RevisionConflict: 409,
    StudyNotFound: 404,
    InvalidCohort: 422,
    CredentialNotFound: 404,
    EvidenceNotFound: 404,
    InvalidCredential: 401,
    InvalidAccount: 400,
    InvalidInvitation: 400,
    RateLimitExceeded: 429,
    EvidenceConflict: 409,
    InvalidSnapshotSelection: 409,
    InvalidEvidenceLimit: 422,
}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=_STATUS[type(exc)])

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Validation errors may embed passwords, tokens or captured evidence.
        return JSONResponse(
            {"detail": [{"type": "validation_error", "loc": [], "msg": "Invalid request"}]},
            status_code=422,
        )

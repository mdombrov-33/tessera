from typing import Annotated, Literal

from fastapi import APIRouter, Path, Request, Response
from pydantic import BaseModel

from tessera_backend.api.browser_session import SESSION_COOKIE, BrowserSession
from tessera_backend.api.identity.schemas import (
    AccessibleProjectResponse,
    CredentialRevokedResponse,
    IngestionCredentialResponse,
    InvitationAcceptance,
    InvitationAcceptedResponse,
    InvitationResponse,
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    PersonalIdentityResponse,
    ProjectResponse,
    SharedIdentityResponse,
)
from tessera_backend.domains.errors import ProjectNotFound
from tessera_backend.domains.identity.credentials import IngestionCredentialService
from tessera_backend.domains.identity.errors import InvalidCredential, RateLimitExceeded
from tessera_backend.domains.identity.service import IdentityService
from tessera_backend.domains.identity.sessions import SessionService

ResourceId = Annotated[str, Path(pattern=r"^[^\x00]+$")]


class IngestionCredentialRequest(BaseModel):
    environment_id: str | None = None


def identity_router(
    identity: IdentityService,
    sessions: SessionService,
    credentials: IngestionCredentialService,
    browser: BrowserSession,
    mode: Literal["personal", "shared"],
) -> APIRouter:
    router = APIRouter()
    if mode == "personal":

        @router.get("/identity/me")
        def personal_identity() -> PersonalIdentityResponse:
            return PersonalIdentityResponse.model_validate(identity.personal_owner())
    else:
        register_shared_routes(router, identity, sessions, browser)

    @router.post("/api/v1/projects/{project_id}/ingestion-credentials")
    def create_ingestion_credential(
        project_id: ResourceId, request: Request, body: IngestionCredentialRequest | None = None
    ) -> IngestionCredentialResponse:
        credential_id, token = credentials.create(
            browser.require_csrf(request), project_id, body.environment_id if body else None
        )
        return IngestionCredentialResponse(id=credential_id, token=token)

    @router.delete("/api/v1/projects/{project_id}/ingestion-credentials/{credential_id}")
    def delete_ingestion_credential(
        project_id: ResourceId, credential_id: ResourceId, request: Request
    ) -> CredentialRevokedResponse:
        credentials.revoke(browser.require_csrf(request), project_id, credential_id)
        return CredentialRevokedResponse()

    return router


def register_shared_routes(
    router: APIRouter, identity: IdentityService, sessions: SessionService, browser: BrowserSession
) -> None:
    @router.post("/identity/login")
    def login(credentials: LoginRequest, request: Request, response: Response) -> LoginResponse:
        peer = request.client.host if request.client else "unknown"
        result = sessions.login(
            credentials.username,
            credentials.password,
            peer,
            request.cookies.get(SESSION_COOKIE, ""),
        )
        if result is None:
            raise InvalidCredential("Invalid credentials or rate limit")
        token, csrf = result
        response.set_cookie(
            SESSION_COOKIE,
            token,
            secure=True,
            httponly=True,
            samesite="strict",
            path="/",
            max_age=28800,
        )
        return LoginResponse(csrf_token=csrf)

    @router.get("/identity/me")
    def shared_identity(request: Request) -> SharedIdentityResponse:
        session = browser.current(request)
        return SharedIdentityResponse(actor_id=session.actor_id, csrf_token=session.csrf_token)

    @router.get("/identity/projects")
    def accessible_projects(request: Request) -> list[AccessibleProjectResponse]:
        return [
            AccessibleProjectResponse.model_validate(p)
            for p in identity.accessible_projects(browser.actor(request))
        ]

    @router.post("/identity/logout")
    def logout(request: Request, response: Response) -> LogoutResponse:
        browser.require_csrf(request)
        sessions.logout(request.cookies.get(SESSION_COOKIE, ""))
        response.delete_cookie(
            SESSION_COOKIE, secure=True, httponly=True, samesite="strict", path="/"
        )
        return LogoutResponse()

    @router.get("/projects/{project_id}")
    def project(project_id: ResourceId, request: Request) -> ProjectResponse:
        if not identity.can_access_project(browser.actor(request), project_id):
            raise ProjectNotFound("Project not found")
        return ProjectResponse(id=project_id)

    @router.post("/projects/{project_id}/invitations")
    def create_invitation(project_id: ResourceId, request: Request) -> InvitationResponse:
        return InvitationResponse(token=identity.invite(browser.require_csrf(request), project_id))

    @router.post("/identity/accept-invitation")
    def accept_invitation(
        data: InvitationAcceptance, request: Request
    ) -> InvitationAcceptedResponse:
        peer = request.client.host if request.client else "unknown"
        if not sessions.allow_auth_attempt(peer):
            raise RateLimitExceeded("Rate limit exceeded")
        return InvitationAcceptedResponse(
            actor_id=identity.accept_invitation(data.token, data.username, data.password)
        )

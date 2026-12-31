from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Request, Response
from pydantic import BaseModel

from tessera_backend.api.browser_session import SESSION_COOKIE, BrowserSession
from tessera_backend.api.identity.schemas import (
    AccessibleProjectResponse,
    ConnectionRequest,
    CredentialRevokedResponse,
    ExploreConfirmation,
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
from tessera_backend.domains.identity.contracts import ApplicationConnection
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

    @router.get(
        "/api/v1/projects/{project_id}/environments/{environment_id}/connection",
        operation_id="checkConnection",
    )
    def check_connection(
        project_id: ResourceId, environment_id: ResourceId, request: Request
    ) -> ProjectResponse:
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise HTTPException(status_code=401, detail="Invalid credential")
        credentials.check(project_id, environment_id, token)
        return ProjectResponse(id=project_id)

    @router.put("/identity/connection", operation_id="connectApplication")
    def connect_application(request: Request, body: ConnectionRequest) -> ProjectResponse:
        credentials.connect(
            browser.require_csrf(request),
            ApplicationConnection(**body.model_dump(mode="json")),
        )
        return ProjectResponse(id=str(body.project_id))

    @router.post("/api/v1/projects/{project_id}/ingestion-credentials")
    def create_ingestion_credential(
        project_id: ResourceId, request: Request, body: IngestionCredentialRequest | None = None
    ) -> IngestionCredentialResponse:
        credential_id, token = credentials.create(
            browser.require_csrf(request), project_id, body.environment_id if body else None
        )
        return IngestionCredentialResponse(id=credential_id, token=token)

    @router.delete(
        "/api/v1/projects/{project_id}/ingestion-credentials/{credential_id}",
        operation_id="revokeCredential",
    )
    def delete_ingestion_credential(
        project_id: ResourceId, credential_id: ResourceId, request: Request
    ) -> CredentialRevokedResponse:
        credentials.revoke(browser.require_csrf(request), project_id, credential_id)
        return CredentialRevokedResponse()

    return router


def register_shared_routes(
    router: APIRouter, identity: IdentityService, sessions: SessionService, browser: BrowserSession
) -> None:
    @router.post("/identity/login", operation_id="signIn")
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

    @router.post("/identity/explore", status_code=204)
    def confirm_explore(request: Request, body: ExploreConfirmation) -> None:
        actor = browser.require_csrf(request)
        authorized = any(
            project.id == body.project_id
            and any(env.id == body.environment_id for env in project.environments)
            for project in identity.accessible_projects(actor)
        )
        if not authorized or not sessions.confirm_explore(
            browser.current(request).csrf_token, body.attempt, body.project_id, body.environment_id
        ):
            raise HTTPException(status_code=403, detail="Explore confirmation unavailable")

    @router.get("/identity/me")
    def shared_identity(request: Request) -> SharedIdentityResponse:
        session = browser.current(request)
        return SharedIdentityResponse(actor_id=session.actor_id, csrf_token=session.csrf_token)

    @router.get("/identity/projects", operation_id="listProjects")
    def accessible_projects(
        request: Request, response: Response
    ) -> list[AccessibleProjectResponse]:
        response.headers["Tessera-Connection-Version"] = "1"
        return [
            AccessibleProjectResponse.model_validate(p)
            for p in identity.accessible_projects(browser.actor(request))
        ]

    @router.post("/identity/logout", operation_id="signOut")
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

import logging
import os
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from starlette.responses import Response
from starlette.staticfiles import StaticFiles

from tessera_backend.api.health import router as health_router
from tessera_backend.api.operational_logging import RequestLoggingMiddleware, make_logger
from tessera_backend.domains.identity.service import IdentityService


class LoginRequest(BaseModel):
    username: str = Field(max_length=255)
    password: str = Field(max_length=1024)


class InvitationAcceptance(LoginRequest):
    token: str = Field(max_length=256)


class AccessibleEnvironmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str


class AccessibleProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    environments: list[AccessibleEnvironmentResponse]


def create_app(
    *,
    identity_engine: Engine | None = None,
    mode: Literal["personal", "shared"] = "personal",
    public_origin: str | None = None,
    frontend_dist: Path | None = None,
) -> FastAPI:
    if mode not in ("personal", "shared"):
        raise ValueError("invalid deployment mode")
    if mode == "shared":
        origin = urlsplit(public_origin or "")
        if (
            identity_engine is None
            or origin.scheme != "https"
            or not origin.hostname
            or origin.username is not None
            or origin.password is not None
            or origin.path
            or origin.query
            or origin.fragment
            or public_origin != f"https://{origin.netloc}"
        ):
            raise ValueError("shared mode requires a database and an HTTPS public origin")
        if not IdentityService(identity_engine).has_shared_owner():
            raise ValueError("shared mode requires a bootstrapped owner")
    app = FastAPI(
        title="Tessera",
        description="Self-hosted evaluation platform",
        version="0.1.0",
    )

    app.state.logger = make_logger()
    app.include_router(health_router)

    @app.middleware("http")
    async def disable_caching(request: Request, call_next: object) -> Response:
        from collections.abc import Awaitable, Callable
        from typing import cast

        forward = cast(Callable[[Request], Awaitable[Response]], call_next)
        response = await forward(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    if identity_engine is not None and mode == "personal":
        service = IdentityService(identity_engine)

        @app.middleware("http")
        async def protect_personal(request: Request, call_next: object) -> Response:
            from collections.abc import Awaitable, Callable
            from typing import cast

            forward = cast(Callable[[Request], Awaitable[Response]], call_next)
            hosts = request.headers.getlist("host")
            try:
                host = urlsplit("//" + hosts[0]) if len(hosts) == 1 else None
                client = ip_address(request.client.host) if request.client else None
                allowed = (
                    host is not None
                    and host.hostname in {"localhost", "127.0.0.1", "::1"}
                    and host.username is None
                    and host.password is None
                    and host.path == ""
                    and client is not None
                    and client.is_loopback
                )
                origin = request.headers.get("origin")
                if origin is not None:
                    expected = f"{request.url.scheme}://{hosts[0]}"
                    allowed = allowed and origin == expected
            except ValueError:
                allowed = False
            if not allowed:
                return JSONResponse({"detail": "Forbidden"}, status_code=403)
            return await forward(request)

        @app.get("/identity/me")
        def personal_identity() -> dict[str, str]:
            owner = service.personal_owner()
            return {
                "actor_id": owner.actor_id,
                "workspace_id": owner.workspace_id,
                "project_id": owner.project_id,
                "application_id": owner.application_id,
                "environment_id": owner.environment_id,
            }

    if identity_engine is not None and mode == "shared":
        service = IdentityService(identity_engine)

        @app.middleware("http")
        async def protect_shared(request: Request, call_next: object) -> Response:
            from collections.abc import Awaitable, Callable
            from typing import cast

            forward = cast(Callable[[Request], Awaitable[Response]], call_next)
            hosts = request.headers.getlist("host")
            origins = request.headers.getlist("origin")
            if (
                len(hosts) != 1
                or f"{request.url.scheme}://{hosts[0]}" != public_origin
                or len(origins) > 1
                or (origins and origins[0] != public_origin)
                or (request.method not in {"GET", "HEAD", "OPTIONS"} and origins != [public_origin])
            ):
                return JSONResponse({"detail": "Forbidden"}, status_code=403)
            return await forward(request)

        def current_identity(request: Request) -> tuple[str, str]:
            identity = service.session_identity(request.cookies.get("__Host-tessera_session", ""))
            if identity is None:
                raise HTTPException(status_code=401, detail="Authentication required")
            return identity

        def require_csrf(request: Request) -> str:
            import secrets

            actor_id, csrf = current_identity(request)
            if not secrets.compare_digest(request.headers.get("X-CSRF-Token", ""), csrf):
                raise HTTPException(status_code=403, detail="Invalid CSRF token")
            return actor_id

        @app.post("/identity/login")
        def login(
            credentials: LoginRequest, request: Request, response: Response
        ) -> dict[str, str]:
            peer = request.client.host if request.client else "unknown"
            result = service.login(credentials.username, credentials.password, peer)
            if result is None:
                raise HTTPException(status_code=401, detail="Invalid credentials or rate limit")
            token, csrf = result
            previous = request.cookies.get("__Host-tessera_session")
            if previous:
                service.logout(previous)
            response.set_cookie(
                "__Host-tessera_session",
                token,
                secure=True,
                httponly=True,
                samesite="strict",
                path="/",
                max_age=28800,
            )
            return {"csrf_token": csrf}

        @app.get("/identity/me")
        def shared_identity(request: Request) -> dict[str, str]:
            actor_id, csrf = current_identity(request)
            return {"actor_id": actor_id, "csrf_token": csrf}

        @app.get("/identity/projects")
        def accessible_projects(request: Request) -> list[AccessibleProjectResponse]:
            actor_id, _ = current_identity(request)
            return [
                AccessibleProjectResponse.model_validate(p)
                for p in service.accessible_projects(actor_id)
            ]

        @app.post("/identity/logout")
        def logout(request: Request, response: Response) -> dict[str, str]:
            require_csrf(request)
            service.logout(request.cookies.get("__Host-tessera_session", ""))
            response.delete_cookie(
                "__Host-tessera_session", secure=True, httponly=True, samesite="strict", path="/"
            )
            return {"status": "logged out"}

        @app.get("/projects/{project_id}")
        def project(project_id: str, request: Request) -> dict[str, str]:
            actor_id, _ = current_identity(request)
            if not service.can_access_project(actor_id, project_id):
                raise HTTPException(status_code=404, detail="Project not found")
            return {"id": project_id}

        @app.post("/projects/{project_id}/invitations")
        def create_invitation(project_id: str, request: Request) -> dict[str, str]:
            actor_id = require_csrf(request)
            try:
                return {"token": service.invite(actor_id, project_id)}
            except PermissionError as exc:
                raise HTTPException(status_code=404, detail="Project not found") from exc

        @app.post("/identity/accept-invitation")
        def accept_invitation(data: InvitationAcceptance, request: Request) -> dict[str, str]:
            peer = request.client.host if request.client else "unknown"
            if not service.allow_auth_attempt(peer):
                raise HTTPException(status_code=429, detail="Rate limit exceeded")
            try:
                actor = service.accept_invitation(data.token, data.username, data.password)
            except ValueError as exc:
                raise HTTPException(
                    status_code=400, detail="Invalid invitation or credentials"
                ) from exc
            return {"actor_id": actor}

    if frontend_dist is not None:
        index = frontend_dist / "index.html"
        assets = frontend_dist / "assets"
        if not index.is_file() or not assets.is_dir():
            raise ValueError("frontend build must contain index.html and an assets directory")

        app.mount("/assets", StaticFiles(directory=assets), name="frontend-assets")

        @app.get("/", include_in_schema=False)
        @app.get("/projects/{project_id}/environments/{environment_id}", include_in_schema=False)
        def workbench() -> FileResponse:
            return FileResponse(index)

        favicon = frontend_dist / "favicon.svg"
        if favicon.is_file():

            @app.get("/favicon.svg", include_in_schema=False)
            def workbench_favicon() -> FileResponse:
                return FileResponse(favicon)

    # Register last so the logging boundary also covers security rejections.
    app.add_middleware(RequestLoggingMiddleware, logger=app.state.logger)
    return app


def create_configured_app() -> FastAPI:
    """Build the deployment from explicit local configuration."""
    # Existing installations may still use a Compose command without the flag.
    logging.getLogger("uvicorn.access").disabled = True
    try:
        logger = make_logger()
    except ValueError:
        make_logger(fallback=True).error("startup_failed", error_type="InvalidLoggingConfiguration")
        raise ValueError("invalid logging configuration") from None
    try:
        return _create_configured_app()
    except Exception as exc:
        mode = os.environ.get("TESSERA_MODE", "personal")
        url = os.environ.get("TESSERA_DATABASE_URL", "")
        if mode not in {"personal", "shared"}:
            reason = "invalid_mode"
        elif not url:
            reason = "missing_database_url"
        elif not url.startswith("postgresql://"):
            reason = "invalid_database_url"
        else:
            reason = "application_initialization_failed"
        logger.error("startup_failed", error_type=type(exc).__name__, reason=reason)
        raise RuntimeError("backend startup failed; see startup_failed event") from None


def _create_configured_app() -> FastAPI:
    mode = os.environ.get("TESSERA_MODE", "personal")
    url = os.environ.get("TESSERA_DATABASE_URL")
    if mode not in {"personal", "shared"} or not url:
        raise ValueError(
            "TESSERA_MODE must be personal or shared and TESSERA_DATABASE_URL is required"
        )
    if not url.startswith("postgresql://"):
        raise ValueError("TESSERA_DATABASE_URL must be a PostgreSQL URL")
    engine = create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))
    from typing import cast

    return create_app(
        identity_engine=engine,
        mode=cast(Literal["personal", "shared"], mode),
        public_origin=os.environ.get("TESSERA_PUBLIC_ORIGIN"),
        frontend_dist=(Path(dist) if (dist := os.environ.get("TESSERA_FRONTEND_DIST")) else None),
    )

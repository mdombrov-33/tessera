import logging
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from starlette.concurrency import run_in_threadpool
from starlette.responses import Response
from starlette.staticfiles import StaticFiles

from tessera_backend.api.health import router as health_router
from tessera_backend.api.operational_logging import RequestLoggingMiddleware, make_logger
from tessera_backend.domains.evidence.ingestion_contract import IngestBatch
from tessera_backend.domains.evidence.service import EvidenceService
from tessera_backend.domains.identity.service import IdentityService
from tessera_backend.settings import backend_settings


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
                or (
                    request.method not in {"GET", "HEAD", "OPTIONS"}
                    and origins != [public_origin]
                    and not (
                        not origins
                        and request.method == "POST"
                        and request.url.path.startswith("/api/v1/projects/")
                        and request.url.path.endswith("/evidence/ingest")
                    )
                )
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

    if identity_engine is not None:
        evidence = EvidenceService(identity_engine)
        identity = IdentityService(identity_engine)

        def browser_actor(request: Request, *, mutation: bool = False) -> str:
            if mode == "personal":
                return identity.personal_owner().actor_id
            current = identity.session_identity(request.cookies.get("__Host-tessera_session", ""))
            if current is None:
                raise HTTPException(status_code=401, detail="Authentication required")
            if mutation:
                import secrets

                if not secrets.compare_digest(request.headers.get("X-CSRF-Token", ""), current[1]):
                    raise HTTPException(status_code=403, detail="Invalid CSRF token")
            return current[0]

        @app.post("/api/v1/projects/{project_id}/ingestion-credentials")
        def create_ingestion_credential(project_id: str, request: Request) -> dict[str, str]:
            try:
                credential_id, token = evidence.create_credential(
                    browser_actor(request, mutation=True), project_id
                )
            except PermissionError as exc:
                raise HTTPException(status_code=404, detail="Project not found") from exc
            return {"id": credential_id, "token": token}

        @app.delete("/api/v1/projects/{project_id}/ingestion-credentials/{credential_id}")
        def delete_ingestion_credential(
            project_id: str, credential_id: str, request: Request
        ) -> dict[str, str]:
            try:
                evidence.revoke_credential(
                    browser_actor(request, mutation=True), project_id, credential_id
                )
            except (PermissionError, LookupError) as exc:
                raise HTTPException(status_code=404, detail="Credential not found") from exc
            return {"status": "revoked"}

        # Resolve Pydantic's local definitions so the schema remains valid when
        # embedded in an OpenAPI request body.
        input_schema = IngestBatch.model_json_schema()
        definitions = input_schema.pop("$defs", {})

        def inline_schema(value: object) -> object:
            if isinstance(value, dict):
                if "$ref" in value:
                    name = str(value["$ref"]).removeprefix("#/$defs/")
                    return inline_schema(definitions[name])
                return {key: inline_schema(item) for key, item in value.items()}
            if isinstance(value, list):
                return [inline_schema(item) for item in value]
            return value

        @app.post(
            "/api/v1/projects/{project_id}/evidence/ingest",
            openapi_extra={
                "requestBody": {
                    "required": True,
                    "content": {"application/json": {"schema": inline_schema(input_schema)}},
                }
            },
        )
        async def ingest_evidence(project_id: str, request: Request) -> dict[str, str]:
            header = request.headers.get("authorization", "")
            scheme, _, token = header.partition(" ")
            if scheme.lower() != "bearer" or not token:
                raise HTTPException(status_code=401, detail="Invalid credential")
            body = bytearray()
            async for part in request.stream():
                if len(body) + len(part) > 262144:
                    raise HTTPException(status_code=413, detail="Batch too large")
                body.extend(part)
            try:
                batch = IngestBatch.model_validate_json(bytes(body))
            except ValidationError as exc:
                errors = exc.errors(include_input=False, include_context=False, include_url=False)
                reason = (
                    "Unsupported field in metadata batch"
                    if any(error["type"] == "extra_forbidden" for error in errors)
                    else "Invalid metadata batch"
                )
                raise HTTPException(status_code=422, detail=reason) from exc
            try:
                await run_in_threadpool(evidence.ingest, project_id, token, batch)
            except PermissionError as exc:
                raise HTTPException(status_code=401, detail="Invalid credential") from exc
            except ValueError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
            return {"status": "accepted"}

        @app.get("/api/v1/projects/{project_id}/evidence/traces")
        def list_traces(
            project_id: str, request: Request, limit: int = 50, after: str | None = None
        ) -> list[dict[str, object]]:
            if not identity.can_access_project(browser_actor(request), project_id):
                raise HTTPException(status_code=404, detail="Project not found")
            if not 1 <= limit <= 100:
                raise HTTPException(status_code=422, detail="Invalid limit")
            return evidence.read(project_id, limit, after)

        @app.get("/api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans")
        def list_spans(
            project_id: str,
            trace_id: str,
            request: Request,
            limit: int = 50,
            after: str | None = None,
        ) -> list[dict[str, object]]:
            if not identity.can_access_project(browser_actor(request), project_id):
                raise HTTPException(status_code=404, detail="Project not found")
            if not 1 <= limit <= 100:
                raise HTTPException(status_code=422, detail="Invalid limit")
            return evidence.spans(project_id, trace_id, limit, after)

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
        reason = (
            "missing_database_url"
            if isinstance(exc, ValueError) and str(exc) == "TESSERA_DATABASE_URL is required"
            else "application_initialization_failed"
        )
        logger.error("startup_failed", error_type=type(exc).__name__, reason=reason)
        raise RuntimeError("backend startup failed; see startup_failed event") from None


def _create_configured_app() -> FastAPI:
    settings = backend_settings()
    url = settings.database_url.get_secret_value() if settings.database_url else ""
    if not url:
        raise ValueError("TESSERA_DATABASE_URL is required")
    if not url.startswith("postgresql://"):
        raise ValueError("TESSERA_DATABASE_URL must be a PostgreSQL URL")
    engine = create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))
    return create_app(
        identity_engine=engine,
        mode=settings.mode,
        public_origin=settings.public_origin,
        frontend_dist=settings.frontend_dist,
    )

import logging
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from tessera_backend.api.analysis.routes import analysis_router
from tessera_backend.api.browser_session import BrowserSession
from tessera_backend.api.errors import register_error_handlers
from tessera_backend.api.evidence.otlp import otlp_router
from tessera_backend.api.evidence.routes import evidence_router
from tessera_backend.api.frontend import mount_frontend
from tessera_backend.api.health import router as health_router
from tessera_backend.api.identity.routes import identity_router
from tessera_backend.api.middleware.logging import RequestLoggingMiddleware, make_logger
from tessera_backend.api.middleware.security import (
    register_no_cache,
    register_personal_origin,
    register_shared_origin,
)
from tessera_backend.domains.analysis.service import AnalysisService
from tessera_backend.domains.evidence.captures import CaptureService
from tessera_backend.domains.evidence.otlp import OtlpService
from tessera_backend.domains.evidence.service import EvidenceService
from tessera_backend.domains.evidence.snapshots import SnapshotService
from tessera_backend.domains.identity.credentials import IngestionCredentialService
from tessera_backend.domains.identity.service import IdentityService
from tessera_backend.domains.identity.sessions import SessionService
from tessera_backend.settings import backend_settings


def create_app(
    *,
    identity_engine: Engine | None = None,
    mode: Literal["personal", "shared"] = "personal",
    public_origin: str | None = None,
    frontend_dist: Path | None = None,
    local_grants: Path | None = None,
) -> FastAPI:
    if local_grants is not None and (mode != "shared" or not local_grants.is_absolute()):
        raise ValueError("local grants require a private authenticated installation")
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

    register_error_handlers(app)
    register_no_cache(app)

    if identity_engine is not None:
        identity = IdentityService(identity_engine)
        sessions = SessionService(identity_engine, local_grants)
        credentials = IngestionCredentialService(identity_engine)
        browser = BrowserSession(identity, sessions, mode)
        if mode == "personal":
            register_personal_origin(app)
        else:
            register_shared_origin(app, public_origin)
        app.include_router(identity_router(identity, sessions, credentials, browser, mode))
        app.include_router(analysis_router(AnalysisService(identity_engine), browser))
        app.include_router(
            evidence_router(
                EvidenceService(identity_engine),
                SnapshotService(identity_engine),
                browser,
                CaptureService(identity_engine),
            )
        )
        app.include_router(otlp_router(OtlpService(identity_engine), browser))

    if frontend_dist is not None:
        mount_frontend(app, frontend_dist)

    app.add_middleware(RequestLoggingMiddleware, logger=app.state.logger)
    return app


def create_configured_app(*, local_grants: Path | None = None) -> FastAPI:
    """Build the deployment from explicit local configuration."""
    # Existing installations may still use a Compose command without the flag.
    logging.getLogger("uvicorn.access").disabled = True
    try:
        logger = make_logger()
    except ValueError:
        make_logger(fallback=True).error("startup_failed", error_type="InvalidLoggingConfiguration")
        raise ValueError("invalid logging configuration") from None
    try:
        return _create_configured_app(local_grants)
    except Exception as exc:
        reason = (
            "missing_database_url"
            if isinstance(exc, ValueError) and str(exc) == "TESSERA_DATABASE_URL is required"
            else "application_initialization_failed"
        )
        logger.error("startup_failed", error_type=type(exc).__name__, reason=reason)
        raise RuntimeError("backend startup failed; see startup_failed event") from None


def _create_configured_app(local_grants: Path | None) -> FastAPI:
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
        local_grants=local_grants,
    )

"""HTTP adapter for native evidence ingestion and reads."""

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query, Request
from pydantic import BaseModel, ConfigDict, ValidationError
from starlette.concurrency import run_in_threadpool

from tessera_backend.api.browser_session import BrowserSession
from tessera_backend.api.evidence.schemas import (
    INGEST_PATH,
    MAX_BATCH_BYTES,
    IngestResponse,
    ingestion_request_schema,
)
from tessera_backend.domains.evidence.captures import CaptureService, CreateCapture, ExplorerCapture
from tessera_backend.domains.evidence.contracts import EvaluationSnapshot
from tessera_backend.domains.evidence.ingestion_contract import (
    IngestBatch,
    IngestSpan,
    IngestTrace,
    SpanSummary,
    TraceSummary,
)
from tessera_backend.domains.evidence.scope import has_evidence_scope
from tessera_backend.domains.evidence.service import EvidenceService
from tessera_backend.domains.evidence.snapshot_contract import CreateSnapshot
from tessera_backend.domains.evidence.snapshots import SnapshotService

ResourceId = Annotated[str, Path(pattern=r"^[^\x00]+$")]
Cursor = Annotated[str | None, Query(pattern=r"^[^\x00]*$")]


class ContentPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    enabled: bool


def evidence_router(
    evidence: EvidenceService,
    snapshots: SnapshotService,
    browser: BrowserSession,
    captures: CaptureService,
) -> APIRouter:
    router = APIRouter()

    @router.post("/api/v1/projects/{project_id}/evidence/snapshots")
    def create_snapshot(
        project_id: ResourceId, body: CreateSnapshot, request: Request
    ) -> EvaluationSnapshot:
        return snapshots.create(browser.require_csrf(request), project_id, body)

    @router.get("/api/v1/projects/{project_id}/evidence/snapshots/{snapshot_id}")
    def read_snapshot(
        project_id: ResourceId, snapshot_id: ResourceId, request: Request
    ) -> EvaluationSnapshot:
        return snapshots.read(browser.actor(request), project_id, snapshot_id)

    @router.post("/api/v1/projects/{project_id}/evidence/traces/{trace_id}/captures")
    def create_capture(
        project_id: ResourceId, trace_id: ResourceId, body: CreateCapture, request: Request
    ) -> ExplorerCapture:
        return captures.create(
            browser.require_csrf(request), project_id, trace_id, body.environment_id
        )

    @router.get("/api/v1/projects/{project_id}/evidence/traces/{trace_id}/captures/{capture_id}")
    def read_capture(
        project_id: ResourceId,
        trace_id: ResourceId,
        capture_id: ResourceId,
        request: Request,
        environment_id: str | None = None,
        unscoped: bool = False,
        after: str | None = None,
        selected: str | None = None,
    ) -> ExplorerCapture:
        if not has_evidence_scope(environment_id, unscoped):
            raise HTTPException(status_code=422, detail="Choose one evidence scope")
        return captures.read(
            browser.actor(request),
            project_id,
            trace_id,
            capture_id,
            environment_id,
            after,
            selected,
        )

    @router.put("/api/v1/projects/{project_id}/environments/{environment_id}/content-capture")
    def configure_content(
        project_id: ResourceId, environment_id: ResourceId, body: ContentPolicy, request: Request
    ) -> ContentPolicy:
        evidence.configure_content(
            browser.require_csrf(request), project_id, environment_id, body.enabled
        )
        return body

    @router.post(INGEST_PATH, openapi_extra=ingestion_request_schema())
    async def ingest_evidence(project_id: ResourceId, request: Request) -> IngestResponse:
        header = request.headers.get("authorization", "")
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise HTTPException(status_code=401, detail="Invalid credential")
        body = bytearray()
        async for part in request.stream():
            if len(body) + len(part) > MAX_BATCH_BYTES:
                raise HTTPException(status_code=413, detail="Batch too large")
            body.extend(part)
        try:
            batch = IngestBatch.model_validate_json(bytes(body))
        except (ValueError, RecursionError, OverflowError) as exc:
            if not isinstance(exc, ValidationError):
                raise HTTPException(status_code=422, detail="Invalid evidence batch") from None
            errors = exc.errors(include_input=False, include_context=False, include_url=False)
            reason = (
                "Unsupported field in metadata batch"
                if any(error["type"] == "extra_forbidden" for error in errors)
                else "Invalid metadata batch"
            )
            raise HTTPException(status_code=422, detail=reason) from None
        await run_in_threadpool(evidence.ingest, project_id, token, batch)
        return IngestResponse()

    @router.get(
        "/api/v1/projects/{project_id}/evidence/traces",
    )
    def list_traces(
        project_id: ResourceId,
        request: Request,
        limit: int = 50,
        after: Cursor = None,
        environment_id: str | None = None,
        unscoped: bool = False,
        session_id: str | None = None,
        id_prefix: str | None = None,
        outcome: Literal["unknown", "running", "succeeded", "failed", "cancelled"] | None = None,
    ) -> list[TraceSummary]:
        if not has_evidence_scope(environment_id, unscoped):
            raise HTTPException(status_code=422, detail="Choose one evidence scope")
        return evidence.read(
            browser.actor(request),
            project_id,
            limit,
            after,
            environment_id,
            unscoped,
            session_id,
            id_prefix,
            outcome,
        )

    @router.get("/api/v1/projects/{project_id}/evidence/sessions")
    def list_sessions(
        project_id: ResourceId,
        request: Request,
        limit: int = 50,
        after: Cursor = None,
        environment_id: str | None = None,
        unscoped: bool = False,
    ) -> list[str]:
        if not has_evidence_scope(environment_id, unscoped):
            raise HTTPException(status_code=422, detail="Choose one evidence scope")
        return evidence.sessions(
            browser.actor(request), project_id, limit, after, environment_id, unscoped
        )

    @router.get("/api/v1/projects/{project_id}/evidence/traces/{trace_id}")
    def get_current_trace(
        project_id: ResourceId,
        trace_id: ResourceId,
        request: Request,
        environment_id: str | None = None,
        unscoped: bool = False,
    ) -> IngestTrace:
        if not has_evidence_scope(environment_id, unscoped):
            raise HTTPException(status_code=422, detail="Choose one evidence scope")
        return evidence.current_trace(
            browser.actor(request), project_id, trace_id, environment_id, unscoped
        )

    @router.get("/api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans/{span_id}")
    def get_current_span(
        project_id: ResourceId,
        trace_id: ResourceId,
        span_id: ResourceId,
        request: Request,
        environment_id: str | None = None,
        unscoped: bool = False,
    ) -> IngestSpan:
        if not has_evidence_scope(environment_id, unscoped):
            raise HTTPException(status_code=422, detail="Choose one evidence scope")
        return evidence.current_span(
            browser.actor(request), project_id, trace_id, span_id, environment_id, unscoped
        )

    @router.get("/api/v1/projects/{project_id}/evidence/traces/{trace_id}/revisions/{revision}")
    def get_trace_revision(
        project_id: ResourceId,
        trace_id: ResourceId,
        revision: int,
        request: Request,
        environment_id: str | None = None,
        unscoped: bool = False,
    ) -> IngestTrace:
        if not has_evidence_scope(environment_id, unscoped):
            raise HTTPException(status_code=422, detail="Choose one evidence scope")
        return evidence.trace_revision(
            browser.actor(request), project_id, trace_id, revision, environment_id, unscoped
        )

    @router.get(
        "/api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans/{span_id}/versions/{version}"
    )
    def get_span_version(
        project_id: ResourceId,
        trace_id: ResourceId,
        span_id: ResourceId,
        version: str,
        request: Request,
        environment_id: str | None = None,
        unscoped: bool = False,
    ) -> IngestSpan:
        if not has_evidence_scope(environment_id, unscoped):
            raise HTTPException(status_code=422, detail="Choose one evidence scope")
        return evidence.span_version(
            browser.actor(request), project_id, trace_id, span_id, version, environment_id, unscoped
        )

    @router.get(
        "/api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans",
    )
    def list_spans(
        project_id: ResourceId,
        trace_id: ResourceId,
        request: Request,
        limit: int = 50,
        after: Cursor = None,
        environment_id: str | None = None,
        unscoped: bool = False,
    ) -> list[SpanSummary]:
        if not has_evidence_scope(environment_id, unscoped):
            raise HTTPException(status_code=422, detail="Choose one evidence scope")
        return evidence.spans(
            browser.actor(request), project_id, trace_id, limit, after, environment_id, unscoped
        )

    return router

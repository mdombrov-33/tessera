"""HTTP adapter for native Evidence ingestion and reads."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from tessera_backend.api.browser_session import BrowserSession
from tessera_backend.domains.evidence.contracts import EvaluationSnapshot
from tessera_backend.domains.evidence.ingestion_contract import IngestBatch
from tessera_backend.domains.evidence.service import EvidenceService
from tessera_backend.domains.evidence.snapshots import CreateSnapshot, SnapshotService
from tessera_backend.domains.identity.service import IdentityService


def evidence_router(
    evidence: EvidenceService, identity: IdentityService, browser: BrowserSession
) -> APIRouter:
    router = APIRouter()
    snapshots = SnapshotService(evidence.engine)

    @router.post("/api/v1/projects/{project_id}/evidence/snapshots")
    def create_snapshot(
        project_id: str, body: CreateSnapshot, request: Request
    ) -> EvaluationSnapshot:
        actor = browser.require_csrf(request)
        if not identity.can_access_project(actor, project_id):
            raise HTTPException(status_code=404, detail="Project not found")
        try:
            return snapshots.create(project_id, body)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail="Invalid selection") from exc

    @router.get("/api/v1/projects/{project_id}/evidence/snapshots/{snapshot_id}")
    def read_snapshot(project_id: str, snapshot_id: str, request: Request) -> EvaluationSnapshot:
        if not identity.can_access_project(browser.actor(request), project_id):
            raise HTTPException(status_code=404, detail="Project not found")
        snapshot = snapshots.read(project_id, snapshot_id)
        if snapshot is None:
            raise HTTPException(status_code=404, detail="Snapshot not found")
        return snapshot

    @router.post("/api/v1/projects/{project_id}/ingestion-credentials")
    def create_ingestion_credential(project_id: str, request: Request) -> dict[str, str]:
        try:
            credential_id, token = evidence.create_credential(
                browser.require_csrf(request), project_id
            )
        except PermissionError as exc:
            raise HTTPException(status_code=404, detail="Project not found") from exc
        return {"id": credential_id, "token": token}

    @router.delete("/api/v1/projects/{project_id}/ingestion-credentials/{credential_id}")
    def delete_ingestion_credential(
        project_id: str, credential_id: str, request: Request
    ) -> dict[str, str]:
        try:
            evidence.revoke_credential(browser.require_csrf(request), project_id, credential_id)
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

    @router.post(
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

    @router.get("/api/v1/projects/{project_id}/evidence/traces")
    def list_traces(
        project_id: str, request: Request, limit: int = 50, after: str | None = None
    ) -> list[dict[str, object]]:
        if not identity.can_access_project(browser.actor(request), project_id):
            raise HTTPException(status_code=404, detail="Project not found")
        if not 1 <= limit <= 100:
            raise HTTPException(status_code=422, detail="Invalid limit")
        return evidence.read(project_id, limit, after)

    @router.get("/api/v1/projects/{project_id}/evidence/traces/{trace_id}/revisions/{revision}")
    def get_trace_revision(
        project_id: str, trace_id: str, revision: int, request: Request
    ) -> dict[str, object]:
        if not identity.can_access_project(browser.actor(request), project_id):
            raise HTTPException(status_code=404, detail="Project not found")
        result = evidence.trace_revision(project_id, trace_id, revision)
        if result is None:
            raise HTTPException(status_code=404, detail="Trace revision not found")
        return result

    @router.get(
        "/api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans/{span_id}/versions/{version}"
    )
    def get_span_version(
        project_id: str, trace_id: str, span_id: str, version: str, request: Request
    ) -> dict[str, object]:
        if not identity.can_access_project(browser.actor(request), project_id):
            raise HTTPException(status_code=404, detail="Project not found")
        result = evidence.span_version(project_id, trace_id, span_id, version)
        if result is None:
            raise HTTPException(status_code=404, detail="Span version not found")
        return result

    @router.get("/api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans")
    def list_spans(
        project_id: str,
        trace_id: str,
        request: Request,
        limit: int = 50,
        after: str | None = None,
    ) -> list[dict[str, object]]:
        if not identity.can_access_project(browser.actor(request), project_id):
            raise HTTPException(status_code=404, detail="Project not found")
        if not 1 <= limit <= 100:
            raise HTTPException(status_code=422, detail="Invalid limit")
        return evidence.spans(project_id, trace_id, limit, after)

    return router

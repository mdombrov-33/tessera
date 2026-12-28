"""OTLP/HTTP protobuf trace adapter."""

import zlib

from fastapi import APIRouter, HTTPException, Request
from google.protobuf.message import DecodeError
from google.rpc.status_pb2 import Status  # type: ignore[import-untyped]
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
    ExportTraceServiceResponse,
)
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.responses import Response

from tessera_backend.api.browser_session import BrowserSession
from tessera_backend.domains.evidence.otlp import OtlpService
from tessera_backend.domains.evidence.otlp_mapping import normalize
from tessera_backend.domains.identity.errors import InvalidCredential

OTLP_PATH = "/api/v1/projects/{project_id}/otlp/v1/traces"
MAX_BYTES = 262144


class OtlpDiagnostics(BaseModel):
    mapping_version: str
    kind: int
    status: int
    status_name: str
    excluded_categories: list[str]
    observed_capabilities: list[str]
    unobserved_capabilities: list[str]


def failure(code: int, rpc_code: int, message: str) -> Response:
    return Response(
        Status(code=rpc_code, message=message).SerializeToString(),
        status_code=code,
        media_type="application/x-protobuf",
    )


def otlp_router(service: OtlpService, browser: BrowserSession) -> APIRouter:
    router = APIRouter()

    @router.post(
        OTLP_PATH,
        response_class=Response,
        responses={
            200: {
                "content": {
                    "application/x-protobuf": {"schema": {"type": "string", "format": "binary"}}
                }
            },
        },
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {
                    "application/x-protobuf": {"schema": {"type": "string", "format": "binary"}}
                },
            }
        },
    )
    async def ingest(project_id: str, request: Request) -> Response:
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token:
            return failure(401, 16, "Invalid credential")
        if (
            request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
            != "application/x-protobuf"
        ):
            return failure(415, 3, "Unsupported content type")
        encoding = request.headers.get("content-encoding", "identity").lower()
        if encoding not in {"identity", "gzip"}:
            return failure(415, 3, "Unsupported content encoding")
        body = bytearray()
        async for part in request.stream():
            if len(body) + len(part) > MAX_BYTES:
                return failure(413, 8, "Request too large")
            body.extend(part)
        try:
            if encoding == "gzip":
                inflater = zlib.decompressobj(16 + zlib.MAX_WBITS)
                data = inflater.decompress(bytes(body), MAX_BYTES + 1)
                if len(data) > MAX_BYTES or inflater.unconsumed_tail:
                    return failure(413, 8, "Request too large")
                if not inflater.eof or inflater.unused_data:
                    return failure(400, 3, "Invalid compressed request")
            else:
                data = bytes(body)
            parsed = ExportTraceServiceRequest()
            parsed.ParseFromString(data)
            spans, rejected = normalize(parsed)
        except DecodeError, ValueError, zlib.error:
            return failure(400, 3, "Invalid request")
        try:
            rejected += await run_in_threadpool(service.ingest, project_id, token, spans)
        except InvalidCredential:
            return failure(401, 16, "Invalid credential")
        response = ExportTraceServiceResponse()
        if rejected:
            response.partial_success.rejected_spans = rejected
            response.partial_success.error_message = "Some spans were invalid or conflicted"
        return Response(response.SerializeToString(), media_type="application/x-protobuf")

    @router.get(
        "/api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans/{span_id}/diagnostics"
    )
    def diagnostics(
        project_id: str,
        trace_id: str,
        span_id: str,
        request: Request,
        environment_id: str | None = None,
        unscoped: bool = False,
    ) -> OtlpDiagnostics:
        if unscoped == (environment_id is not None):
            raise HTTPException(status_code=422, detail="Choose one evidence scope")
        result = service.diagnostics(
            browser.actor(request), project_id, trace_id, span_id, environment_id, unscoped
        )
        if result is None:
            raise HTTPException(status_code=404, detail="Diagnostics not found")
        return OtlpDiagnostics.model_validate(result)

    return router

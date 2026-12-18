"""Privacy-preserving normalization of OTLP span metadata.

Only predefined operation values are interpreted. All other attribute values,
names, resource data, event data and status messages are discarded.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
from pydantic import ValidationError

from tessera_backend.domains.evidence.ingestion_contract import IngestSpan

MAPPING_VERSION = "otlp-traces-v1"
MAX_SPANS = 100
_OPERATIONS = {
    "chat": "generation",
    "generate_content": "generation",
    "text_completion": "generation",
    "embeddings": "generation",
    "execute_tool": "tool",
    "retrieval": "retrieval",
}


@dataclass(frozen=True)
class NormalizedSpan:
    span: IngestSpan
    kind: int
    status: int
    excluded_categories: tuple[str, ...]


def _timestamp(nanos: int) -> datetime | None:
    if not nanos:
        return None
    return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=nanos // 1000)


def normalize(request: ExportTraceServiceRequest) -> tuple[list[NormalizedSpan], int]:
    """Return valid spans and a rejection count; never include arbitrary values."""
    items: list[NormalizedSpan] = []
    rejected = 0
    count = sum(
        len(scope.spans) for resource in request.resource_spans for scope in resource.scope_spans
    )
    if count > MAX_SPANS:
        raise ValueError("too many spans")
    for resource in request.resource_spans:
        for scope in resource.scope_spans:
            for span in scope.spans:
                try:
                    if (
                        len(span.trace_id) != 16
                        or not any(span.trace_id)
                        or len(span.span_id) != 8
                        or not any(span.span_id)
                        or (
                            span.parent_span_id
                            and (len(span.parent_span_id) != 8 or not any(span.parent_span_id))
                        )
                    ):
                        raise ValueError("invalid identity")
                    operation = next(
                        (
                            attr.value.string_value
                            for attr in span.attributes
                            if attr.key == "gen_ai.operation.name"
                            and attr.value.WhichOneof("value") == "string_value"
                        ),
                        "",
                    )
                    semantic_type = _OPERATIONS.get(operation)
                    exclusions = set()
                    if span.name:
                        exclusions.add("span_name")
                    if resource.resource.attributes:
                        exclusions.add("resource_attributes")
                    if scope.scope.attributes:
                        exclusions.add("scope_attributes")
                    if span.attributes:
                        exclusions.add("span_attributes")
                    if span.events:
                        exclusions.add("events")
                    if span.links:
                        exclusions.add("links")
                    if span.status.message:
                        exclusions.add("status_message")
                    if span.trace_state:
                        exclusions.add("trace_state")
                    if (
                        span.dropped_attributes_count
                        or span.dropped_events_count
                        or span.dropped_links_count
                    ):
                        exclusions.add("source_dropped_data")
                    if (
                        resource.schema_url
                        or scope.schema_url
                        or scope.scope.name
                        or scope.scope.version
                    ):
                        exclusions.add("instrumentation_metadata")
                    item = IngestSpan(
                        id=span.span_id.hex(),
                        trace_id=span.trace_id.hex(),
                        name=semantic_type or "span",
                        parent_id=span.parent_span_id.hex() if span.parent_span_id else None,
                        semantic_type=semantic_type,
                        started_at=_timestamp(span.start_time_unix_nano),
                        ended_at=_timestamp(span.end_time_unix_nano),
                    )
                    items.append(
                        NormalizedSpan(item, span.kind, span.status.code, tuple(sorted(exclusions)))
                    )
                except ValueError, OverflowError, ValidationError:
                    rejected += 1
    return items, rejected

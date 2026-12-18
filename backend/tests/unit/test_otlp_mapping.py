import pytest
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

from tessera_backend.domains.evidence.otlp_mapping import MAX_SPANS, normalize


def test_mapping_only_retains_allowlisted_metadata() -> None:
    request = ExportTraceServiceRequest()
    group = request.resource_spans.add()
    group.resource.attributes.add(key="password").value.string_value = "resource-secret"
    span = group.scope_spans.add().spans.add(
        trace_id=b"t" * 16, span_id=b"s" * 8, name="secret prompt", kind=1
    )
    span.attributes.add(key="gen_ai.operation.name").value.string_value = "chat"
    span.attributes.add(key="unknown-secret").value.string_value = "attribute-secret"
    span.events.add(name="event-secret")
    items, rejected = normalize(request)
    assert rejected == 0
    assert len(items) == 1
    assert items[0].span.semantic_type == "generation"
    assert items[0].span.name == "generation"
    assert items[0].excluded_categories == (
        "events",
        "resource_attributes",
        "span_attributes",
        "span_name",
    )
    assert "secret" not in repr(items)


def test_invalid_identity_is_counted_and_unknown_operation_is_generic() -> None:
    request = ExportTraceServiceRequest()
    spans = request.resource_spans.add().scope_spans.add().spans
    spans.add(trace_id=b"t" * 16, span_id=b"s" * 8).attributes.add(
        key="gen_ai.operation.name"
    ).value.string_value = "unknown"
    spans.add(trace_id=b"bad", span_id=b"s" * 8)
    items, rejected = normalize(request)
    assert rejected == 1
    assert len(items) == 1
    assert items[0].span.semantic_type is None


def test_span_count_is_bounded() -> None:
    request = ExportTraceServiceRequest()
    spans = request.resource_spans.add().scope_spans.add().spans
    for _ in range(MAX_SPANS + 1):
        spans.add()
    with pytest.raises(ValueError, match="too many spans"):
        normalize(request)


@pytest.mark.parametrize(
    ("operation", "expected"),
    [("chat", "generation"), ("execute_tool", "tool"), ("retrieval", "retrieval")],
)
def test_operations_are_observed_per_span(operation: str, expected: str) -> None:
    request = ExportTraceServiceRequest()
    for trace_id in (b"a" * 16, b"b" * 16):
        span = (
            request.resource_spans.add()
            .scope_spans.add()
            .spans.add(trace_id=trace_id, span_id=b"c" * 8, parent_span_id=b"d" * 8)
        )
        span.attributes.add(key="gen_ai.operation.name").value.string_value = operation
    items, rejected = normalize(request)
    assert rejected == 0
    assert len(items) == 2
    assert all(item.span.semantic_type == expected for item in items)
    assert all(item.span.parent_id == (b"d" * 8).hex() for item in items)

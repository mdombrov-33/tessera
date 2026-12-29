"""Native ingestion and retained evidence contracts."""

import math
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    Field,
    JsonValue,
    StrictStr,
    WithJsonSchema,
    model_validator,
)

from tessera_backend.domains.evidence.contracts import Contract, Identifier

MAX_TRACE_REVISION = 2147483647
# PostgreSQL text keys cannot contain NUL. Other metadata retains its existing contract.
StoredIdentifier = Annotated[Identifier, Field(pattern=r"^[^\s\x00](?:[^\n\x00]*[^\s\x00])?$")]


def bounded_json(value: JsonValue) -> JsonValue:
    pending = [(value, 0)]
    count = 0
    while pending:
        item, depth = pending.pop()
        count += 1
        if depth > 8 or count > 1024:
            raise ValueError("Structured value too complex")
        if isinstance(item, dict):
            pending.extend((child, depth + 1) for child in item.values())
        elif isinstance(item, list):
            pending.extend((child, depth + 1) for child in item)
        elif isinstance(item, float) and not math.isfinite(item):
            raise ValueError("Non-finite value")
    return value


Text = Annotated[StrictStr, Field(max_length=32768)]
Structured = Annotated[JsonValue, AfterValidator(bounded_json), WithJsonSchema({})]


class Message(Contract):
    role: StoredIdentifier
    text: Text
    name: StoredIdentifier | None = None


class Passage(Contract):
    text: Text
    source: StoredIdentifier | None = None


class TraceContent(Contract):
    request: Text | None = None
    reply: Text | None = None
    redacted: bool = False


class OperationContent(Contract):
    redacted: bool = False
    status: Literal["succeeded", "failed", "running", "cancelled"] | None = None
    error: Text | None = None
    links: tuple[StoredIdentifier, ...] = Field(default=(), max_length=32)


class Generation(OperationContent):
    kind: Literal["generation"]
    model: StoredIdentifier | None = None
    messages: tuple[Message, ...] | None = Field(default=None, max_length=100)
    output: Text | None = None
    parameters: dict[str, Structured] | None = Field(default=None, max_length=32)
    input_tokens: int | None = Field(default=None, ge=0, strict=True)
    output_tokens: int | None = Field(default=None, ge=0, strict=True)
    finish_reason: StoredIdentifier | None = None


class ToolCall(OperationContent):
    kind: Literal["tool"]
    tool: StoredIdentifier
    arguments: dict[str, Structured] | None = Field(default=None, max_length=64)
    result: Structured = None


class Retrieval(OperationContent):
    kind: Literal["retrieval"]
    query: Text | None = None
    passages: tuple[Passage, ...] | None = Field(default=None, max_length=100)


class CustomOperation(OperationContent):
    kind: Literal["custom"]
    input: Structured = None
    output: Structured = None


class TraceSummary(Contract):
    id: StoredIdentifier
    session_id: StoredIdentifier | None = None
    revision: int = Field(default=1, ge=1, le=MAX_TRACE_REVISION, strict=True)
    outcome: Literal["unknown", "running", "succeeded", "failed", "cancelled"] = "unknown"
    started_at: AwareDatetime | None = None
    ended_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def check_time(self) -> Self:
        if self.started_at and self.ended_at and self.ended_at < self.started_at:
            raise ValueError("end time cannot precede start time")
        return self


class IngestTrace(TraceSummary):
    content: TraceContent | None = None


class SpanSummary(Contract):
    id: StoredIdentifier
    trace_id: StoredIdentifier
    name: Identifier
    parent_id: Identifier | None = None
    semantic_type: Identifier | None = None
    started_at: AwareDatetime | None = None
    ended_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def check_values(self) -> Self:
        if self.parent_id == self.id:
            raise ValueError("a span cannot be its own parent")
        if self.started_at and self.ended_at and self.ended_at < self.started_at:
            raise ValueError("end time cannot precede start time")
        return self


class IngestSpan(SpanSummary):
    content: (
        Annotated[Generation | ToolCall | Retrieval | CustomOperation, Field(discriminator="kind")]
        | None
    ) = None


class IngestBatch(Contract):
    traces: tuple[IngestTrace, ...] = Field(default=(), max_length=100)
    spans: tuple[IngestSpan, ...] = Field(default=(), max_length=100)

    @model_validator(mode="after")
    def check_records(self) -> Self:
        raw = self.model_dump_json(exclude_unset=True)
        if len(raw.encode()) > 262144 or r"\u0000" in raw:
            raise ValueError("Invalid evidence content")
        if not self.traces and not self.spans:
            raise ValueError("batch must contain at least one record")
        trace_ids = [trace.id for trace in self.traces]
        span_ids = [(span.trace_id, span.id) for span in self.spans]
        if len(trace_ids) != len(set(trace_ids)) or len(span_ids) != len(set(span_ids)):
            raise ValueError("batch contains duplicate record IDs")
        return self

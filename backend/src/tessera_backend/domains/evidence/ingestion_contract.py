"""Strict metadata-only input for the first native ingestion API."""

from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from tessera_backend.domains.evidence.contracts import Contract, Identifier

MAX_TRACE_REVISION = 2147483647
# PostgreSQL text keys cannot contain NUL. Other metadata retains its existing contract.
StoredIdentifier = Annotated[Identifier, Field(pattern=r"^[^\s\x00](?:[^\n\x00]*[^\s\x00])?$")]


class IngestTrace(Contract):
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


class IngestSpan(Contract):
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


class IngestBatch(Contract):
    traces: tuple[IngestTrace, ...] = Field(default=(), max_length=100)
    spans: tuple[IngestSpan, ...] = Field(default=(), max_length=100)

    @model_validator(mode="after")
    def check_records(self) -> Self:
        if not self.traces and not self.spans:
            raise ValueError("batch must contain at least one record")
        trace_ids = [trace.id for trace in self.traces]
        span_ids = [(span.trace_id, span.id) for span in self.spans]
        if len(trace_ids) != len(set(trace_ids)) or len(span_ids) != len(set(span_ids)):
            raise ValueError("batch contains duplicate record IDs")
        return self

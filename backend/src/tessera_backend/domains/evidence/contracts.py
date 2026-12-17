from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, JsonValue, model_validator

Identifier = Annotated[str, Field(min_length=1, max_length=255, pattern=r"^\S(?:.*\S)?$")]
Attributes = dict[str, JsonValue]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceIdentity(Contract):
    namespace: Identifier
    trace_id: Identifier | None = None
    span_id: Identifier | None = None
    record_id: Identifier | None = None

    @model_validator(mode="after")
    def span_requires_trace(self) -> Self:
        if self.span_id is not None and self.trace_id is None:
            raise ValueError("a source span ID requires its source trace ID")
        if self.trace_id is None and self.record_id is None:
            raise ValueError("a source identity needs a trace or record ID")
        return self


class Reference(Contract):
    project_id: Identifier
    kind: Literal["session", "trace", "span", "artifact"]
    id: Identifier
    trace_id: Identifier | None = None

    @model_validator(mode="after")
    def span_needs_trace(self) -> Self:
        if (self.kind == "span") != (self.trace_id is not None):
            raise ValueError("only span references require a trace ID")
        return self


class ScopedResource(Contract):
    project_id: Identifier
    id: Identifier


class Session(Contract):
    project_id: Identifier
    id: Identifier
    source: SourceIdentity | None = None
    attributes: Attributes = Field(default_factory=dict)


class Trace(Contract):
    project_id: Identifier
    id: Identifier
    session: Reference | None = None
    source: SourceIdentity | None = None
    outcome: Literal["unknown", "running", "succeeded", "failed", "cancelled"] = "unknown"
    started_at: AwareDatetime | None = None
    ended_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def check_scope_and_time(self) -> Self:
        if self.session and (
            self.session.kind != "session" or self.session.project_id != self.project_id
        ):
            raise ValueError("session must belong to the trace project")
        _check_time_order(self.started_at, self.ended_at)
        return self


class Event(Contract):
    name: Identifier
    timestamp: AwareDatetime
    attributes: Attributes = Field(default_factory=dict)


class Link(Contract):
    relationship: Identifier
    target: Reference
    attributes: Attributes = Field(default_factory=dict)


class Span(Contract):
    project_id: Identifier
    trace_id: Identifier
    id: Identifier
    name: Identifier
    parent: Reference | None = None
    semantic_type: Identifier | None = None
    source: SourceIdentity | None = None
    application: ScopedResource | None = None
    component: ScopedResource | None = None
    started_at: AwareDatetime | None = None
    ended_at: AwareDatetime | None = None
    attributes: Attributes = Field(default_factory=dict)
    events: tuple[Event, ...] = ()
    links: tuple[Link, ...] = ()

    @model_validator(mode="after")
    def check_scope_and_time(self) -> Self:
        if self.parent and (
            self.parent.kind != "span"
            or self.parent.project_id != self.project_id
            or self.parent.trace_id != self.trace_id
            or self.parent.id == self.id
        ):
            raise ValueError("parent must be a different span in the same trace and project")
        if any(
            resource and resource.project_id != self.project_id
            for resource in (self.application, self.component)
        ):
            raise ValueError("span resources must belong to its project")
        if any(link.target.project_id != self.project_id for link in self.links):
            raise ValueError("link targets must belong to the span project")
        _check_time_order(self.started_at, self.ended_at)
        return self


def _check_time_order(start: AwareDatetime | None, end: AwareDatetime | None) -> None:
    if start is not None and end is not None and end < start:
        raise ValueError("end time cannot precede start time")


class TraceEvidence(Contract):
    trace: Trace
    session: Session | None = None
    spans: tuple[Span, ...] = ()

    @model_validator(mode="after")
    def check_references(self) -> Self:
        if self.session and (
            self.trace.session is None
            or self.session.project_id != self.trace.project_id
            or self.session.id != self.trace.session.id
        ):
            raise ValueError("session does not match the trace reference")
        ids: set[str] = set()
        for span in self.spans:
            if span.project_id != self.trace.project_id or span.trace_id != self.trace.id:
                raise ValueError("span does not belong to the trace")
            if span.id in ids:
                raise ValueError("duplicate span ID in trace")
            ids.add(span.id)
        return self


class Availability(Contract):
    state: Literal["available", "unavailable", "unknown"]
    reason: Literal["not_captured", "redacted", "deleted"] | None = None

    @model_validator(mode="after")
    def check_reason(self) -> Self:
        if self.reason is not None and self.state != "unavailable":
            raise ValueError("a reason applies only to unavailable evidence")
        return self


class EvidenceVersion(Contract):
    target: Reference
    version_id: Identifier
    availability: Availability


class ProvenanceReference(Contract):
    kind: Identifier
    resource_id: Identifier
    version_id: Identifier | None = None


class EvaluationSnapshot(Contract):
    schema_version: Literal[1]
    project_id: Identifier
    id: Identifier
    target: Reference
    evidence: tuple[EvidenceVersion, ...]
    provenance: tuple[ProvenanceReference, ...] = ()

    @model_validator(mode="after")
    def check_project_scope(self) -> Self:
        if self.target.project_id != self.project_id or any(
            item.target.project_id != self.project_id for item in self.evidence
        ):
            raise ValueError("snapshot target and evidence must belong to its project")
        return self

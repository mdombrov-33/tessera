import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from tessera_backend.domains.evidence.contracts import (
    Availability,
    EvaluationSnapshot,
    Reference,
    Session,
    SourceIdentity,
    Span,
    Trace,
    TraceEvidence,
)

FIXTURE = Path(__file__).parents[1] / "fixtures/evidence/snapshot-v1.json"


def test_trace_round_trip_preserves_partial_and_custom_evidence() -> None:
    raw = {
        "trace": {
            "project_id": "p",
            "id": "t",
            "session": {"project_id": "p", "kind": "session", "id": "s"},
            "source": {"namespace": "otel", "trace_id": "external-trace"},
            "outcome": "succeeded",
        },
        "session": {"project_id": "p", "id": "s"},
        "spans": [
            {
                "project_id": "p",
                "trace_id": "t",
                "id": "retrieve",
                "name": "retrieve",
                "parent": {"project_id": "p", "kind": "span", "trace_id": "t", "id": "missing"},
                "source": {
                    "namespace": "otel",
                    "trace_id": "external-trace",
                    "span_id": "external-span",
                },
            },
            {
                "project_id": "p",
                "trace_id": "t",
                "id": "model",
                "name": "model",
                "semantic_type": "vendor.custom",
                "attributes": {"custom": [1, "x"]},
                "events": [
                    {
                        "name": "started",
                        "timestamp": "2026-01-01T00:00:00Z",
                        "attributes": {"count": 1},
                    }
                ],
                "links": [
                    {
                        "relationship": "related",
                        "target": {
                            "project_id": "p",
                            "kind": "span",
                            "trace_id": "other",
                            "id": "remote",
                        },
                    }
                ],
            },
        ],
    }
    record = TraceEvidence.model_validate(raw)
    restored = TraceEvidence.model_validate_json(record.model_dump_json())
    assert restored == record
    assert restored.spans[0].parent is not None
    assert restored.spans[0].parent.id == "missing"
    assert restored.spans[1].semantic_type == "vendor.custom"
    assert restored.spans[1].links[0].target.trace_id == "other"


def test_standalone_and_session_reference_without_loaded_session() -> None:
    standalone = TraceEvidence(trace=Trace(project_id="p", id="t"))
    assert standalone.trace.session is None
    trace = Trace(project_id="p", id="t", session=Reference(project_id="p", kind="session", id="s"))
    assert TraceEvidence(trace=trace).session is None
    with pytest.raises(ValidationError):
        TraceEvidence(trace=trace, session=Session(project_id="p", id="wrong"))


def test_scope_and_identity_validation() -> None:
    with pytest.raises(ValidationError):
        Trace(project_id="p", id="t", session=Reference(project_id="other", kind="session", id="s"))
    with pytest.raises(ValidationError):
        TraceEvidence(
            trace=Trace(project_id="p", id="t"),
            spans=(Span(project_id="p", trace_id="other", id="s", name="x"),),
        )
    with pytest.raises(ValidationError):
        SourceIdentity(namespace="otel", span_id="span")
    with pytest.raises(ValidationError):
        Span(
            project_id="p",
            trace_id="t",
            id="s",
            name="x",
            parent=Reference(project_id="p", kind="span", trace_id="other", id="parent"),
        )


def test_snapshot_version_round_trip_and_fixed_selection() -> None:
    raw = FIXTURE.read_text()
    snapshot = EvaluationSnapshot.model_validate_json(raw)
    assert EvaluationSnapshot.model_validate_json(snapshot.model_dump_json()) == snapshot
    assert snapshot.provenance[0].version_id is None
    assert snapshot.evidence[1].availability.reason == "not_captured"
    with pytest.raises(ValidationError):
        snapshot.id = "changed"
    new_snapshot = snapshot.model_copy(
        update={"id": "snapshot-2", "evidence": snapshot.evidence[:1]}
    )
    assert len(snapshot.evidence) == 2
    assert len(new_snapshot.evidence) == 1
    unsupported = json.loads(raw)
    unsupported["schema_version"] = 2
    with pytest.raises(ValidationError):
        EvaluationSnapshot.model_validate(unsupported)


def test_availability_is_independent_of_outcome_and_verdict() -> None:
    trace = Trace(project_id="p", id="t", outcome="succeeded")
    assert trace.outcome == "succeeded"
    assert Availability(state="unavailable", reason="deleted").state == "unavailable"
    assert Availability(state="unknown").reason is None
    with pytest.raises(ValidationError):
        Availability(state="available", reason="redacted")
    assert "verdict" not in trace.model_dump()


def test_snapshot_rejects_evidence_from_another_project() -> None:
    data = json.loads(FIXTURE.read_text())
    data["evidence"][0]["target"]["project_id"] = "other-project"
    with pytest.raises(ValidationError, match="snapshot target and evidence"):
        EvaluationSnapshot.model_validate(data)

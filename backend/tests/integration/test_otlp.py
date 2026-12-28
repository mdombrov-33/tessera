import gzip
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from google.rpc.status_pb2 import Status  # type: ignore[import-untyped]
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
    ExportTraceServiceResponse,
)
from opentelemetry.proto.trace.v1.trace_pb2 import Span
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from test_identity import identity_database as identity_database

from tessera_backend.api.app import create_app
from tessera_backend.domains.evidence.models import StoredOtlpProvenance, StoredSpan
from tessera_backend.domains.identity.credentials import IngestionCredentialService
from tessera_backend.domains.identity.service import IdentityService


def test_otlp_environment_binding_rejects_unscoped_replay(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        scoped = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        ).json()["token"]
        legacy = client.post(base + "/ingestion-credentials").json()["token"]
        payload = ExportTraceServiceRequest()
        payload.resource_spans.add().scope_spans.add().spans.add(
            trace_id=b"e" * 16, span_id=b"s" * 8
        )

        def export(token: str) -> ExportTraceServiceResponse:
            response = client.post(
                base + "/otlp/v1/traces",
                content=payload.SerializeToString(),
                headers={
                    "Authorization": "Bearer " + token,
                    "Content-Type": "application/x-protobuf",
                },
            )
            assert response.status_code == 200
            return ExportTraceServiceResponse.FromString(response.content)

        assert not export(scoped).HasField("partial_success")
        assert export(legacy).partial_success.rejected_spans == 1
        traces = client.get(
            base + "/evidence/traces", params={"environment_id": owner.environment_id}
        ).json()
        assert [trace["id"] for trace in traces] == [(b"e" * 16).hex()]
        diagnostics = (
            base + f"/evidence/traces/{(b'e' * 16).hex()}/spans/{(b's' * 8).hex()}/diagnostics"
        )
        assert (
            client.get(diagnostics, params={"environment_id": owner.environment_id}).status_code
            == 200
        )
        assert client.get(diagnostics, params={"environment_id": "different"}).status_code == 404


def test_otlp_export_retry_diagnostics_and_privacy(
    identity_database: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        credential = client.post(base + "/ingestion-credentials").json()
        headers = {
            "Authorization": "Bearer " + credential["token"],
            "Content-Type": "application/x-protobuf",
        }
        request = ExportTraceServiceRequest()
        span = (
            request.resource_spans.add()
            .scope_spans.add()
            .spans.add(trace_id=b"t" * 16, span_id=b"s" * 8, name="secret prompt")
        )
        span.attributes.add(key="gen_ai.operation.name").value.string_value = "chat"
        span.attributes.add(key="password").value.string_value = "secret password"
        url = base + "/otlp/v1/traces"
        body = request.SerializeToString()
        for _ in range(2):
            response = client.post(url, content=body, headers=headers)
            assert response.status_code == 200
            assert not ExportTraceServiceResponse.FromString(response.content).HasField(
                "partial_success"
            )
        response = client.post(
            url, content=gzip.compress(body), headers=headers | {"Content-Encoding": "gzip"}
        )
        assert response.status_code == 200
        trace_id, span_id = span.trace_id.hex(), span.span_id.hex()
        records = client.get(
            base + f"/evidence/traces/{trace_id}/spans", params={"unscoped": True}
        ).json()
        assert len(records) == 1
        assert "secret" not in str(records)
        diagnostics = client.get(
            base + f"/evidence/traces/{trace_id}/spans/{span_id}/diagnostics",
            params={"unscoped": True},
        ).json()
        assert diagnostics["mapping_version"] == "otlp-traces-v1"
        assert diagnostics["observed_capabilities"] == ["generation"]
        assert "secret" not in str(diagnostics)
        with Session(identity_database) as session:
            saved = session.get(StoredSpan, (owner.project_id, trace_id, span_id))
            provenance = session.get(StoredOtlpProvenance, (owner.project_id, trace_id, span_id))
            assert saved is not None and provenance is not None
            assert "secret" not in repr(saved.metadata_json)
            assert "secret" not in repr(provenance.diagnostics_json)
        target = {"project_id": owner.project_id, "kind": "trace", "id": trace_id}
        selected_span = {
            "project_id": owner.project_id,
            "kind": "span",
            "id": span_id,
            "trace_id": trace_id,
        }
        snapshot = client.post(
            base + "/evidence/snapshots",
            json={"target": target, "evidence": [{"target": selected_span, "version_id": "1"}]},
        ).json()
        late = ExportTraceServiceRequest()
        late.resource_spans.add().scope_spans.add().spans.add(trace_id=b"t" * 16, span_id=b"p" * 8)
        assert (
            client.post(url, content=late.SerializeToString(), headers=headers).status_code == 200
        )
        assert client.get(base + "/evidence/snapshots/" + snapshot["id"]).json() == snapshot
        other = IdentityService(identity_database).create_project(
            owner.actor_id, owner.workspace_id, "other"
        )
        assert (
            client.post(
                f"/api/v1/projects/{other}/otlp/v1/traces", content=body, headers=headers
            ).status_code
            == 401
        )
        assert (
            client.get(
                f"/api/v1/projects/{other}/evidence/traces/{trace_id}/spans/{span_id}/diagnostics",
                params={"unscoped": True},
            ).status_code
            == 404
        )
        malformed = client.post(url, content=b"\xff", headers=headers)
        assert malformed.status_code == 400
        assert malformed.headers["content-type"] == "application/x-protobuf"
        assert Status.FromString(malformed.content).code == 3
        invalid = (
            request.resource_spans[0]
            .scope_spans[0]
            .spans.add(trace_id=b"invalid", span_id=b"i" * 8)
        )
        partial = client.post(url, content=request.SerializeToString(), headers=headers)
        decoded = ExportTraceServiceResponse.FromString(partial.content)
        assert decoded.partial_success.rejected_spans == 1
        invalid.trace_id = b"t" * 16
        invalid.span_id = b"s" * 8
        invalid.kind = Span.SPAN_KIND_SERVER
        conflict = client.post(url, content=request.SerializeToString(), headers=headers)
        assert (
            ExportTraceServiceResponse.FromString(conflict.content).partial_success.rejected_spans
            == 1
        )
        assert client.post(url, content=b"x" * 262145, headers=headers).status_code == 413
        assert (
            client.post(
                url,
                content=gzip.compress(b"x" * 262145),
                headers=headers | {"Content-Encoding": "gzip"},
            ).status_code
            == 413
        )
        assert (
            client.post(
                url, content=body, headers=headers | {"Content-Type": "application/json"}
            ).status_code
            == 415
        )
        client.delete(base + "/ingestion-credentials/" + credential["id"])
        assert client.post(url, content=body, headers=headers).status_code == 401
    logs = capsys.readouterr().err
    assert "request_completed" in logs
    assert "secret prompt" not in logs
    assert "secret password" not in logs
    assert credential["token"] not in logs


def test_otlp_concurrent_retries_and_native_identity_collision(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(base + "/ingestion-credentials").json()["token"]
        headers = {"Authorization": "Bearer " + token, "Content-Type": "application/x-protobuf"}
        request = ExportTraceServiceRequest()
        request.resource_spans.add().scope_spans.add().spans.add(
            trace_id=b"a" * 16, span_id=b"b" * 8
        )
        payload = request.SerializeToString()
        with ThreadPoolExecutor(max_workers=4) as executor:
            responses = list(
                executor.map(
                    lambda _: client.post(
                        base + "/otlp/v1/traces", content=payload, headers=headers
                    ),
                    range(4),
                )
            )
        assert all(response.status_code == 200 for response in responses)
        assert all(
            not ExportTraceServiceResponse.FromString(response.content).HasField("partial_success")
            for response in responses
        )
        assert (
            len(
                client.get(
                    base + f"/evidence/traces/{(b'a' * 16).hex()}/spans", params={"unscoped": True}
                ).json()
            )
            == 1
        )

        native_trace = (b"n" * 16).hex()
        assert (
            client.post(
                base + "/evidence/ingest",
                headers={"Authorization": "Bearer " + token},
                json={"traces": [{"id": native_trace}]},
            ).status_code
            == 200
        )
        request.resource_spans[0].scope_spans[0].spans[0].trace_id = b"n" * 16
        response = client.post(
            base + "/otlp/v1/traces", content=request.SerializeToString(), headers=headers
        )
        assert (
            ExportTraceServiceResponse.FromString(response.content).partial_success.rejected_spans
            == 1
        )
        assert (
            client.get(
                base + f"/evidence/traces/{native_trace}/spans", params={"unscoped": True}
            ).json()
            == []
        )


def test_shared_otlp_requires_scoped_credential_and_member_session(
    identity_database: Engine,
) -> None:
    identity = IdentityService(identity_database)
    owner = identity.personal_owner()
    identity.bootstrap_shared_owner("owner@example.test", "correct horse battery staple")
    _, token = IngestionCredentialService(identity_database).create(
        owner.actor_id, owner.project_id
    )
    app = create_app(
        identity_engine=identity_database, mode="shared", public_origin="https://example.test"
    )
    request = ExportTraceServiceRequest()
    request.resource_spans.add().scope_spans.add().spans.add(trace_id=b"t" * 16, span_id=b"s" * 8)
    base = f"/api/v1/projects/{owner.project_id}"
    diagnostics = (
        base + f"/evidence/traces/{(b't' * 16).hex()}/spans/{(b's' * 8).hex()}/diagnostics"
    )
    with TestClient(app, base_url="https://example.test") as client:
        headers = {"Authorization": "Bearer " + token, "Content-Type": "application/x-protobuf"}
        assert (
            client.post(
                base + "/otlp/v1/traces", content=request.SerializeToString(), headers=headers
            ).status_code
            == 200
        )
        assert (
            client.get(diagnostics, headers=headers, params={"unscoped": True}).status_code == 401
        )
        assert (
            client.post(
                "/identity/login",
                headers={"Origin": "https://example.test"},
                json={"username": "owner@example.test", "password": "correct horse battery staple"},
            ).status_code
            == 200
        )
        assert client.get(diagnostics, params={"unscoped": True}).status_code == 200

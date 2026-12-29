import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from typing import cast

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from test_identity import identity_database as identity_database

from tessera_backend.api.app import create_app
from tessera_backend.domains.evidence.captures import create_locked_capture
from tessera_backend.domains.evidence.ingestion_contract import IngestBatch
from tessera_backend.domains.evidence.models import StoredExplorerCapture, StoredTrace
from tessera_backend.domains.evidence.service import EvidenceService
from tessera_backend.domains.identity.credentials import IngestionCredentialService
from tessera_backend.domains.identity.projects import lock_project_for_write, require_project_access
from tessera_backend.domains.identity.service import IdentityService


def test_transaction_aware_capture_rolls_back_with_caller(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        ).json()["token"]
        assert (
            client.post(
                base + "/evidence/ingest",
                headers={"Authorization": "Bearer " + token},
                json={"traces": [{"id": "selected"}]},
            ).status_code
            == 200
        )
    with Session(identity_database) as session:
        require_project_access(session, owner.actor_id, owner.project_id)
        assert lock_project_for_write(session, owner.project_id)
        capture_id = create_locked_capture(
            session, owner.project_id, "selected", owner.environment_id
        )
        assert session.get(StoredExplorerCapture, (owner.project_id, capture_id)) is not None
        session.rollback()
    with Session(identity_database) as session:
        assert session.get(StoredExplorerCapture, (owner.project_id, capture_id)) is None


@pytest.mark.skipif(
    os.environ.get("TESSERA_EXPLORE_BROWSER_TEST") != "1",
    reason="Set TESSERA_EXPLORE_BROWSER_TEST=1 with built frontend, Node and Chrome",
)
def test_real_explorer_browser(identity_database: Engine) -> None:
    root = Path(__file__).resolve().parents[3]
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        scoped = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        ).json()["token"]
        legacy = client.post(base + "/ingestion-credentials").json()["token"]
        traces = [
            {"id": f"trace-{i:03}", "session_id": "recorded" if i < 2 else f"session-{i:03}"}
            for i in range(501)
        ]
        spans = [
            {"id": f"span-{i:04}", "trace_id": "trace-500", "name": f"Step {i}"}
            for i in range(1001)
        ]
        spans[0].update(started_at="2026-01-01T00:00:00Z", ended_at="2026-01-01T00:00:01Z")
        spans[1].update(parent_id="span-0000")
        headers = {"Authorization": "Bearer " + scoped}
        for offset in range(0, len(traces), 100):
            batch = {"traces": traces[offset : offset + 100]}
            if offset == 0:
                batch["spans"] = [{"id": "operation", "trace_id": "trace-000", "name": "work"}]
            assert (
                client.post(base + "/evidence/ingest", headers=headers, json=batch).status_code
                == 200
            )
        for offset in range(0, len(spans), 100):
            assert (
                client.post(
                    base + "/evidence/ingest",
                    headers=headers,
                    json={"spans": spans[offset : offset + 100]},
                ).status_code
                == 200
            )
        assert (
            client.post(
                base + "/evidence/ingest",
                headers={"Authorization": "Bearer " + legacy},
                json={"traces": [{"id": "old"}]},
            ).status_code
            == 200
        )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = os.environ | {
        "TESSERA_DATABASE_URL": identity_database.url.render_as_string(hide_password=False).replace(
            "postgresql+psycopg://", "postgresql://"
        ),
        "TESSERA_FRONTEND_DIST": str(root / "frontend/dist"),
        "PYTHONPATH": str(root / "backend/src"),
    }
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "tessera_backend.api.app:create_configured_app",
            "--factory",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--no-access-log",
        ],
        cwd=root / "backend",
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        origin = f"http://127.0.0.1:{port}"
        for _ in range(100):
            try:
                urllib.request.urlopen(origin + "/health/live", timeout=1).close()
                break
            except OSError:
                if process.poll() is not None:
                    raise RuntimeError("Browser test server stopped") from None
                time.sleep(0.1)
        subprocess.run(
            [
                "node",
                str(root / "frontend/tests/explore-real.cjs"),
                origin,
                owner.project_id,
                owner.environment_id,
                scoped,
            ],
            cwd=root / "frontend",
            check=True,
            timeout=90,
        )
    finally:
        process.terminate()
        process.wait(timeout=10)


def test_native_session_identity_is_recorded_and_cannot_be_reassigned(
    identity_database: Engine,
) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(base + "/ingestion-credentials").json()["token"]
        headers = {"Authorization": "Bearer " + token}
        url = base + "/evidence/ingest"
        trace = {"id": "trace", "session_id": "session-a", "outcome": "running"}
        assert client.post(url, json={"traces": [trace]}, headers=headers).status_code == 200
        assert client.post(url, json={"traces": [trace]}, headers=headers).status_code == 200
        assert (
            client.get(base + "/evidence/traces/trace", params={"unscoped": True}).json()[
                "session_id"
            ]
            == "session-a"
        )
        changed = {**trace, "revision": 2, "session_id": "session-b"}
        assert client.post(url, json={"traces": [changed]}, headers=headers).status_code == 409
        assert (
            client.get(
                base + "/evidence/traces/trace/revisions/1", params={"unscoped": True}
            ).json()["session_id"]
            == "session-a"
        )


def test_explorer_filters_and_sessions_apply_before_pagination(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        scoped = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        ).json()["token"]
        legacy = client.post(base + "/ingestion-credentials").json()["token"]

        def ingest(token: str, traces: list[dict[str, str]]) -> None:
            assert (
                client.post(
                    base + "/evidence/ingest",
                    headers={"Authorization": "Bearer " + token},
                    json={"traces": traces},
                ).status_code
                == 200
            )

        ingest(
            scoped,
            [
                {"id": "a", "session_id": "s1"},
                {"id": "b"},
                {"id": "c", "session_id": "s1"},
                {"id": "d", "session_id": "s2"},
            ],
        )
        ingest(legacy, [{"id": "old", "session_id": "s1"}])
        params = {"environment_id": owner.environment_id, "session_id": "s1", "limit": 1}
        url = base + "/evidence/traces"
        assert [t["id"] for t in client.get(url, params=params).json()] == ["a"]
        assert [t["id"] for t in client.get(url, params={**params, "after": "a"}).json()] == ["c"]
        assert client.get(
            base + "/evidence/sessions", params={"environment_id": owner.environment_id}
        ).json() == ["s1", "s2"]
        assert [
            t["id"]
            for t in client.get(
                url,
                params={
                    "environment_id": owner.environment_id,
                    "id_prefix": "c",
                    "outcome": "unknown",
                },
            ).json()
        ] == ["c"]
        assert (
            client.get(
                url, params={"environment_id": owner.environment_id, "id_prefix": "%"}
            ).json()
            == []
        )
        assert [t["id"] for t in client.get(url, params={"unscoped": "true"}).json()] == ["old"]
        assert client.get(url + "/a", params={"unscoped": "true"}).status_code == 404
        assert client.get(url + "/a/spans", params={"unscoped": "true"}).status_code == 404
        assert (
            client.get(url + "/old", params={"environment_id": owner.environment_id}).status_code
            == 404
        )


def test_unscoped_capture_keeps_selected_evidence(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(base + "/ingestion-credentials").json()["token"]
        headers = {"Authorization": "Bearer " + token}
        assert (
            client.post(
                base + "/evidence/ingest",
                headers=headers,
                json={
                    "traces": [{"id": "old"}],
                    "spans": [{"id": "first", "trace_id": "old", "name": "work"}],
                },
            ).status_code
            == 200
        )
        traces = base + "/evidence/traces/old"
        assert client.get(traces + "/spans", params={"unscoped": True}).json()[0]["id"] == "first"
        capture = client.post(traces + "/captures", json={"unscoped": True})
        assert capture.status_code == 200
        assert (
            client.post(
                base + "/evidence/ingest",
                headers=headers,
                json={"spans": [{"id": "later", "trace_id": "old", "name": "work"}]},
            ).status_code
            == 200
        )
        url = traces + "/captures/" + capture.json()["id"]
        assert [s["id"] for s in client.get(url, params={"unscoped": True}).json()["spans"]] == [
            "first"
        ]
        assert client.get(url, params={"environment_id": owner.environment_id}).status_code == 404


def test_environment_bound_credential_isolates_trace_evidence(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        assert (
            client.post(
                base + "/ingestion-credentials", json={"environment_id": "not-an-environment"}
            ).status_code
            == 404
        )
        scoped = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        )
        assert scoped.status_code == 200
        legacy = client.post(base + "/ingestion-credentials")
        scoped_headers = {"Authorization": "Bearer " + scoped.json()["token"]}
        legacy_headers = {"Authorization": "Bearer " + legacy.json()["token"]}
        ingest = base + "/evidence/ingest"
        assert (
            client.post(
                ingest, json={"traces": [{"id": "scoped"}]}, headers=scoped_headers
            ).status_code
            == 200
        )
        assert (
            client.post(
                ingest, json={"traces": [{"id": "old"}]}, headers=legacy_headers
            ).status_code
            == 200
        )
        assert (
            client.post(
                ingest, json={"traces": [{"id": "scoped"}]}, headers=legacy_headers
            ).status_code
            == 409
        )
        assert (
            client.get(
                base + "/evidence/traces/scoped", params={"environment_id": owner.environment_id}
            ).json()["id"]
            == "scoped"
        )
        assert (
            client.get(
                base + "/evidence/traces/old", params={"environment_id": owner.environment_id}
            ).status_code
            == 404
        )
        traces = client.get(
            base + "/evidence/traces", params={"environment_id": owner.environment_id}
        )
        assert [item["id"] for item in traces.json()] == ["scoped"]
        missing = client.get(
            base + "/evidence/traces/old/revisions/1",
            params={"environment_id": owner.environment_id},
        )
        assert missing.status_code == 404


def test_ingestion_http_flow(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        credential = client.post(base + "/ingestion-credentials").json()
        headers = {"Authorization": "Bearer " + credential["token"]}
        ingest = base + "/evidence/ingest"
        batch = {
            "traces": [{"id": "trace"}],
            "spans": [{"id": "child", "trace_id": "trace", "name": "work", "parent_id": "parent"}],
        }
        assert client.post(ingest, json=batch, headers=headers).status_code == 200
        assert client.post(ingest, json=batch, headers=headers).status_code == 200
        assert client.post(ingest, content=b"x" * 262145, headers=headers).status_code == 413
        conflicting_batch = {"traces": [{"id": "new"}, {"id": "trace", "outcome": "failed"}]}
        assert client.post(ingest, json=conflicting_batch, headers=headers).status_code == 409
        assert [
            item["id"]
            for item in client.get(base + "/evidence/traces", params={"unscoped": True}).json()
        ] == ["trace"]
        assert (
            client.post(
                ingest, json={"traces": [{"id": "trace", "outcome": "failed"}]}, headers=headers
            ).status_code
            == 409
        )
        assert (
            client.post(
                ingest, json={"traces": [{"id": "secret", "prompt": "secret"}]}, headers=headers
            ).status_code
            == 422
        )
        assert (
            client.post(
                ingest,
                json={"spans": [{"id": "parent", "trace_id": "trace", "name": "parent"}]},
                headers=headers,
            ).status_code
            == 200
        )
        assert (
            client.get(
                base + "/evidence/traces/trace/spans/child", params={"unscoped": True}
            ).json()["name"]
            == "work"
        )
        assert (
            client.get(
                base + "/evidence/traces/trace/spans/absent", params={"unscoped": True}
            ).status_code
            == 404
        )
        assert (
            len(client.get(base + "/evidence/traces/trace/spans", params={"unscoped": True}).json())
            == 2
        )
        assert client.delete(base + "/ingestion-credentials/" + credential["id"]).status_code == 200
        assert client.post(ingest, json=batch, headers=headers).status_code == 401


def test_shared_authentication_and_project_isolation(identity_database: Engine) -> None:
    identity = IdentityService(identity_database)
    owner = identity.personal_owner()
    identity.bootstrap_shared_owner("owner@example.test", "correct horse battery staple")
    other = identity.create_project(owner.actor_id, owner.workspace_id, "Other")
    invitation = identity.invite(owner.actor_id, owner.project_id)
    identity.accept_invitation(invitation, "reviewer@example.test", "another long password")
    app = create_app(
        identity_engine=identity_database, mode="shared", public_origin="https://example.test"
    )
    with TestClient(app, base_url="https://example.test") as client:
        login = client.post(
            "/identity/login",
            headers={"Origin": "https://example.test"},
            json={"username": "owner@example.test", "password": "correct horse battery staple"},
        )
        csrf = login.json()["csrf_token"]
        browser_headers = {"Origin": "https://example.test", "X-CSRF-Token": csrf}
        base = f"/api/v1/projects/{owner.project_id}"
        assert (
            client.post(
                base + "/ingestion-credentials", headers={"Origin": "https://example.test"}
            ).status_code
            == 403
        )
        credential = client.post(base + "/ingestion-credentials", headers=browser_headers).json()
        token = {"Authorization": "Bearer " + credential["token"]}
        batch = {"traces": [{"id": "t", "session_id": "conversation"}]}
        # Machine requests have no Origin, but must present a key for their own project.
        assert client.post(base + "/evidence/ingest", json=batch, headers=token).status_code == 200
        assert (
            client.post(
                f"/api/v1/projects/{other}/evidence/ingest", json=batch, headers=token
            ).status_code
            == 401
        )
        assert (
            client.post(
                base + "/evidence/ingest",
                json=batch,
                headers={"Origin": "https://evil.test", **token},
            ).status_code
            == 403
        )
    with TestClient(app, base_url="https://example.test") as anonymous:
        assert (
            anonymous.get(base + "/evidence/traces", params={"unscoped": True}).status_code == 401
        )
        assert (
            anonymous.get(
                base + "/evidence/traces/t/revisions/1", headers=token, params={"unscoped": True}
            ).status_code
            == 401
        )
        assert anonymous.get(base + "/evidence/snapshots/missing", headers=token).status_code == 401
        assert anonymous.post(base + "/evidence/ingest", json=batch).status_code == 401
        login = anonymous.post(
            "/identity/login",
            headers={"Origin": "https://example.test"},
            json={"username": "reviewer@example.test", "password": "another long password"},
        )
        member_headers = {
            "Origin": "https://example.test",
            "X-CSRF-Token": login.json()["csrf_token"],
        }
        assert (
            anonymous.get(base + "/evidence/traces", params={"unscoped": True}).status_code == 200
        )
        assert anonymous.get(base + "/evidence/sessions", params={"unscoped": True}).json() == [
            "conversation"
        ]
        assert (
            anonymous.get(
                f"/api/v1/projects/{other}/evidence/sessions", params={"unscoped": True}
            ).status_code
            == 404
        )
        assert [
            trace["id"]
            for trace in anonymous.get(
                base + "/evidence/traces", params={"unscoped": True, "session_id": "conversation"}
            ).json()
        ] == ["t"]
        assert (
            anonymous.get(
                base + "/evidence/traces/t/revisions/1", params={"unscoped": True}
            ).status_code
            == 200
        )
        selection = {
            "target": {"project_id": owner.project_id, "kind": "trace", "id": "t"},
            "evidence": [
                {
                    "target": {"project_id": owner.project_id, "kind": "trace", "id": "t"},
                    "version_id": "1",
                }
            ],
        }
        assert anonymous.post(base + "/evidence/snapshots", json=selection).status_code == 403
        snapshot = anonymous.post(
            base + "/evidence/snapshots", json=selection, headers=member_headers
        )
        assert snapshot.status_code == 200
        assert (
            anonymous.get(base + "/evidence/snapshots/" + snapshot.json()["id"]).status_code == 200
        )
        assert (
            anonymous.get(
                f"/api/v1/projects/{other}/evidence/snapshots/" + snapshot.json()["id"]
            ).status_code
            == 404
        )
        assert (
            anonymous.get(
                f"/api/v1/projects/{other}/evidence/traces/t/revisions/1", params={"unscoped": True}
            ).status_code
            == 404
        )
        assert (
            anonymous.get(
                f"/api/v1/projects/{other}/evidence/traces", params={"unscoped": True}
            ).status_code
            == 404
        )
        assert (
            anonymous.post(base + "/ingestion-credentials", headers=member_headers).status_code
            == 404
        )
        revoke = f"{base}/ingestion-credentials/{credential['id']}"
        assert anonymous.delete(revoke, headers=member_headers).status_code == 404
        assert (
            anonymous.post(base + "/evidence/ingest", json=batch, headers=token).status_code == 200
        )


def test_concurrent_retries_do_not_create_duplicates(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    evidence = EvidenceService(identity_database)
    _, token = IngestionCredentialService(identity_database).create(
        owner.actor_id, owner.project_id
    )
    batch = IngestBatch.model_validate({"traces": [{"id": "concurrent"}]})
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(evidence.ingest, owner.project_id, token, batch) for _ in range(4)
        ]
        for future in futures:
            future.result()
    assert len(evidence.read(owner.actor_id, owner.project_id, 100, None)) == 1


def test_revocation_racing_ingestion_has_consistent_outcome(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    evidence = EvidenceService(identity_database)
    credential_id, token = IngestionCredentialService(identity_database).create(
        owner.actor_id, owner.project_id
    )
    batch = IngestBatch.model_validate({"traces": [{"id": "racing"}]})
    start = Barrier(2)

    def ingest() -> bool:
        start.wait(timeout=5)
        try:
            evidence.ingest(owner.project_id, token, batch)
        except PermissionError:
            return False
        return True

    def revoke() -> None:
        start.wait(timeout=5)
        IngestionCredentialService(identity_database).revoke(
            owner.actor_id, owner.project_id, credential_id
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        ingestion = executor.submit(ingest)
        revocation = executor.submit(revoke)
        accepted = ingestion.result(timeout=10)
        revocation.result(timeout=10)

    assert bool(evidence.read(owner.actor_id, owner.project_id, 100, None)) is accepted
    with pytest.raises(PermissionError):
        evidence.ingest(owner.project_id, token, batch)


def test_trace_lifecycle_updates_and_conflicts_are_atomic(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(base + "/ingestion-credentials").json()["token"]
        headers = {"Authorization": "Bearer " + token}
        url = base + "/evidence/ingest"
        running = {"id": "t", "outcome": "running", "started_at": "2026-01-01T00:00:00Z"}
        finished = {
            **running,
            "revision": 2,
            "outcome": "failed",
            "ended_at": "2026-01-01T00:01:00Z",
        }
        assert client.post(url, json={"traces": [running]}, headers=headers).status_code == 200
        for invalid in (
            {**running, "revision": 3, "outcome": "failed"},
            {**running, "revision": 2, "outcome": "unknown"},
            {**running, "revision": 2, "started_at": "2026-01-02T00:00:00Z"},
            {**running, "revision": 2, "started_at": None},
            {**running, "revision": 2},
        ):
            assert client.post(url, json={"traces": [invalid]}, headers=headers).status_code == 409
        assert client.post(url, json={"traces": [finished]}, headers=headers).status_code == 200
        assert client.post(url, json={"traces": [finished]}, headers=headers).status_code == 200
        revisions = base + "/evidence/traces/t/revisions/"
        assert client.get(revisions + "1", params={"unscoped": True}).json()["outcome"] == "running"
        assert client.get(revisions + "2", params={"unscoped": True}).json()["outcome"] == "failed"
        assert client.get(revisions + "3", params={"unscoped": True}).status_code == 404
        assert client.post(url, json={"traces": [running]}, headers=headers).status_code == 409
        changed_terminal = {**finished, "revision": 3, "outcome": "succeeded"}
        assert (
            client.post(
                url, json={"traces": [{"id": "other"}, changed_terminal]}, headers=headers
            ).status_code
            == 409
        )
        traces = client.get(base + "/evidence/traces", params={"unscoped": True}).json()
        assert len(traces) == 1
        assert traces[0]["outcome"] == "failed"
        assert traces[0]["revision"] == 2
        assert (
            client.post(
                url, json={"traces": [{"id": "new", "revision": 2}]}, headers=headers
            ).status_code
            == 409
        )


def test_competing_trace_updates_cannot_overwrite_each_other(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    evidence = EvidenceService(identity_database)
    _, token = IngestionCredentialService(identity_database).create(
        owner.actor_id, owner.project_id
    )
    evidence.ingest(
        owner.project_id,
        token,
        IngestBatch.model_validate({"traces": [{"id": "t", "outcome": "running"}]}),
    )
    barrier = Barrier(2)

    def finish(outcome: str) -> bool:
        batch = IngestBatch.model_validate(
            {"traces": [{"id": "t", "revision": 2, "outcome": outcome}]}
        )
        barrier.wait(timeout=5)
        try:
            evidence.ingest(owner.project_id, token, batch)
        except ValueError:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(finish, ["failed", "succeeded"]))
    assert sorted(results) == [False, True]
    assert evidence.read(owner.actor_id, owner.project_id, 100, None)[0].revision == 2


def test_existing_trace_without_revision_can_be_updated(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    evidence = EvidenceService(identity_database)
    _, token = IngestionCredentialService(identity_database).create(
        owner.actor_id, owner.project_id
    )
    with Session(identity_database) as session, session.begin():
        session.add(
            StoredTrace(
                project_id=owner.project_id,
                id="old",
                metadata_json={
                    "id": "old",
                    "outcome": "running",
                    "started_at": None,
                    "ended_at": None,
                },
            )
        )
    assert evidence.read(owner.actor_id, owner.project_id, 100, None)[0].revision == 1
    evidence.ingest(
        owner.project_id,
        token,
        IngestBatch.model_validate(
            {"traces": [{"id": "old", "revision": 2, "outcome": "succeeded"}]}
        ),
    )
    assert evidence.read(owner.actor_id, owner.project_id, 100, None)[0].outcome == "succeeded"


def test_upgrade_keeps_only_previously_available_revisions(identity_database: Engine) -> None:
    backend = Path(__file__).resolve().parents[2]
    env = os.environ | {
        "TESSERA_DATABASE_URL": identity_database.url.render_as_string(hide_password=False)
    }
    subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "3e67f7d5a150"],
        cwd=backend,
        env=env,
        check=True,
    )
    owner = IdentityService(identity_database).personal_owner()
    with Session(identity_database) as session, session.begin():
        for trace in ({"id": "old"}, {"id": "updated", "revision": 3, "outcome": "failed"}):
            session.execute(
                text(
                    "INSERT INTO evidence_traces (project_id, id, metadata_json) "
                    "VALUES (:project, :id, CAST(:data AS JSON))"
                ),
                {"project": owner.project_id, "id": trace["id"], "data": json.dumps(trace)},
            )
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=backend, env=env, check=True
    )
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}/evidence/traces"
        assert (
            client.get(base + "/old/revisions/1", params={"unscoped": True}).json()["revision"] == 1
        )
        assert (
            client.get(base + "/updated/revisions/3", params={"unscoped": True}).json()["outcome"]
            == "failed"
        )
        assert (
            client.get(base + "/updated/revisions/1", params={"unscoped": True}).status_code == 404
        )


def test_snapshots_keep_explicit_evidence_after_later_ingestion(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(base + "/ingestion-credentials").json()["token"]
        headers = {"Authorization": "Bearer " + token}
        ingest = base + "/evidence/ingest"
        assert (
            client.post(
                ingest,
                headers=headers,
                json={
                    "traces": [{"id": "t", "outcome": "running"}],
                    "spans": [
                        {"id": "child", "trace_id": "t", "name": "child", "parent_id": "parent"}
                    ],
                },
            ).status_code
            == 200
        )
        trace = {"project_id": owner.project_id, "kind": "trace", "id": "t"}
        span = {"project_id": owner.project_id, "kind": "span", "id": "child", "trace_id": "t"}
        body = {
            "target": trace,
            "evidence": [{"target": trace, "version_id": "1"}, {"target": span, "version_id": "1"}],
        }
        created = client.post(base + "/evidence/snapshots", json=body)
        assert created.status_code == 200
        snapshot = created.json()
        assert (
            client.post(
                ingest,
                headers=headers,
                json={
                    "traces": [{"id": "t", "revision": 2, "outcome": "succeeded"}],
                    "spans": [{"id": "parent", "trace_id": "t", "name": "parent"}],
                },
            ).status_code
            == 200
        )
        assert client.get(base + "/evidence/snapshots/" + snapshot["id"]).json() == snapshot
        assert (
            client.get(base + "/evidence/traces/t/revisions/1", params={"unscoped": True}).json()[
                "outcome"
            ]
            == "running"
        )
        assert (
            client.get(
                base + "/evidence/traces/t/spans/child/versions/1", params={"unscoped": True}
            ).json()["parent_id"]
            == "parent"
        )
        body = {"target": trace, "evidence": [{"target": trace, "version_id": "2"}]}
        assert (
            client.post(base + "/evidence/snapshots", json=body).json()["evidence"][0]["version_id"]
            == "2"
        )
        body = {"target": trace, "evidence": [{"target": trace, "version_id": "999"}]}
        assert client.post(base + "/evidence/snapshots", json=body).status_code == 409
        foreign = {**trace, "project_id": "different-project"}
        assert (
            client.post(
                base + "/evidence/snapshots",
                json={"target": trace, "evidence": [{"target": foreign, "version_id": "1"}]},
            ).status_code
            == 409
        )


def test_snapshot_racing_ingestion_has_coherent_selection(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(base + "/ingestion-credentials").json()["token"]
        headers = {"Authorization": "Bearer " + token}
        assert (
            client.post(
                base + "/evidence/ingest",
                headers=headers,
                json={"traces": [{"id": "t", "outcome": "running"}]},
            ).status_code
            == 200
        )
        trace = {"project_id": owner.project_id, "kind": "trace", "id": "t"}
        span = {"project_id": owner.project_id, "kind": "span", "id": "late", "trace_id": "t"}
        barrier = Barrier(2)

        def ingest() -> int:
            barrier.wait(timeout=5)
            return int(
                client.post(
                    base + "/evidence/ingest",
                    headers=headers,
                    json={
                        "traces": [{"id": "t", "revision": 2, "outcome": "succeeded"}],
                        "spans": [{"id": "late", "trace_id": "t", "name": "late"}],
                    },
                ).status_code
            )

        def create() -> int:
            barrier.wait(timeout=5)
            return int(
                client.post(
                    base + "/evidence/snapshots",
                    json={
                        "target": trace,
                        "evidence": [
                            {"target": trace, "version_id": "2"},
                            {"target": span, "version_id": "1"},
                        ],
                    },
                ).status_code
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            ingest_result = executor.submit(ingest)
            snapshot_result = executor.submit(create)
            assert ingest_result.result(timeout=10) == 200
            assert snapshot_result.result(timeout=10) in (200, 409)
        assert (
            client.post(
                base + "/evidence/snapshots",
                json={
                    "target": trace,
                    "evidence": [
                        {"target": trace, "version_id": "2"},
                        {"target": span, "version_id": "1"},
                    ],
                },
            ).status_code
            == 200
        )


def test_content_policy_and_immutable_details(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        scope = {"environment_id": owner.environment_id}
        token = client.post(base + "/ingestion-credentials", json=scope).json()["token"]
        headers = {"Authorization": "Bearer " + token}
        ingest = base + "/evidence/ingest"
        policy = base + f"/environments/{owner.environment_id}/content-capture"
        traces = base + "/evidence/traces"
        detail = traces + "/run"
        trace = {"id": "run", "outcome": "running", "content": {"request": "Private question"}}
        span = {
            "id": "lookup",
            "trace_id": "run",
            "name": "Query inventory",
            "content": {
                "kind": "tool",
                "tool": "stock",
                "arguments": {"sku": "S-1"},
                "result": {"units": 0},
            },
        }
        batch = {"traces": [trace, {"id": "another"}], "spans": [span]}
        assert client.post(ingest, json=batch, headers=headers).status_code == 409
        assert client.get(traces, params=scope).json() == []
        assert client.put(policy, json={"enabled": True}).status_code == 200
        unscoped = client.post(base + "/ingestion-credentials").json()["token"]
        assert (
            client.post(
                ingest, json=batch, headers={"Authorization": "Bearer " + unscoped}
            ).status_code
            == 409
        )
        for _ in range(2):
            assert client.post(ingest, json=batch, headers=headers).status_code == 200
        assert "content" not in client.get(traces, params=scope).json()[0]
        assert "content" not in client.get(detail + "/spans", params=scope).json()[0]
        assert client.get(detail, params={"environment_id": "other"}).status_code == 404
        assert client.get(detail + "/spans/lookup", params=scope).json()["content"]["result"] == {
            "units": 0
        }
        captured = client.post(detail + "/captures", json=scope).json()
        assert "content" not in captured["spans"][0]
        assert captured["trace"]["content"]["request"] == "Private question"
        revision = trace | {
            "revision": 2,
            "outcome": "succeeded",
            "content": {"request": "Private question", "reply": "Sold out"},
        }
        late = span | {"id": "late", "content": {"kind": "custom", "input": [], "output": {}}}
        assert (
            client.post(
                ingest, json={"traces": [revision], "spans": [late]}, headers=headers
            ).status_code
            == 200
        )
        assert client.get(detail, params=scope).json()["content"]["reply"] == "Sold out"
        url = detail + "/captures/" + captured["id"]
        original = client.get(url, params=scope | {"selected": "lookup"}).json()
        assert original["trace"]["content"]["reply"] is None
        assert original["selected_span"]["content"]["result"] == {"units": 0}
        assert client.get(url, params=scope | {"selected": "late"}).json()["selected_span"] is None
        assert (
            client.post(
                ingest,
                json={"spans": [span | {"content": {"kind": "tool", "tool": "other"}}]},
                headers=headers,
            ).status_code
            == 409
        )
        invalid = span | {
            "id": "bad",
            "content": {"kind": "generation", "output": "private", "unknown": True},
        }
        rejected = client.post(ingest, json={"spans": [invalid]}, headers=headers)
        assert rejected.status_code == 422 and "private" not in rejected.text
        assert client.put(policy, json={"enabled": False}).status_code == 200
        assert client.post(ingest, json={"spans": [span]}, headers=headers).status_code == 409
        assert client.get(url, params=scope | {"selected": "lookup"}).json() == original


def test_explorer_capture_freezes_membership(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        ).json()["token"]
        headers = {"Authorization": "Bearer " + token}
        ingest = base + "/evidence/ingest"
        assert (
            client.post(
                ingest,
                headers=headers,
                json={
                    "traces": [{"id": "trace", "session_id": "session"}],
                    "spans": [{"id": "first", "trace_id": "trace", "name": "first"}],
                },
            ).status_code
            == 200
        )
        url = base + "/evidence/traces/trace/captures"
        created = client.post(url, json={"environment_id": owner.environment_id})
        assert created.status_code == 200
        capture = created.json()
        assert [span["id"] for span in capture["spans"]] == ["first"]
        assert (
            client.post(
                ingest,
                headers=headers,
                json={
                    "traces": [{"id": "trace-later", "session_id": "session"}],
                    "spans": [{"id": "later", "trace_id": "trace", "name": "later"}],
                },
            ).status_code
            == 200
        )
        read = client.get(
            url + "/" + capture["id"], params={"environment_id": owner.environment_id}
        )
        assert read.status_code == 200
        assert [span["id"] for span in read.json()["spans"]] == ["first"]
        assert [
            trace["id"]
            for trace in client.get(
                base + "/evidence/traces",
                params={"environment_id": owner.environment_id, "session_id": "session"},
            ).json()
        ] == ["trace", "trace-later"]
        assert (
            client.get(url + "/" + capture["id"], params={"environment_id": "other"}).status_code
            == 404
        )


def test_capture_rejects_over_limit_and_handles_erased_reference(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        ).json()["token"]
        headers = {"Authorization": "Bearer " + token}
        ingest = base + "/evidence/ingest"
        assert (
            client.post(
                ingest,
                headers=headers,
                json={
                    "traces": [{"id": "trace"}],
                    "spans": [{"id": "first", "trace_id": "trace", "name": "first"}],
                },
            ).status_code
            == 200
        )
        url = base + "/evidence/traces/trace/captures"
        capture = client.post(url, json={"environment_id": owner.environment_id}).json()
        with identity_database.begin() as connection:
            connection.execute(
                text(
                    "DELETE FROM evidence_spans WHERE project_id = :project "
                    "AND trace_id = 'trace' AND id = 'first'"
                ),
                {"project": owner.project_id},
            )
        assert (
            client.get(
                url + "/" + capture["id"], params={"environment_id": owner.environment_id}
            ).status_code
            == 404
        )
        for offset in range(0, 1001, 100):
            spans = [
                {"id": f"span-{n:04}", "trace_id": "trace", "name": "operation"}
                for n in range(offset, min(offset + 100, 1001))
            ]
            assert client.post(ingest, headers=headers, json={"spans": spans}).status_code == 200
        large = client.post(url, json={"environment_id": owner.environment_id})
        assert large.status_code == 200
        assert len(large.json()["spans"]) <= 50
        second = client.get(
            url + "/" + large.json()["id"],
            params={"environment_id": owner.environment_id, "after": "span-0049"},
        )
        assert second.status_code == 200
        assert second.json()["spans"][0]["id"] == "span-0050"
        selected = client.get(
            url + "/" + large.json()["id"],
            params={"environment_id": owner.environment_id, "selected": "span-1000"},
        )
        assert selected.json()["selected_span"]["id"] == "span-1000"
        absent = client.get(
            url + "/" + large.json()["id"],
            params={"environment_id": owner.environment_id, "selected": "missing"},
        )
        assert absent.json()["selected_span"] is None


def test_capture_and_ingestion_are_transactionally_consistent(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        ).json()["token"]
        headers = {"Authorization": "Bearer " + token}
        ingest = base + "/evidence/ingest"
        for i in range(5):
            trace_id = f"race-{i}"
            assert (
                client.post(
                    ingest, headers=headers, json={"traces": [{"id": trace_id}]}
                ).status_code
                == 200
            )
            barrier = Barrier(2)

            def capture(barrier: Barrier = barrier, trace_id: str = trace_id) -> Response:
                barrier.wait()
                return cast(
                    Response,
                    client.post(
                        base + f"/evidence/traces/{trace_id}/captures",
                        json={"environment_id": owner.environment_id},
                    ),
                )

            def update(barrier: Barrier = barrier, trace_id: str = trace_id) -> Response:
                barrier.wait()
                return cast(
                    Response,
                    client.post(
                        ingest,
                        headers=headers,
                        json={
                            "traces": [{"id": trace_id, "revision": 2, "outcome": "succeeded"}],
                            "spans": [{"id": "new", "trace_id": trace_id, "name": "new"}],
                        },
                    ),
                )

            with ThreadPoolExecutor(max_workers=2) as pool:
                a = pool.submit(capture)
                b = pool.submit(update)
                captured, updated = a.result(), b.result()
            assert captured.status_code == updated.status_code == 200
            data = captured.json()
            assert (data["trace"]["revision"], len(data["spans"])) in [(1, 0), (2, 1)]


def test_trace_reads_require_exactly_one_scope(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(base + "/ingestion-credentials").json()["token"]
        assert (
            client.post(
                base + "/evidence/ingest",
                headers={"Authorization": "Bearer " + token},
                json={
                    "traces": [{"id": "old"}],
                    "spans": [{"id": "op", "trace_id": "old", "name": "work"}],
                },
            ).status_code
            == 200
        )
        scoped_token = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        ).json()["token"]
        assert (
            client.post(
                base + "/evidence/ingest",
                headers={"Authorization": "Bearer " + scoped_token},
                json={
                    "traces": [{"id": "new"}],
                    "spans": [{"id": "op", "trace_id": "new", "name": "work"}],
                },
            ).status_code
            == 200
        )
        traces = base + "/evidence/traces"
        assert [t["id"] for t in client.get(traces, params={"unscoped": True}).json()] == ["old"]
        assert [
            t["id"]
            for t in client.get(traces, params={"environment_id": owner.environment_id}).json()
        ] == ["new"]
        for suffix in ("", "/spans", "/spans/op", "/revisions/1", "/spans/op/versions/1"):
            path = traces + "/new" + suffix
            assert (
                client.get(path, params={"environment_id": owner.environment_id}).status_code == 200
            )
            assert client.get(path, params={"unscoped": True}).status_code == 404
        paths = [
            traces,
            traces + "/old",
            traces + "/old/spans",
            traces + "/old/spans/op",
            traces + "/old/revisions/1",
            traces + "/old/spans/op/versions/1",
            traces + "/old/spans/op/diagnostics",
        ]
        for path in paths:
            assert client.get(path).status_code == 422, path
            assert (
                client.get(
                    path, params={"unscoped": True, "environment_id": owner.environment_id}
                ).status_code
                == 422
            ), path
        for path in paths[:-1]:
            assert client.get(path, params={"unscoped": True}).status_code == 200, path
        for path in paths[1:]:
            assert (
                client.get(path, params={"environment_id": owner.environment_id}).status_code == 404
            ), path

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from test_identity import identity_database as identity_database

from tessera_backend.api.app import create_app
from tessera_backend.domains.evidence.ingestion_contract import IngestBatch
from tessera_backend.domains.evidence.models import StoredTrace
from tessera_backend.domains.evidence.service import EvidenceService
from tessera_backend.domains.identity.service import IdentityService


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
        assert [item["id"] for item in client.get(base + "/evidence/traces").json()] == ["trace"]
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
        assert len(client.get(base + "/evidence/traces/trace/spans").json()) == 2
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
        batch = {"traces": [{"id": "t"}]}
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
        assert anonymous.get(base + "/evidence/traces").status_code == 401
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
        assert anonymous.get(base + "/evidence/traces").status_code == 200
        assert anonymous.get(f"/api/v1/projects/{other}/evidence/traces").status_code == 404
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
    _, token = evidence.create_credential(owner.actor_id, owner.project_id)
    batch = IngestBatch.model_validate({"traces": [{"id": "concurrent"}]})
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(evidence.ingest, owner.project_id, token, batch) for _ in range(4)
        ]
        for future in futures:
            future.result()
    assert len(evidence.read(owner.project_id, 100, None)) == 1


def test_revocation_racing_ingestion_has_consistent_outcome(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    evidence = EvidenceService(identity_database)
    credential_id, token = evidence.create_credential(owner.actor_id, owner.project_id)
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
        evidence.revoke_credential(owner.actor_id, owner.project_id, credential_id)

    with ThreadPoolExecutor(max_workers=2) as executor:
        ingestion = executor.submit(ingest)
        revocation = executor.submit(revoke)
        accepted = ingestion.result(timeout=10)
        revocation.result(timeout=10)

    assert bool(evidence.read(owner.project_id, 100, None)) is accepted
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
        assert client.post(url, json={"traces": [running]}, headers=headers).status_code == 409
        changed_terminal = {**finished, "revision": 3, "outcome": "succeeded"}
        assert (
            client.post(
                url, json={"traces": [{"id": "other"}, changed_terminal]}, headers=headers
            ).status_code
            == 409
        )
        traces = client.get(base + "/evidence/traces").json()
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
    _, token = evidence.create_credential(owner.actor_id, owner.project_id)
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
    assert evidence.read(owner.project_id, 100, None)[0]["revision"] == 2


def test_existing_trace_without_revision_can_be_updated(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    evidence = EvidenceService(identity_database)
    _, token = evidence.create_credential(owner.actor_id, owner.project_id)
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
    assert evidence.read(owner.project_id, 100, None)[0]["revision"] == 1
    evidence.ingest(
        owner.project_id,
        token,
        IngestBatch.model_validate(
            {"traces": [{"id": "old", "revision": 2, "outcome": "succeeded"}]}
        ),
    )
    assert evidence.read(owner.project_id, 100, None)[0]["outcome"] == "succeeded"

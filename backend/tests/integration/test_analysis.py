import os
import socket
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from pathlib import Path
from threading import Barrier, Event

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine
from test_identity import identity_database as identity_database

from tessera_backend.api.app import create_app
from tessera_backend.domains.analysis.contracts import AddCohortMembers, CreateCohort, CreateStudy
from tessera_backend.domains.analysis.service import AnalysisService, InvalidCohort
from tessera_backend.domains.errors import ProjectNotFound
from tessera_backend.domains.evidence.captures import CaptureService, create_locked_capture
from tessera_backend.domains.evidence.ingestion_contract import IngestBatch
from tessera_backend.domains.evidence.service import EvidenceService
from tessera_backend.domains.identity.credentials import IngestionCredentialService
from tessera_backend.domains.identity.service import IdentityService


@pytest.mark.skipif(
    os.environ.get("TESSERA_ANALYSIS_BROWSER_TEST") != "1",
    reason="Set TESSERA_ANALYSIS_BROWSER_TEST=1 with built frontend, Node and Chrome",
)
def test_analysis_browser(identity_database: Engine) -> None:
    root = Path(__file__).resolve().parents[3]
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        policy = f"{base}/environments/{owner.environment_id}/content-capture"
        assert client.put(policy, json={"enabled": True}).status_code == 200
        token = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        ).json()["token"]
        assert (
            client.post(
                base + "/evidence/ingest",
                headers={"Authorization": "Bearer " + token},
                json={
                    "spans": [
                        {
                            "trace_id": "browser-trace",
                            "id": f"op-{i:02}",
                            "name": f"Operation {i}",
                            "content": {
                                "kind": "generation",
                                "messages": [{"role": "user", "text": "<script>literal</script>"}],
                                "output": "Payment declined",
                            }
                            if i == 50
                            else None,
                            "started_at": f"2026-01-01T00:00:{i:02}Z",
                            "ended_at": f"2026-01-01T00:00:{i:02}.500Z",
                        }
                        for i in range(51)
                    ],
                    "traces": [
                        {
                            "id": "browser-trace",
                            "content": {"request": "Pay invoice", "reply": "Payment declined"},
                        },
                        {"id": "error-case", "outcome": "failed"},
                        {"id": "browser-trace-2", "session_id": "checkout"},
                    ],
                },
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
                str(root / "frontend/tests/analysis-real.cjs"),
                origin,
                owner.project_id,
                owner.environment_id,
            ],
            cwd=root / "frontend",
            check=True,
            timeout=90,
        )
    finally:
        process.terminate()
        process.wait(timeout=10)


def test_studies_and_cohorts_preserve_scoped_evidence(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    with pytest.raises(ProjectNotFound):
        AnalysisService(identity_database).list_studies("unknown-actor", owner.project_id)
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        ).json()["token"]
        headers = {"Authorization": "Bearer " + token}
        assert (
            client.post(
                base + "/evidence/ingest",
                headers=headers,
                json={
                    "traces": [
                        {"id": "a", "outcome": "running"},
                        {"id": "b", "outcome": "running"},
                        {"id": "c", "outcome": "succeeded"},
                    ]
                },
            ).status_code
            == 200
        )
        study = client.post(
            base + "/analysis/studies", json={"name": "Review", "purpose": "Investigate"}
        )
        assert study.status_code == 200
        study_id = study.json()["id"]
        assert client.get(base + "/analysis/studies").json()[0]["id"] == study_id
        path = base + f"/analysis/studies/{study_id}/cohorts"
        selection = {
            "purpose": "Failures",
            "kind": "discovery",
            "environment_id": owner.environment_id,
            "method": "random",
            "sample_size": 1,
            "outcome": "running",
        }
        response = client.post(path, json=selection)
        assert response.status_code == 200, response.text
        cohort = response.json()
        assert cohort["frame_size"] == 2
        assert cohort["inclusion_probability"] == 0.5
        assert len(cohort["members"]) == 1
        member = cohort["members"][0]
        assert member["trace_id"] in ("a", "b")
        assert client.get(path + "/" + cohort["id"]).json() == cohort
        assert client.get(path).json() == [cohort]
        target = {**selection, "method": "targeted"}
        del target["sample_size"]
        for invalid in (
            {"kind": "measurement"},
            {"outcome": None},
            {"sample_size": 1},
            {"trace_ids": ["a"]},
        ):
            assert client.post(path, json=target | invalid).status_code == 422
        empty = client.post(path, json=target | {"outcome": "failed"})
        assert empty.status_code == 422
        assert "No retained traces" in empty.json()["detail"]
        assert client.get(path).json() == [cohort]
        targeted = client.post(path, json=target).json()
        assert targeted["frame_size"] == 2
        assert targeted["inclusion_probability"] is None
        assert targeted["population_representativeness"] == "not_established"
        assert [m["trace_id"] for m in targeted["members"]] == ["a", "b"]
        other_project = IdentityService(identity_database).create_project(
            owner.actor_id, owner.workspace_id, "Other project"
        )
        other_path = (
            f"/api/v1/projects/{other_project}/analysis/studies/{study_id}/cohorts/{cohort['id']}"
        )
        assert client.get(other_path).status_code == 404
        assert client.post(path, json={**selection, "sample_size": 3}).status_code == 422
        assert (
            client.post(
                path,
                json={
                    "purpose": "Bad",
                    "kind": "discovery",
                    "unscoped": True,
                    "method": "manual",
                    "trace_ids": ["a"],
                },
            ).status_code
            == 422
        )
        assert (
            client.post(
                base + "/evidence/ingest",
                headers=headers,
                json={
                    "traces": [{"id": member["trace_id"], "revision": 2, "outcome": "failed"}],
                    "spans": [
                        {"id": "late", "trace_id": member["trace_id"], "name": "Later operation"}
                    ],
                },
            ).status_code
            == 200
        )
        capture = client.get(
            base + f"/evidence/traces/{member['trace_id']}/captures/{member['capture_id']}",
            params={"environment_id": owner.environment_id},
        )
        assert capture.json()["trace"]["revision"] == 1
        review = f"{path}/{cohort['id']}/members/{member['capture_id']}/observations"
        note = {
            "text": "Observed",
            "expected_revision": 0,
            "submitted": True,
            "first_failure": False,
        }
        assert (
            client.post(
                review, params={"trace": member["trace_id"]}, json=note | {"span_id": "late"}
            ).status_code
            == 404
        )
        assert (
            client.post(review, params={"trace": member["trace_id"]}, json=note).status_code == 200
        )
        assert client.get(path + "/" + targeted["id"]).json() == targeted
        manual = client.post(
            path,
            json={
                "purpose": "Specific trace",
                "kind": "measurement",
                "environment_id": owner.environment_id,
                "method": "manual",
                "trace_ids": ["c"],
            },
        )
        assert manual.status_code == 200
        assert manual.json()["inclusion_probability"] is None
        assert manual.json()["population_representativeness"] == "not_established"
        assert manual.json()["members"][0]["trace_id"] == "c"
        capture_id = manual.json()["members"][0]["capture_id"]
        url = f"{path}/{manual.json()['id']}/members/{capture_id}/observations?trace=c"
        body = {
            "text": "Observed",
            "expected_revision": 0,
            "submitted": True,
            "first_failure": True,
        }
        assert client.post(url, json=body | {"text": " "}).status_code == 422
        assert client.post(url, json=body | {"span_id": "missing"}).status_code == 404
        assert client.post(url.replace("trace=c", "trace=a"), json=body).status_code == 404
        assert (
            client.post(url.replace(owner.project_id, other_project), json=body).status_code == 404
        )
        assert client.get(url).json() == []
        with ThreadPoolExecutor(2) as pool:
            writes = list(pool.map(lambda _: client.post(url, json=body), range(2)))
        assert all(w.status_code == 200 for w in writes)
        history = client.get(url).json()
        assert len(history) == 3
        current = {r["observation_id"]: r for r in reversed(history)}
        assert sum(r["first_failure"] for r in current.values()) == 1
        marked = next(r for r in history if r["revision"] == 2)
        update = body | {"observation_id": marked["observation_id"], "expected_revision": 1}
        assert client.post(url, json=update).status_code == 409
        assert (
            client.post(
                url, json=update | {"expected_revision": 2, "first_failure": False}
            ).status_code
            == 200
        )
        assert client.get(url).json()[0]["actor"] == owner.actor_id
        published = client.get(url + "&published=true").json()
        draft = client.post(url, json=body | {"submitted": False}).json()
        assert client.get(url + "&published=true").json() == published
        assert (
            client.post(
                url, json=body | {"observation_id": draft["observation_id"], "expected_revision": 1}
            ).status_code
            == 200
        )
        public = client.get(url + "&published=true").json()
        assert (
            sum(
                r["first_failure"]
                for r in {r["observation_id"]: r for r in reversed(public)}.values()
            )
            == 1
        )
        before = client.get(url).json()
        with identity_database.begin() as conn:
            conn.execute(text("ALTER TABLE annotation_revisions ADD CHECK (text <> 'reject')"))
        with TestClient(
            app,
            base_url="http://localhost:8080",
            client=("127.0.0.1", 50000),
            raise_server_exceptions=False,
        ) as failing:
            assert failing.post(url, json=body | {"text": "reject"}).status_code == 500
        assert client.get(url).json() == before
        with identity_database.begin() as conn:
            conn.execute(
                text("DELETE FROM evidence_explorer_captures WHERE id=:id"), {"id": capture_id}
            )
        assert client.post(url, json=body).status_code == 404
        assert client.get(url).json() == before
        assert (
            client.post(
                path,
                json={
                    "purpose": "Duplicates",
                    "kind": "discovery",
                    "environment_id": owner.environment_id,
                    "method": "manual",
                    "trace_ids": ["c", "c"],
                },
            ).status_code
            == 422
        )


def test_sampling_frame_crosses_evidence_pages(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        ).json()["token"]
        headers = {"Authorization": "Bearer " + token}
        for start, end in ((0, 100), (100, 101)):
            assert (
                client.post(
                    base + "/evidence/ingest",
                    headers=headers,
                    json={"traces": [{"id": f"trace-{i:03}"} for i in range(start, end)]},
                ).status_code
                == 200
            )
        study = client.post(
            base + "/analysis/studies", json={"name": "Frame", "purpose": "Sample"}
        ).json()
        response = client.post(
            base + f"/analysis/studies/{study['id']}/cohorts",
            json={
                "purpose": "Frame sample",
                "kind": "discovery",
                "method": "random",
                "sample_size": 2,
                "environment_id": owner.environment_id,
            },
        )
        assert response.status_code == 200
        path = base + f"/analysis/studies/{study['id']}/cohorts"
        target = {
            "purpose": "Unknown outcomes",
            "kind": "discovery",
            "method": "targeted",
            "environment_id": owner.environment_id,
            "outcome": "unknown",
        }
        oversized = client.post(path, json=target)
        assert oversized.status_code == 422
        assert "More than 100" in oversized.json()["detail"]
        assert client.get(path).json() == [response.json()]
        bounded = client.post(path, json=target | {"id_prefix": "trace-0"}).json()
        assert bounded["frame_size"] == len(bounded["members"]) == 100
        assert response.json()["frame_size"] == 101
        assert response.json()["inclusion_probability"] == 2 / 101
        assert len(response.json()["members"]) == 2
        assert (
            client.get(
                base + f"/analysis/studies/{study['id']}/cohorts/{response.json()['id']}"
            ).json()
            == response.json()
        )


def test_stratified_selection_preserves_original_groups(identity_database: Engine) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        ).json()["token"]
        headers = {"Authorization": "Bearer " + token}
        study = client.post(
            base + "/analysis/studies", json={"name": "Review", "purpose": "Compare"}
        ).json()
        path = base + f"/analysis/studies/{study['id']}/cohorts"
        request = {
            "purpose": "Compare outcomes",
            "kind": "measurement",
            "method": "stratified",
            "environment_id": owner.environment_id,
            "per_outcome": 2,
            "id_prefix": "case-",
        }
        assert client.post(path, json=request).status_code == 422
        ids = {f"case-{i}" for i in range(4)}
        traces = [{"id": t, "outcome": "succeeded"} for t in sorted(ids)]
        traces.extend([{"id": "case-active", "outcome": "running"}, {"id": "elsewhere"}])
        assert (
            client.post(
                base + "/evidence/ingest", headers=headers, json={"traces": traces}
            ).status_code
            == 200
        )
        for invalid in (
            {"per_outcome": None},
            {"per_outcome": 0},
            {"per_outcome": 21},
            {"sample_size": 2},
            {"outcome": "running"},
            {"trace_ids": ["case-active"]},
            {"method": "random", "sample_size": 2},
        ):
            assert client.post(path, json=request | invalid).status_code == 422
        assert client.get(path).json() == []
        cohort = client.post(path, json=request).json()
        assert cohort["frame_size"] == 5
        assert cohort["inclusion_probability"] is None
        assert cohort["population_representativeness"] == "not_established"
        running, succeeded = cohort["strata"]
        assert running == {
            "outcome": "running",
            "frame_size": 1,
            "inclusion_probability": 1.0,
            "trace_ids": ["case-active"],
        }
        assert succeeded["outcome"] == "succeeded"
        assert succeeded["frame_size"] == 4
        assert succeeded["inclusion_probability"] == 0.5
        sampled = set(succeeded["trace_ids"])
        assert len(sampled) == 2 and sampled < ids
        assert {m["trace_id"] for m in cohort["members"]} == sampled | {"case-active"}
        updated = {"id": "case-active", "revision": 2, "outcome": "succeeded"}
        assert (
            client.post(
                base + "/evidence/ingest", headers=headers, json={"traces": [updated]}
            ).status_code
            == 200
        )
        url = path + "/" + cohort["id"]
        assert client.get(url).json() == cohort
        added = client.post(
            url + "/additions", json={"reason": "Inspect more", "trace_ids": sorted(ids)}
        ).json()
        assert added["strata"] == cohort["strata"]
        assert len(added["members"]) == 5
        assert set(added["additions"][0]["trace_ids"]) == ids - sampled


def test_manual_additions_preserve_initial_selection_and_roll_back_invalid_batch(
    identity_database: Engine,
) -> None:
    owner = IdentityService(identity_database).personal_owner()
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        token = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        ).json()["token"]
        headers = {"Authorization": "Bearer " + token}
        assert (
            client.post(
                base + "/evidence/ingest",
                headers=headers,
                json={"traces": [{"id": "a"}, {"id": "b", "outcome": "running"}, {"id": "c"}]},
            ).status_code
            == 200
        )
        study = client.post(
            base + "/analysis/studies", json={"name": "Review", "purpose": "Review"}
        ).json()
        path = base + f"/analysis/studies/{study['id']}/cohorts"
        initial = client.post(
            path,
            json={
                "purpose": "Sample",
                "kind": "discovery",
                "environment_id": owner.environment_id,
                "method": "manual",
                "trace_ids": ["a"],
            },
        ).json()
        cohort_path = path + "/" + initial["id"]
        response = client.post(
            cohort_path + "/additions", json={"reason": "Follow up", "trace_ids": ["a", "b"]}
        )
        assert response.status_code == 200, response.text
        expanded = response.json()
        assert expanded["selection"] == initial["selection"]
        assert expanded["frame_size"] == initial["frame_size"]
        assert expanded["inclusion_probability"] is None
        assert {m["trace_id"] for m in expanded["members"]} == {"a", "b"}
        assert expanded["members"][0] == initial["members"][0]
        assert expanded["additions"][0]["trace_ids"] == ["b"]
        assert expanded["additions"][0]["reason"] == "Follow up"
        assert expanded["additions"][0]["created_by"] == owner.actor_id
        assert expanded["additions"][0]["created_at"]
        assert client.get(cohort_path).json() == expanded
        assert (
            client.post(
                cohort_path + "/additions",
                json={"reason": "Already there", "trace_ids": ["a", "b"]},
            ).status_code
            == 422
        )
        assert (
            client.post(
                cohort_path + "/additions",
                json={"reason": "Invalid", "trace_ids": ["c", "missing"]},
            ).status_code
            == 422
        )
        assert client.get(cohort_path).json() == expanded
        assert (
            client.post(
                cohort_path + "/additions", json={"reason": "Duplicate", "trace_ids": ["c", "c"]}
            ).status_code
            == 422
        )
        assert (
            client.post(
                base + "/evidence/ingest",
                headers=headers,
                json={"traces": [{"id": "b", "revision": 2, "outcome": "failed"}]},
            ).status_code
            == 200
        )
        member = next(m for m in expanded["members"] if m["trace_id"] == "b")
        frozen = client.get(
            base + f"/evidence/traces/b/captures/{member['capture_id']}",
            params={"environment_id": owner.environment_id},
        )
        assert frozen.json()["trace"]["revision"] == 1
        other_project = IdentityService(identity_database).create_project(
            owner.actor_id, owner.workspace_id, "Other"
        )
        other = (
            f"/api/v1/projects/{other_project}/analysis/studies/{study['id']}"
            f"/cohorts/{initial['id']}/additions"
        )
        assert client.post(other, json={"reason": "Private", "trace_ids": ["c"]}).status_code == 404

        start = Barrier(2)

        def add_same_trace() -> bool:
            start.wait(timeout=5)
            try:
                AnalysisService(identity_database).add_members(
                    owner.actor_id,
                    owner.project_id,
                    study["id"],
                    initial["id"],
                    AddCohortMembers(reason="Concurrent review", trace_ids=["c"]),
                )
                return True
            except InvalidCohort:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: add_same_trace(), range(2)))
        assert sorted(results) == [False, True]
        final = client.get(cohort_path).json()
        assert len(final["members"]) == 3
        assert [addition["trace_ids"] for addition in final["additions"]] == [["b"], ["c"]]


def test_upgrade_preserves_cohorts_created_before_additions(identity_database: Engine) -> None:
    backend = Path(__file__).resolve().parents[2]
    database_url = identity_database.url.render_as_string(hide_password=False).replace(
        "postgresql+psycopg://", "postgresql://", 1
    )
    env = os.environ | {"TESSERA_DATABASE_URL": database_url}
    subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "851458bc6773"],
        cwd=backend,
        env=env,
        check=True,
    )
    owner = IdentityService(identity_database).personal_owner()
    _, token = IngestionCredentialService(identity_database).create(
        owner.actor_id, owner.project_id, owner.environment_id
    )
    EvidenceService(identity_database).ingest(
        owner.project_id, token, IngestBatch.model_validate({"traces": [{"id": "before-upgrade"}]})
    )
    service = AnalysisService(identity_database)
    study = service.create_study(
        owner.actor_id, owner.project_id, CreateStudy(name="Before", purpose="Review")
    )
    original = service.create_cohort(
        owner.actor_id,
        owner.project_id,
        study.id,
        CreateCohort(
            purpose="Original",
            kind="discovery",
            method="manual",
            environment_id=owner.environment_id,
            trace_ids=["before-upgrade"],
        ),
    )
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=backend, env=env, check=True
    )
    assert service.read_cohort(owner.actor_id, owner.project_id, study.id, original.id) == original


def test_shared_analysis_enforces_project_access_and_csrf(identity_database: Engine) -> None:
    identity = IdentityService(identity_database)
    owner = identity.personal_owner()
    identity.bootstrap_shared_owner("owner@example.test", "correct horse battery staple")
    private = identity.create_project(owner.actor_id, owner.workspace_id, "Private")
    reviewer = identity.accept_invitation(
        identity.invite(owner.actor_id, owner.project_id),
        "reviewer@example.test",
        "another long password",
    )
    app = create_app(
        identity_engine=identity_database, mode="shared", public_origin="https://example.test"
    )
    with TestClient(app, base_url="https://example.test") as client:
        base = f"/api/v1/projects/{private}/analysis/studies"
        assert client.get(base).status_code == 401
        login = client.post(
            "/identity/login",
            headers={"Origin": "https://example.test"},
            json={"username": "reviewer@example.test", "password": "another long password"},
        )
        csrf = {"Origin": "https://example.test", "X-CSRF-Token": login.json()["csrf_token"]}
        body = {"name": "Study", "purpose": "Review"}
        assert client.get(base).status_code == 404
        assert client.post(base, headers=csrf, json=body).status_code == 404
        allowed = f"/api/v1/projects/{owner.project_id}/analysis/studies"
        assert client.post(allowed, json=body).status_code == 403
        assert client.post(allowed, headers=csrf, json=body).status_code == 200
        _, token = IngestionCredentialService(identity_database).create(
            owner.actor_id, owner.project_id, owner.environment_id
        )
        EvidenceService(identity_database).ingest(
            owner.project_id, token, IngestBatch.model_validate({"traces": [{"id": "review"}]})
        )
        service = AnalysisService(identity_database)
        study = service.create_study(owner.actor_id, owner.project_id, CreateStudy(**body))
        cohort = service.create_cohort(
            owner.actor_id,
            owner.project_id,
            study.id,
            CreateCohort(
                purpose="Review",
                kind="discovery",
                method="manual",
                trace_ids=["review"],
                environment_id=owner.environment_id,
            ),
        )
        prefix = f"{allowed}/{study.id}/cohorts/{cohort.id}"
        path = f"{prefix}/members/{cohort.members[0].capture_id}/observations?trace=review"
        note = {
            "expected_revision": 0,
            "text": "Private",
            "submitted": False,
            "first_failure": False,
        }
        assert client.post(path, json=note).status_code == 403
        saved = client.post(path, headers=csrf, json=note).json()
        assert saved["actor"] == reviewer
        assert client.get(path + "&published=true").json() == []
        assert (
            client.post(path, headers=csrf, json=note | {"actor": owner.actor_id}).status_code
            == 422
        )
        login = client.post(
            "/identity/login",
            headers={"Origin": "https://example.test"},
            json={"username": "owner@example.test", "password": "correct horse battery staple"},
        )
        csrf["X-CSRF-Token"] = login.json()["csrf_token"]
        assert client.get(path).json() == []
        assert (
            client.post(
                path,
                headers=csrf,
                json=note | {"expected_revision": 1, "observation_id": saved["observation_id"]},
            ).status_code
            == 409
        )
        assert client.post(path, headers=csrf, json=note | {"submitted": True}).status_code == 200
        assert len(client.get(path + "&published=true").json()) == 1


def test_selection_is_atomic_and_serializes_with_ingestion(
    identity_database: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    import tessera_backend.domains.analysis.service as analysis_module

    owner = IdentityService(identity_database).personal_owner()
    _, token = IngestionCredentialService(identity_database).create(
        owner.actor_id, owner.project_id, owner.environment_id
    )
    evidence = EvidenceService(identity_database)
    evidence.ingest(
        owner.project_id,
        token,
        IngestBatch.model_validate({"traces": [{"id": "a", "outcome": "running"}]}),
    )
    service = AnalysisService(identity_database)
    study = service.create_study(
        owner.actor_id, owner.project_id, CreateStudy(name="Review", purpose="Review")
    )
    selection = CreateCohort(
        purpose="Sample",
        kind="discovery",
        environment_id=owner.environment_id,
        method="random",
        sample_size=1,
    )
    capture = create_locked_capture
    captured, release, ingest_started = Event(), Event(), Event()

    def pause_capture(*args: object, **kwargs: object) -> str:
        result = capture(*args, **kwargs)  # type: ignore[arg-type]
        captured.set()
        assert release.wait(10)
        return result

    monkeypatch.setattr(analysis_module, "create_locked_capture", pause_capture)

    def ingest() -> None:
        ingest_started.set()
        evidence.ingest(
            owner.project_id,
            token,
            IngestBatch.model_validate(
                {"traces": [{"id": "a", "revision": 2, "outcome": "failed"}, {"id": "b"}]}
            ),
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        selecting = pool.submit(
            service.create_cohort, owner.actor_id, owner.project_id, study.id, selection
        )
        try:
            assert captured.wait(10)
            ingesting = pool.submit(ingest)
            assert ingest_started.wait(5)
            with pytest.raises(TimeoutError):
                ingesting.result(timeout=0.2)
        finally:
            release.set()
        cohort = selecting.result(timeout=10)
        ingesting.result(timeout=10)
    assert cohort.frame_size == 1
    assert cohort.inclusion_probability == 1
    frozen = CaptureService(identity_database).read(
        owner.actor_id, owner.project_id, "a", cohort.members[0].capture_id, owner.environment_id
    )
    assert frozen.trace.revision == 1
    with identity_database.connect() as connection:
        capture_count = connection.scalar(text("SELECT count(*) FROM evidence_explorer_captures"))

    def fail_capture(*args: object, **kwargs: object) -> str:
        capture(*args, **kwargs)  # type: ignore[arg-type]
        raise RuntimeError("capture failure")

    monkeypatch.setattr(analysis_module, "create_locked_capture", fail_capture)
    with pytest.raises(RuntimeError, match="capture failure"):
        service.create_cohort(owner.actor_id, owner.project_id, study.id, selection)
    assert [c.id for c in service.list_cohorts(owner.actor_id, owner.project_id, study.id)] == [
        cohort.id
    ]
    with identity_database.connect() as connection:
        assert (
            connection.scalar(text("SELECT count(*) FROM evidence_explorer_captures"))
            == capture_count
        )

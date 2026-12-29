"""Seed only the dedicated local demo database with fictional evidence."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from tessera_backend.api.app import create_app
from tessera_backend.domains.identity.service import IdentityService

DEMO_URL = "postgresql+psycopg://tessera_demo:tessera_demo@127.0.0.1:55434/tessera_demo"


def seed_study(client: TestClient, base: str, environment_id: str) -> None:
    studies = client.get(base + "/analysis/studies")
    studies.raise_for_status()
    study = next((item for item in studies.json() if item["name"] == "Demo: support review"), None)
    if study is None:
        result = client.post(
            base + "/analysis/studies",
            json={
                "name": "Demo: support review",
                "purpose": "Explore fictional customer support traces",
            },
        )
        result.raise_for_status()
        study = result.json()
    path = base + f"/analysis/studies/{study['id']}/cohorts"
    cohorts = client.get(path)
    cohorts.raise_for_status()
    if not any(item["purpose"] == "Demo: reported failures" for item in cohorts.json()):
        result = client.post(
            path,
            json={
                "purpose": "Demo: reported failures",
                "kind": "discovery",
                "environment_id": environment_id,
                "method": "manual",
                "trace_ids": ["demo-02-shipping-delay", "demo-04-damaged-item"],
            },
        )
        result.raise_for_status()


def main() -> None:
    engine = create_engine(DEMO_URL)
    owner = IdentityService(engine).personal_owner()
    app = create_app(identity_engine=engine, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        existing = client.get(
            base + "/evidence/traces", params={"environment_id": owner.environment_id}
        )
        existing.raise_for_status()
        if any(trace["id"] == "demo-01-refund-policy" for trace in existing.json()):
            print("Demo evidence already exists.")
            seed_study(client, base, owner.environment_id)
            return
        token = client.post(
            base + "/ingestion-credentials", json={"environment_id": owner.environment_id}
        )
        token.raise_for_status()
        traces = []
        spans = []
        names = [
            "refund-policy",
            "shipping-delay",
            "return-window",
            "damaged-item",
            "order-status",
            "billing-question",
        ]
        for index, name in enumerate(names):
            trace_id = f"demo-{index + 1:02}-{name}"
            start = datetime(2026, 10, 12, 9, 30, tzinfo=UTC) + timedelta(minutes=index * 8)
            traces.append(
                {
                    "id": trace_id,
                    "session_id": f"demo-session-{index // 2 + 1:02}",
                    "outcome": "failed" if index in (1, 3) else "succeeded",
                    "started_at": start.isoformat(),
                    "ended_at": (start + timedelta(seconds=4)).isoformat(),
                }
            )
            for position, (span_id, title, kind) in enumerate(
                (
                    ("request", "Handle customer request", "chain"),
                    ("retrieve", "Search policy documents", "retrieval"),
                    ("respond", "Draft a response", "generation"),
                )
            ):
                begin = start + timedelta(milliseconds=position * 800)
                spans.append(
                    {
                        "id": span_id,
                        "trace_id": trace_id,
                        "name": title,
                        "parent_id": None if position == 0 else "request",
                        "semantic_type": kind,
                        "started_at": begin.isoformat(),
                        "ended_at": (
                            begin + timedelta(milliseconds=700 if position else 3900)
                        ).isoformat(),
                    }
                )
        response = client.post(
            base + "/evidence/ingest",
            headers={"Authorization": "Bearer " + token.json()["token"]},
            json={"traces": traces, "spans": spans},
        )
        response.raise_for_status()
        seed_study(client, base, owner.environment_id)
        print(f"Created {len(traces)} fictional demo traces in the isolated demo database.")
    engine.dispose()


if __name__ == "__main__":
    main()

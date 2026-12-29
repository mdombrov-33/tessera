"""Run fictional applications against the dedicated local demo database."""

import sys
import uuid
from datetime import UTC, datetime, timedelta

import psycopg
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from tessera_backend.api.app import create_app
from tessera_backend.domains.identity.service import IdentityService

DEMO_URL = (
    "postgresql+psycopg://tessera_demo:tessera_demo@127.0.0.1:55434/tessera_traces"
)


def provision() -> None:
    with psycopg.connect(
        "postgresql://tessera_demo:tessera_demo@127.0.0.1:55434/postgres",
        autocommit=True,
    ) as connection:
        if not connection.execute(
            "SELECT 1 FROM pg_database WHERE datname='tessera_traces'"
        ).fetchone():
            connection.execute("CREATE DATABASE tessera_traces")


class Execution:
    def __init__(self, name, request, minute, session=None):
        self.id = name
        self.start = datetime(2026, 12, 29, 9, minute, tzinfo=UTC)
        self.request = request
        self.session = session
        self.spans = []

    def operation(self, key, title, kind, start, end, content, parent=None):
        self.spans.append(
            {
                "id": key,
                "trace_id": self.id,
                "name": title,
                "parent_id": parent,
                "semantic_type": kind,
                "content": content,
                "started_at": (self.start + timedelta(milliseconds=start)).isoformat(),
                "ended_at": (self.start + timedelta(milliseconds=end)).isoformat(),
            }
        )

    def finish(self, reply):
        return {
            "id": self.id,
            "session_id": self.session,
            "outcome": "succeeded",
            "started_at": self.start.isoformat(),
            "ended_at": max(s["ended_at"] for s in self.spans),
            "content": {"request": self.request, "reply": reply},
        }


def message(role, text):
    return {"role": role, "text": text}


def generate(messages, reply, model="support-local", **extra):
    return {
        "kind": "generation",
        "model": model,
        "messages": messages,
        "output": reply,
        "parameters": {"temperature": 0},
        "finish_reason": "stop",
        **extra,
    }


def order_support(
    name,
    minute,
    order,
    *,
    omit_delay=False,
    ignore_delay=False,
    retry=False,
    delayed=True,
):
    run = Execution(
        name, f"Will order {order} arrive today? I need it for tomorrow's trip.", minute
    )
    status = {
        "order": order,
        "carrier": "Northline",
        "status": "delayed",
        "last_scan": "Depot 4",
        "original_eta": "today",
        "revised_eta": "Friday",
        "reason": "Weather closure",
    }
    if not delayed:
        status.update(status="in transit", revised_eta="today", reason=None)
    query = "What should we promise when a carrier changes the estimated delivery date?"
    policy = "Quote the latest carrier estimate. Explain that the date is an estimate, not a guarantee."
    instructions = "Use the latest carrier estimate. Never guarantee a delivery date."
    run.operation(
        "route",
        "Choose support workflow",
        "generation",
        0,
        180,
        generate(
            [
                message("system", "Choose order tracking, returns or billing."),
                message("user", run.request),
            ],
            "order tracking",
            model="router-local",
        ),
    )
    if retry:
        run.operation(
            "timeout",
            "Carrier lookup · attempt 1",
            "tool",
            190,
            1190,
            {
                "kind": "tool",
                "tool": "track_order",
                "arguments": {"order": order},
                "status": "failed",
                "error": "Carrier request timed out after 1 second.",
            },
            "lookup",
        )
    start = 1290 if retry else 190
    run.operation(
        "carrier",
        "Carrier lookup · retry" if retry else "Carrier lookup",
        "tool",
        start,
        start + 260,
        {
            "kind": "tool",
            "tool": "track_order",
            "arguments": {"order": order},
            "result": status,
            "status": "succeeded",
            "links": ["timeout"] if retry else [],
        },
        "lookup",
    )
    run.operation(
        "policy",
        "Find shipping policy",
        "retrieval",
        190,
        470,
        {
            "kind": "retrieval",
            "query": query,
            "passages": [
                {"source": "Shipping handbook §4.2", "text": policy},
                {
                    "source": "Shipping handbook §4.3",
                    "text": "Offer a refund of expedited shipping if the delivery window is missed.",
                },
            ],
        },
        "lookup",
    )
    run.operation(
        "lookup",
        "Gather order evidence",
        "workflow",
        185,
        start + 280,
        {
            "kind": "custom",
            "input": {"order": order},
            "output": {"carrier": status, "policy": policy},
        },
    )
    context = (
        f"Original estimate: {status['original_eta']}."
        if omit_delay
        else (
            f"Carrier reports {status['status']} after a weather closure. Revised estimate: {status['revised_eta']}."
        )
    )
    if not delayed:
        context = "Carrier reports in transit. Estimated delivery today."
    messages = [
        message("system", instructions),
        message("user", run.request),
        message("tool", context),
        message("system", policy),
    ]
    reply = (
        "Yes, your package will arrive today."
        if ignore_delay or omit_delay
        else "I'm sorry, the carrier reports a weather delay. Friday is the latest estimate, so I wouldn't count on it for tomorrow's trip."
    )
    if not delayed:
        reply = "The carrier estimates delivery today, but the date is not guaranteed."
    run.operation(
        "compose",
        "Write customer reply",
        "generation",
        start + 300,
        start + 970,
        generate(messages, reply, links=["carrier", "policy"]),
    )
    return run.finish(reply), run.spans


def returns():
    first = Execution(
        "04-return-window",
        "Can I return a jacket I bought 35 days ago?",
        24,
        "returns-84",
    )
    reply = (
        "Our standard return window is 30 days. Was the jacket damaged when it arrived?"
    )
    first.operation(
        "reply",
        "Ask about damage",
        "generation",
        0,
        430,
        generate(
            [
                message("system", "Ask about damage for returns after 30 days."),
                message("user", first.request),
            ],
            reply,
        ),
    )
    second = Execution(
        "05-damaged-item",
        "Yes, the zipper was broken when I opened it.",
        25,
        "returns-84",
    )
    policy = "Report a manufacturing defect within 90 days. Offer a replacement and a prepaid label."
    second.operation(
        "search",
        "Search warranty rules",
        "retrieval",
        0,
        160,
        {
            "kind": "retrieval",
            "query": "broken zipper after standard return window",
            "passages": [{"source": "Warranty §2", "text": policy}],
        },
    )
    answer = "A broken zipper qualifies for a replacement within 90 days. I can send you a prepaid label."
    second.operation(
        "answer",
        "Explain the exception",
        "generation",
        170,
        710,
        generate(
            [
                message("user", first.request),
                message("assistant", reply),
                message("user", second.request),
                message("system", policy),
            ],
            answer,
        ),
    )
    return [(first.finish(reply), first.spans), (second.finish(answer), second.spans)]


def examples():
    return [
        order_support("01-delay-dropped", 4, "NL-3812", omit_delay=True),
        order_support("02-delay-ignored", 8, "NL-4190", ignore_delay=True),
        order_support("03-carrier-retry", 15, "NL-5204", retry=True),
        *returns(),
    ]


def submit_order(order: str, delayed: bool) -> None:
    """Exercise the workflow with new fictional inputs against the running local demo."""
    import httpx

    with httpx.Client(base_url="http://127.0.0.1:8081", trust_env=False) as client:
        owner = client.get("/identity/me").raise_for_status().json()
        base = f"/api/v1/projects/{owner['project_id']}"
        credential = (
            client.post(
                base + "/ingestion-credentials",
                json={"environment_id": owner["environment_id"]},
            )
            .raise_for_status()
            .json()
        )
        try:
            trace, spans = order_support(
                f"order-{uuid.uuid4().hex[:10]}", 0, order, delayed=delayed
            )
            client.post(
                base + "/evidence/ingest",
                json={"traces": [trace], "spans": spans},
                headers={"Authorization": "Bearer " + credential["token"]},
            ).raise_for_status()
            print(f"Inspect {trace['id']} in Explore")
        finally:
            client.delete(
                base + "/ingestion-credentials/" + credential["id"]
            ).raise_for_status()


def main():
    engine = create_engine(DEMO_URL)
    owner = IdentityService(engine).personal_owner()
    app = create_app(identity_engine=engine, mode="personal")
    with TestClient(
        app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)
    ) as client:
        base = f"/api/v1/projects/{owner.project_id}"
        client.put(
            f"{base}/environments/{owner.environment_id}/content-capture",
            json={"enabled": True},
        ).raise_for_status()
        runs = examples()
        existing = client.get(
            base + "/evidence/traces", params={"environment_id": owner.environment_id}
        )
        existing.raise_for_status()
        known = {t["id"] for t in existing.json()}
        if any(trace["id"] not in known for trace, _ in runs):
            token = client.post(
                base + "/ingestion-credentials",
                json={"environment_id": owner.environment_id},
            )
            token.raise_for_status()
            for trace, spans in runs:
                client.post(
                    base + "/evidence/ingest",
                    headers={"Authorization": "Bearer " + token.json()["token"]},
                    json={"traces": [trace], "spans": spans},
                ).raise_for_status()
        path = base + "/analysis/studies"
        studies = client.get(path).json()
        study = next((s for s in studies if s["name"] == "Delivery promises"), None)
        if not study:
            study = (
                client.post(
                    path,
                    json={
                        "name": "Delivery promises",
                        "purpose": "Compare the carrier result with the model input",
                    },
                )
                .raise_for_status()
                .json()
            )
        path += f"/{study['id']}/cohorts"
        cohorts = client.get(path).raise_for_status().json()
        cohort = next(
            (c for c in cohorts if c["purpose"] == "Shipping delay investigation"), None
        )
        if not cohort:
            cohort = (
                client.post(
                    path,
                    json={
                        "purpose": "Shipping delay investigation",
                        "kind": "discovery",
                        "method": "manual",
                        "environment_id": owner.environment_id,
                        "trace_ids": [t["id"] for t, _ in runs[:3]],
                    },
                )
                .raise_for_status()
                .json()
            )
        print(
            f"Demo project {owner.project_id} environment {owner.environment_id} study {study['id']} cohort {cohort['id']}"
        )
    engine.dispose()


if __name__ == "__main__":
    if sys.argv[1:] == ["--provision"]:
        provision()
    elif (
        len(sys.argv) == 4
        and sys.argv[1] == "--order"
        and sys.argv[3] in ("delayed", "on-time")
    ):
        submit_order(sys.argv[2], sys.argv[3] == "delayed")
    elif len(sys.argv) == 1:
        main()
    else:
        raise SystemExit(
            "Usage: seed_demo.py [--provision | --order ID delayed|on-time]"
        )

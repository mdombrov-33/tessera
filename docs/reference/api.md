# Public API and integration contract

> Target contract; exact endpoint and schema definitions are produced during implementation.

Use REST with versioned `/api/v1` resource endpoints, FastAPI/Pydantic as the schema source, generated OpenAPI clients and SSE for live progress. The platform owns the public contract; SDKs and CLI use it rather than duplicate backend semantics. ORM models remain private. OTLP ingestion is a separate standard protocol surface.

## Conventions

- Cursor pagination for large lists, stable ordering, validated typed filters, bounded batch operations and structured machine-readable errors.
- Cookie sessions for browser use, scoped service credentials for ingestion and automation; resource authorization on every request.
- Idempotency for retryable mutations, ingestion and task submissions; optimistic concurrency for editing drafts. Publish immutable revisions with explicit provenance.
- Long-running requests create durable run resources; return a resource identifier and inspect or cancel via explicit action endpoints. SSE is advisory delivery of typed state changes; recovery uses a durable cursor or state reconciliation. A disconnected client does not cancel a run.
- Additive changes where possible, documented breaking changes and deprecations. Validate generated artifacts against schema in CI; never hand-edit generated clients.

## Resource families

Workspaces, projects, environments, applications, components, traces, sessions, artifacts, studies, failure modes, campaigns, annotations, rubrics, datasets, evaluators, suites, experiments, runs, monitoring policies, alerts, improvements, integrations, credentials and audit events. Illustrative actions: `POST /api/v1/evaluators/{id}/publish`, `POST /api/v1/experiments/{id}/run`, `POST /api/v1/runs/{id}/cancel`, `GET /api/v1/runs/{id}/events`. These are not live endpoints.

## Client generation

Frontend and TypeScript SDK: openapi-typescript/openapi-fetch transport with ergonomic handwritten SDK facade. Go CLI: oapi-codegen. Python SDK: generated transport and handwritten sync/async facade. Exact generator for Python and serialization contracts require a spike. No GraphQL, mandatory gRPC or API gateway.

## Progress events

Illustrative events: `run.started`, `task.started`, `task.completed`, `task.retry_scheduled`, `task.failed`, `run.progress`, `run.completed`, `run.cancelled`. Include resource/revision ID, event ID/cursor and correlation metadata as applicable. Never put raw secrets or evidence into progress events; enforce stream scope. DB state is authoritative.

See [durable execution](../architecture/execution.md), [identity](../security/identity.md) and [SDK](sdk.md).

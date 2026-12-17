# Native metadata ingestion (first increment)

This API is under development. A project owner creates a credential using `POST /api/v1/projects/{project_id}/ingestion-credentials`, with the same browser authentication and CSRF protections as other account changes. The response contains an `id` and a `token`; the token is returned only once. Revoke it with `DELETE /api/v1/projects/{project_id}/ingestion-credentials/{id}`. Personal mode uses the local owner. In shared mode sign in first and provide the same-origin and CSRF headers. Protect the token like a password.

Send JSON to `POST /api/v1/projects/{project_id}/evidence/ingest` with `Authorization: Bearer <token>`. For example:

```json
{
  "traces": [{"id": "example-trace", "outcome": "succeeded"}],
  "spans": [{"id": "example-span", "trace_id": "example-trace", "name": "retrieve"}]
}
```

Traces accept `id`, `outcome`, `started_at`, and `ended_at`; spans accept `id`, `trace_id`, `name`, `parent_id`, `semantic_type`, `started_at`, and `ended_at`. Timestamps must include a timezone. Use non-sensitive IDs and names: these fields are persisted and are not a redaction mechanism. Prompts, responses, attributes and other unsupported fields are rejected. The limit is 256 KiB and 100 records of each kind per request. A span's trace must already exist or be in the same batch; its parent can arrive later.

The whole batch is transactional. An identical retry succeeds; reusing an ID with different metadata returns a conflict. Records cannot currently be updated, so send final metadata when available. Read traces with `GET /api/v1/projects/{project_id}/evidence/traces` and spans with `GET /api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans`. Both require an authorized browser identity; `limit` (1–100) and `after` (last returned ID) provide pagination. A service credential only permits ingestion.

There is no viewer, SDK, arbitrary content capture, mutable span lifecycle, evaluation or persisted snapshot in this increment. The full [TRC-002 plan](../../harness/plans/active/TRC-002.md) remains in progress.

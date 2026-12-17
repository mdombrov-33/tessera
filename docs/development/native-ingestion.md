# Native metadata ingestion (first increment)

This API is under development. A project owner creates a credential using `POST /api/v1/projects/{project_id}/ingestion-credentials`, with the same browser authentication and CSRF protections as other account changes. The response contains an `id` and a `token`; the token is returned only once. Revoke it with `DELETE /api/v1/projects/{project_id}/ingestion-credentials/{id}`. Personal mode uses the local owner. In shared mode sign in first and provide the same-origin and CSRF headers. Protect the token like a password.

Send JSON to `POST /api/v1/projects/{project_id}/evidence/ingest` with `Authorization: Bearer <token>`. For example:

```json
{
  "traces": [{"id": "example-trace", "outcome": "succeeded"}],
  "spans": [{"id": "example-span", "trace_id": "example-trace", "name": "retrieve"}]
}
```

Traces accept `id`, `revision`, `outcome`, `started_at`, and `ended_at`; spans accept `id`, `trace_id`, `name`, `parent_id`, `semantic_type`, `started_at`, and `ended_at`. Timestamps must include a timezone. Use non-sensitive IDs and names: these fields are persisted and are not a redaction mechanism. Prompts, responses, attributes and other unsupported fields are rejected. The limit is 256 KiB and 100 records of each kind per request. A span's trace must already exist or be in the same batch; its parent can arrive later.

The whole batch is transactional. A trace starts at revision 1 (the default); send its complete new state with revision 2, then 3, and so on. An identical retry of its current revision succeeds. Older, skipped or conflicting revisions return HTTP 409, as do changes to a terminal outcome (`succeeded`, `failed` or `cancelled`). A supplied timestamp cannot be changed or removed. Unknown and running traces can progress to a final outcome; Tessera does not infer failure when a trace stops reporting. Spans remain immutable. Read traces with `GET /api/v1/projects/{project_id}/evidence/traces` and spans with `GET /api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans`. Both require an authorized browser identity; `limit` (1–100) and `after` (last returned ID) provide pagination. A service credential only permits ingestion.

Only the current trace revision is stored. Historical versions and persisted evaluation snapshots do not yet exist, so these records cannot yet support reproducible evaluation inputs. There is no viewer, SDK, arbitrary content capture, mutable span lifecycle or evaluation in this increment. The full [TRC-002 plan](../../harness/plans/active/TRC-002.md) remains in progress.

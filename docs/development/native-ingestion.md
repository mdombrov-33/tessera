# Native metadata ingestion (first increment)

Credential creation accepts an optional `environment_id` belonging to the project. Evidence
ingested using that credential is associated with that environment; a credential for a different
environment cannot append to an existing trace. Omitting the environment retains project-scoped
behavior. Previously stored credentials and traces remain unscoped; they are not assigned to the
default environment. Trace list, revision, span list and span version reads accept an optional
`environment_id` query to restrict results. Authorization remains project-based.

This API is under development. A project owner creates a credential using `POST /api/v1/projects/{project_id}/ingestion-credentials`, with the same browser authentication and CSRF protections as other account changes. The response contains an `id` and a `token`; the token is returned only once. Revoke it with `DELETE /api/v1/projects/{project_id}/ingestion-credentials/{id}`. Personal mode uses the local owner. In shared mode sign in first and provide the same-origin and CSRF headers. Protect the token like a password.

Send JSON to `POST /api/v1/projects/{project_id}/evidence/ingest` with `Authorization: Bearer <token>`. For example:

```json
{
  "traces": [{"id": "example-trace", "outcome": "succeeded"}],
  "spans": [{"id": "example-span", "trace_id": "example-trace", "name": "retrieve"}]
}
```

Traces accept `id`, optional `session_id`, `revision`, `outcome`, `started_at`, and `ended_at`; spans accept `id`, `trace_id`, `name`, `parent_id`, `semantic_type`, `started_at`, and `ended_at`. A session ID is an explicit project-scoped relationship, not inferred from timing or other metadata. A trace's session identity, including its absence, is fixed on first ingestion; changing it on a later revision is a conflict. OTLP mapping does not currently capture session identity. Timestamps must include a timezone. Use non-sensitive IDs and names: these fields are persisted and are not a redaction mechanism. Prompts, responses, attributes and other unsupported fields are rejected. The limit is 256 KiB and 100 records of each kind per request. A span's trace must already exist or be in the same batch; its parent can arrive later.

Explore selects either a project environment or the unscoped collection. Session lists and trace filters use persisted metadata, ordered by session ID or trace ID respectively. Trace filters support exact session ID, literal trace ID prefix, and execution outcome; filters apply before pagination. The `after` cursor is the last ID on the preceding page. `unscoped=true` selects only records with no recorded environment; it must not be combined with `environment_id`. Existing calls without either selector retain their project-wide behavior. Session listing and explorer captures require an explicit scope. Captures preserve the selected trace revision and span membership even if another trace joins its session later.

The whole batch is transactional. A trace starts at revision 1 (the default); send its complete new state with revision 2, then 3, and so on. An identical retry of its current revision succeeds. Older, skipped or conflicting revisions return HTTP 409, as do changes to a terminal outcome (`succeeded`, `failed` or `cancelled`). A supplied timestamp cannot be changed or removed. Unknown and running traces can progress to a final outcome; Tessera does not infer failure when a trace stops reporting. Spans remain immutable. Read traces with `GET /api/v1/projects/{project_id}/evidence/traces` and spans with `GET /api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans`. Trace and span reads, including revisions, versions and diagnostics, require an authorized browser identity and exactly one scope: `environment_id` or `unscoped=true`. The `limit` (1–100) and `after` (last returned ID) provide pagination. A service credential only permits ingestion.

Retrieve a stored revision with `GET /api/v1/projects/{project_id}/evidence/traces/{trace_id}/revisions/{revision}` using an authorized browser identity. The response is 404 when that revision is unavailable. An upgrade preserves the current revision of each existing trace; earlier overwritten revisions cannot be recovered. Newly accepted revisions are retained. Immutable spans have version `1` and can be retrieved at `GET /api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans/{span_id}/versions/1`.

An authorized member can create a fixed selection with `POST /api/v1/projects/{project_id}/evidence/snapshots` using the normal browser mutation protections. Supply `target` as a project-scoped trace or span reference and `evidence` as an explicit list of `{ "target": <reference>, "version_id": "<version>" }` entries, all from that trace. Retrieve it with `GET /api/v1/projects/{project_id}/evidence/snapshots/{id}`. Ingesting later revisions or spans does not change the saved selection. Unsupported, missing, duplicate or cross-project selections are rejected. The API currently captures metadata only; no provenance beyond the available references is inferred. Availability records reflect creation and do not implement an erasure or retention pipeline. There is no viewer, SDK, arbitrary content capture, mutable span lifecycle or evaluation in this increment. See the completed [TRC-002 plan](../../harness/plans/completed/TRC-002.md) for verification and review.

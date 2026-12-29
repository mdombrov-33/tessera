# Native trace ingestion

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

Traces accept `id`, optional `session_id`, `revision`, `outcome`, `started_at`, and `ended_at`; spans accept `id`, `trace_id`, `name`, `parent_id`, `semantic_type`, `started_at`, and `ended_at`. A session ID is an explicit project-scoped relationship, not inferred from timing or other metadata. A trace's session identity, including its absence, is fixed on first ingestion; changing it on a later revision is a conflict. OTLP mapping does not currently capture session identity. Timestamps must include a timezone. Use non-sensitive IDs and names: these fields are persisted and are not a redaction mechanism. Use the optional typed content fields below. Arbitrary attributes and unsupported fields are rejected. The limit is 256 KiB and 100 records of each kind per request. A span's trace must already exist or be in the same batch; its parent can arrive later.

Explore selects either a project environment or the unscoped collection. Session lists and trace filters use persisted metadata, ordered by session ID or trace ID respectively. Trace filters support exact session ID, literal trace ID prefix, and execution outcome; filters apply before pagination. The `after` cursor is the last ID on the preceding page. `unscoped=true` selects only records with no recorded environment; it must not be combined with `environment_id`. Existing calls without either selector retain their project-wide behavior. Session listing and explorer captures require an explicit scope. Captures preserve the selected trace revision and span membership even if another trace joins its session later.

The whole batch is transactional. A trace starts at revision 1 (the default); send its complete new state with revision 2, then 3, and so on. An identical retry of its current revision succeeds. Older, skipped or conflicting revisions return HTTP 409, as do changes to a terminal outcome (`succeeded`, `failed` or `cancelled`). A supplied timestamp cannot be changed or removed. Unknown and running traces can progress to a final outcome; Tessera does not infer failure when a trace stops reporting. Spans remain immutable. Read traces with `GET /api/v1/projects/{project_id}/evidence/traces` and spans with `GET /api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans`. Trace and span reads, including revisions, versions and diagnostics, require an authorized browser identity and exactly one scope: `environment_id` or `unscoped=true`. The `limit` (1–100) and `after` (last returned ID) provide pagination. A service credential only permits ingestion.

Retrieve a stored revision with `GET /api/v1/projects/{project_id}/evidence/traces/{trace_id}/revisions/{revision}` using an authorized browser identity. The response is 404 when that revision is unavailable. An upgrade preserves the current revision of each existing trace; earlier overwritten revisions cannot be recovered. Newly accepted revisions are retained. Immutable spans have version `1` and can be retrieved at `GET /api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans/{span_id}/versions/1`.

An authorized member can create a fixed selection with `POST /api/v1/projects/{project_id}/evidence/snapshots` using the normal browser mutation protections. Supply `target` as a project-scoped trace or span reference and `evidence` as an explicit list of `{ "target": <reference>, "version_id": "<version>" }` entries, all from that trace. Retrieve it with `GET /api/v1/projects/{project_id}/evidence/snapshots/{id}`. Ingesting later revisions or spans does not change the saved selection. Unsupported, missing, duplicate or cross-project selections are rejected. Availability records reflect creation and do not implement an erasure or retention pipeline.

## Opt-in content

An owner can enable content for one environment with a browser-authenticated PUT to `/api/v1/projects/{project_id}/environments/{environment_id}/content-capture` and body `{"enabled":true}`. Shared mode requires the usual CSRF header. Use a credential bound to that environment. The default is off. Disabling collection rejects new content batches and leaves previously captured versions readable. Unscoped credentials cannot submit content.

Send only approved text and structured values. Redact at the source and set `redacted` on affected content. Capture the actual messages at the model boundary, including any transformations of tool results. For example, a lookup and the generation that follows it can be sent together.

```json
{
  "traces": [{
    "id": "run-42", "outcome": "succeeded",
    "content": {"request": "Is the blue coat available?", "reply": "It is sold out."}
  }],
  "spans": [
    {
      "id": "stock", "trace_id": "run-42", "name": "Check stock", "semantic_type": "tool",
      "content": {"kind": "tool", "tool": "inventory", "arguments": {"sku": "coat-blue"}, "result": {"units": 0}}
    },
    {
      "id": "answer", "trace_id": "run-42", "name": "Compose answer", "semantic_type": "generation",
      "content": {
        "kind": "generation", "model": "support-model", "links": ["stock"],
        "messages": [{"role": "user", "text": "Is the blue coat available?"}, {"role": "tool", "text": "0 units"}],
        "output": "It is sold out."
      }
    }
  ]
}
```

Use `retrieval` for a query and ordered passages with text and optional source IDs. Use `custom` for structured input and output on other operations. A span can report status, sanitized error text and links to other spans in its trace. Generation supports parameters, input and output token counts and finish reason. The batch limit still applies. Text fields allow up to 32,768 characters, messages and passages up to 100 items each, and structured values up to eight levels and 1,024 nodes per value.

Trace and span list responses omit content. Read a trace or span by ID for details. On a captured trace use the `selected` query parameter to retrieve the original span content alongside the selected trace revision. Later ingestion cannot change that selection. OpenTelemetry continues to use the separate metadata mapping.

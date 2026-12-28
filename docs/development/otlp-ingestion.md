# OTLP trace ingestion

The development receiver accepts OTLP/HTTP binary protobuf at
`/api/v1/projects/{project_id}/otlp/v1/traces` with an `Authorization: Bearer <project-ingestion-token>` header. Exporters must use the project-specific URL. Do not put real credentials in configuration checked into Git. Identity and gzip encodings are supported; both encoded and decoded bodies are limited to 256 KiB and a request may contain at most 100 spans. OTLP JSON, gRPC, logs and metrics are not supported.

For an OTLP exporter that supports the standard environment variables, set
`OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf`,
`OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://your-tessera-host/api/v1/projects/PROJECT_ID/otlp/v1/traces`,
and `OTEL_EXPORTER_OTLP_TRACES_HEADERS=Authorization=Bearer%20PROJECT_TOKEN`.
Supply the real token through a secret mechanism; these values are placeholders.

Mapping `otlp-traces-v1` preserves nonzero OTLP trace and span IDs as lowercase hexadecimal, the parent ID and timestamps. The trace begins with an unknown outcome; a span ending does not prove the trace is complete. Span kind and status codes are available in per-span diagnostics. For privacy, arbitrary span names are replaced with `span` or the mapped semantic type. Resource, scope and span attributes, events, links, status messages and trace state are not retained; diagnostics report excluded categories without their values.

The only interpreted attribute is `gen_ai.operation.name`: `chat`, `generate_content`, `text_completion`, and `embeddings` map to generation; `execute_tool` maps to tool; `retrieval` maps to retrieval. Unknown values remain generic. Capabilities are observations of individual spans, not claims about an entire application. Absent capabilities are unobserved, not proof that instrumentation or functionality is missing.

Authenticated project members can inspect a span at `/api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans/{span_id}/diagnostics`. The response includes the mapping version, status and kind codes, observed and unobserved capabilities, and excluded categories. Identical retained metadata can be retried. Identity conflicts are reported as rejected spans in an OTLP partial-success response; exporters must not retry a partial-success response. A trace already owned by native ingestion is not silently adopted by OTLP.

The initial receiver has been verified with protobuf integration fixtures. Broader compatibility review and a smoke test with an independently configured exporter remain follow-up work; see the [completed plan](../../harness/plans/completed/TRC-003.md) for evidence and limitations.

# OpenTelemetry and integration normalization

OpenTelemetry-first interoperability with native SDKs and imports feeding one canonical execution model. Support OTLP/HTTP protobuf first, HTTP JSON compatibility and OTLP/gRPC through an optional Collector initially. A Collector is not mandatory. Preserve original span IDs, trace context, parent relationships, links, events, resource and custom attributes subject to capture policy. Accept incomplete executions and show evidence gaps. General infrastructure metrics ingestion is outside initial scope.

Normalize versioned GenAI semantic conventions, custom mappings and framework attributes into canonical span kinds and typed evidence. Preserve mapping revision, source provenance and original data only when allowed. Deduplicate multiple sources without silently merging conflicting evidence; unknown fields and absent data are not inferred. Diagnostics identify observed capabilities (generation, tool execution, retrieval, session, state, usage) based on evidence rather than integration brand.

Illustrative configuration:

```sh
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://localhost:8080/v1/traces
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_TRACES_HEADERS="Authorization=Bearer ${TESSERA_TOKEN}"
```

Validate endpoint, protocol and actual authentication before publication. Bound request size, batch count, decompression and parsing resources, authorize project/environment from credential, sanitize before persistence, handle partial success and retries according to OTLP semantics.

## Priorities

Core: OTLP, Python and TypeScript SDKs. Model adapters: OpenAI, Anthropic and OpenAI-compatible endpoints including local models. Initial framework candidates: LangChain, LangGraph, OpenAI Agents SDK, Vercel AI SDK. Later candidates: Mastra, Pydantic AI, LlamaIndex, CrewAI. Selected external platform import/export adapters and custom mapping profiles; exact first-release adapter set depends on implementation demand and cost. Avoid duplicate wrappers for already compatible instrumentations.

Maintain recorded conformance fixtures, supported convention versions, mapping examples, integration compatibility and missing-evidence diagnostics. Operational telemetry for Tessera itself must not recursively ingest into user evaluations.

See [execution evidence](../product/execution-evidence.md), [SDK](sdk.md), [data governance](../security/data-governance.md). Standard references: [OTLP](https://opentelemetry.io/docs/specs/otlp/), [GenAI conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/).

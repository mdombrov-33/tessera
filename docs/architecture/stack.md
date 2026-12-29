# Technology stack

Accepted technology choices are target architecture, not installed dependencies. Pin exact versions in native manifests and lockfiles as each feature begins; use compatibility spikes for risky components.

| Layer | Baseline | Add when justified by implemented features |
|---|---|---|
| Python platform | Python, uv, FastAPI, Uvicorn, Pydantic v2, pydantic-settings, SQLAlchemy 2, Psycopg 3, Alembic, HTTPX, structlog | Procrastinate (durable jobs), NumPy/SciPy/Polars, PyArrow when needed |
| Identity | PostgreSQL sessions, pwdlib Argon2id, scoped hashed API tokens, cryptography for recoverable secrets | Authlib/OIDC, external secret stores |
| Persistence | PostgreSQL + pgvector, FTS, JSONB, filesystem artifacts | S3-compatible object store, measured partitioning/ANN |
| Web | React 19, TypeScript, Vite, Bun, TanStack Router/Query, shadcn/ui customized with Tailwind v4, Dockview | Zustand, TanStack Table/Virtual, ECharts, custom SVG/Canvas, React Flow, CodeMirror 6, React Hook Form/Zod, cmdk, Phosphor and Tessera domain marks, Motion |
| Contracts | OpenAPI, openapi-typescript/openapi-fetch, oapi-codegen, generated Python transport | Versioned native portable resource schemas |
| CLI | Go, Cobra, Huh, Bubble Tea, Lip Gloss, Bubbles, net/http, slog, GoReleaser | Testify and terminal-specific helpers when needed |
| SDKs | Python and TypeScript, optional OTLP/OpenTelemetry instrumentation | Optional framework-specific adapters |
| Engineering | Just, Ruff, mypy, pytest, Biome, tsc, Vitest, Go testing, GitHub Actions | Testcontainers, pytest-asyncio, Hypothesis, RTL, Playwright, accessibility/visual tests |
| Deployment | Docker, Compose v2, Buildx, GHCR, named volumes | Reverse proxy/TLS, external PostgreSQL/artifacts, independently scaled workers |
| Observability | structlog, OpenTelemetry, health/readiness, Prometheus-compatible metrics | Collector, Prometheus server, Grafana, Loki |
| Docs | Markdown | Customized VitePress and GitHub Pages |

Avoid mandatory Redis, Kubernetes/Helm, Terraform, separate vector database, Kafka, Node production server, Storybook, heavyweight monorepo tools or a custom agent runtime. Separate operational telemetry from user evidence. No speculative package installation.

See [platform](platform.md), [execution](execution.md), [frontend](frontend.md), [identity](../security/identity.md), [quality](../development/quality.md), [deployment](../deployment/topology.md) and [CLI](../reference/cli.md).

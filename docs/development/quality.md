# Engineering quality and observability

> Target specification. This describes intended behavior, not currently shipped functionality.

Tests, operational instrumentation, CI and correctness checks.

## Production-oriented testing and optional observability infrastructure

pytest, pytest-asyncio, Testcontainers real PostgreSQL, Hypothesis where useful; Vitest, React Testing Library for meaningful component behavior, Playwright E2E and selective visual/accessibility testing; CLI native language tests; no Storybook. Known-answer and reference-implementation tests for statistical metrics (agreement, corrected prevalence, TPR/TNR, CI), evaluation verdict/coverage semantics, privacy and authorization, ingestion duplicates/out-of-order, partition/lineage, config round trip, task crash/retry/cancel and migration tests, critical UI review/workspace flows. Mock provider responses for ordinary PRs; optional real-provider suite. Structured logs (structlog), OpenTelemetry instrumentation, Prometheus-compatible metrics, health/readiness, correlation IDs, built-in diagnostics. External collector/Prometheus/Grafana/Loki optional, no required Sentry/Langfuse, no mandatory telemetry export. Internal operational telemetry separate from user traces to prevent recursive ingestion and invalid measurements. Ruff/mypy/uv, Biome/tsc/Bun, Just, generated OpenAPI consistency, GitHub Actions, Dependabot/dependency and secret scanning, Trivy/container scanning, release smoke and artifact integrity tests. Dogfood evaluation for own AI-assisted features once engine exists; conventional security tests remain independent; foundational build/test must not require existing Tessera installation. Avoid arbitrary coverage targets or infrastructure bloat.

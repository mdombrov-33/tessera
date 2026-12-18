# Architecture

Tessera is a self-hosted evaluation platform. The target architecture is a Python domain-oriented modular monolith with independent API, worker and scheduler entrypoints, PostgreSQL persistence, a compiled React web workbench, external application integrations, and a Go CLI. The repository is an early scaffold; see `just status` for implementation state. Use this map to find the sections and detailed specifications relevant to a change.

![Platform architecture](docs/diagrams/platform.svg)

## Domain ownership

| Domain | Owns |
|---|---|
| Identity & projects | Actors, memberships, workspace/project/environment scope, credentials and review authority |
| Evidence | Sessions, traces, spans, artifacts, capture/mapping and immutable evaluation snapshots |
| Analysis & review | Studies, cohorts, observations, failure modes, rubrics, campaigns, labels |
| Datasets | Examples, expectations, immutable revisions, partitions and provenance |
| Evaluation | Criteria, evaluator/suite revisions, validation and typed results |
| Execution | Runs, tasks, attempts, leases, budgets, cancellation, recovery |
| Experiments | Variants, comparability, regression suites, policies and decisions |
| Monitoring | Triggers, sampling, drift, alerts and outcomes |
| Improvement | Hypotheses, interventions, verification and reports |

These are ownership boundaries, not mandatory independent services. Define public module interfaces before introducing cross-domain calls. HTTP handlers authorize/validate and delegate to application services; domain logic must not depend on FastAPI or UI. Persistence belongs to the owning module; do not reach into another module's private repository. Shared infrastructure contains generic mechanisms, not displaced domain logic. Frontend accesses public API only. Generate transport clients from the API contract. Native workers share domain logic; custom runners execute outside trusted core.

![Conceptual domain model](docs/diagrams/domain-model.svg)

## Source layout (target, create as implementation begins)

```text
backend/       Python platform, migrations, domain and integration tests
frontend/      React workbench, generated client, frontend tests
cli/           Go CLI module
sdks/          Python and TypeScript SDK packages
contracts/     Generated OpenAPI / portable schemas
deploy/       Compose profiles, packaging templates
examples/      Runnable integrations using public APIs
tests/        Cross-component and installation tests
```

Independent manifests and lockfiles, native language tooling, one Justfile. No Nx/Bazel/Turborepo, Storybook, mandatory Kubernetes, Redis, separate vector DB, or mandatory monitoring stack. Introduce dependencies only with implemented use and tests.

## Detailed specifications

- [Consolidated technology stack](docs/architecture/stack.md)
- [Backend module structure](docs/architecture/backend.md)
- [Platform stack and persistence](docs/architecture/platform.md)
- [Durable execution](docs/architecture/execution.md) · [execution diagram](docs/diagrams/execution.svg)
- [Frontend architecture](docs/architecture/frontend.md)
- [Identity and security](docs/security/identity.md) · [data governance](docs/security/data-governance.md) · [trust boundaries](docs/security/trust-boundaries.md)
- [Deployment](docs/deployment/topology.md) and [release policy](docs/deployment/releases.md)
- [Public API](docs/reference/api.md), [SDK](docs/reference/sdk.md), [telemetry](docs/reference/telemetry.md), [CLI](docs/reference/cli.md)
- [ADRs](docs/adr/README.md), [glossary](docs/GLOSSARY.md), [product specification index](docs/README.md)

## Open implementation decisions

Exact dependency versions, physical schema, API and role matrix, queue transactional enqueue/reconciliation, lease/cancellation behavior, mapping schema, artifact deletion/recovery, SDK/CLI signatures, final logo/tokens and accessibility, scale targets, package namespaces and provider compatibility. Spike risky boundaries before committing to detailed implementations. Record decisions in ADRs; do not silently revise product semantics.

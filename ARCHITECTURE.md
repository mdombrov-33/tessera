# Architecture

Tessera is a self-hosted evaluation platform. Use the [registry](harness/features.json) or `just status` for implementation coverage and the [product specifications](docs/README.md) for future behavior.

## Running system

The root Go launcher verifies and starts the standalone executable. The CLI manages a private runtime with PostgreSQL and pgvector, a Python API and the compiled React workbench. The backend serves the browser over loopback HTTPS. Application integrations send scoped evidence to the API. Explore and Analyze read that evidence through the same authorized service. Explicit Compose deployments use a separate build of the CLI.

## Target domain ownership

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

## Source layout

| Path | Responsibility |
| --- | --- |
| [internal/launcher](internal/launcher) | Download and verify the pinned runtime |
| [cli/internal](cli/internal) | Setup, capture integration, service lifecycle and browser access |
| [scripts](scripts) | Package, serve and verify standalone runtimes |
| [backend/src/tessera_backend/api](backend/src/tessera_backend/api) | HTTP routes, authentication and workbench serving |
| [backend/src/tessera_backend/domains](backend/src/tessera_backend/domains) | Domain services and persistence |
| [backend/migrations](backend/migrations) | Database revisions |
| [frontend/src](frontend/src) | Workbench components, features and API access |
| [tests](tests) | Cross-component and installation checks |

## Detailed specifications

- [Consolidated technology stack](docs/architecture/stack.md)
- [Backend module structure](docs/architecture/backend.md)
- [Platform stack and persistence](docs/architecture/platform.md)
- [Durable execution](docs/architecture/execution.md)
- [Frontend architecture](docs/architecture/frontend.md)
- [Identity and security](docs/security/identity.md) · [data governance](docs/security/data-governance.md) · [trust boundaries](docs/security/trust-boundaries.md)
- [Deployment](docs/deployment/topology.md) and [release policy](docs/deployment/releases.md)
- [Public API](docs/reference/api.md), [SDK](docs/reference/sdk.md), [telemetry](docs/reference/telemetry.md), [CLI](docs/reference/cli.md)
- [ADRs](docs/adr/README.md), [glossary](docs/GLOSSARY.md), [product specification index](docs/README.md)

## Open implementation decisions

Exact dependency versions, physical schema, API and role matrix, queue transactional enqueue/reconciliation, lease/cancellation behavior, mapping schema, artifact deletion/recovery, SDK/CLI signatures, final logo/tokens and accessibility, scale targets, package namespaces and provider compatibility. Spike risky boundaries before committing to detailed implementations. Record decisions in ADRs; do not silently revise product semantics.

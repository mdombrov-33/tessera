# Documentation

- **Install and connect an app** — [Go launcher or standalone executable](reference/cli.md#install-the-personal-cli), [capture](reference/cli.md#supported-application-capture) and [recovery](reference/cli.md#stop-recover-or-change-installations).
- **Contribute** — [Workflow](development/workflow.md), [toolchain](development/toolchain.md), [verification](development/verification.md) and [local CLI builds](../cli/README.md).
- **Resume work** — [Handoff](../harness/handoff.md), [feature registry](../harness/features.json) and [active plans](../harness/plans/active/README.md). Run `just next` and `just feature <id>` for current status and dependencies.
- **Understand the product** — [Purpose](../PRODUCT.md), [glossary](GLOSSARY.md), [running system](../ARCHITECTURE.md), [decisions](adr/README.md) and [roadmap](development/roadmap.md).
- **Prepare a release** — [Release policy](deployment/releases.md), [changelog](../CHANGELOG.md) and [installation evidence](../harness/plans/active/FND-005.md).

The specifications below describe intended behavior. Check implementation status in the registry and use the linked plans for dated evidence.

## Target specifications and engineering references

- [Product scope and principles](product/overview.md) — Target product, audience, boundary and human authority.
- [Installation and onboarding](product/installation.md) — Installation experience, integration, model connections and configuration ownership.
- [Execution evidence and exploration](product/execution-evidence.md) — Canonical domain, instrumentation, trace explorer and capture lifecycle.
- [Error analysis and failure taxonomies](product/error-analysis.md) — Evidence-led discovery, coding, failure modes and prevalence.
- [Human review and label authority](product/human-review.md) — Rubrics, independent reviews, adjudication, calibration and labels.
- [Datasets and reference expectations](product/datasets.md) — Examples, synthetic scenarios, lineage, isolation and exchange.
- [Evaluator engine and execution](product/evaluators.md) — Atomic evaluations, suites, implementations, runner boundaries and judge authoring.
- [Evaluator validation and statistical validity](methodology/measurement-validity.md) — Empirical alignment, corrected estimation, uncertainty and operational trust.
- [Durable evaluation execution](architecture/execution.md) — Run/task/attempt semantics, scheduling and recovery.
- [Experiments, regression and CI](product/experiments.md) — Controlled comparisons, baselines, gates and governance.
- [Conversational evaluation and simulation](product/conversations.md) — Session-level evaluation, state, scenarios, perturbations and recovery.
- [Retrieval and RAG evaluation](product/retrieval.md) — Retrieval evidence, ranking, generation, context and acquisition.
- [Agent and tool evaluation](product/agents.md) — Behavioral contracts, tools, trajectories, handoffs, fixtures and adversarial evaluation.
- [Multimodal evidence and artifacts](product/artifacts.md) — Artifact lineage, local evidence and processing diagnostics.
- [Production monitoring](product/monitoring.md) — Passive evaluation, sampling, uncertainty, alerts, drift, outcomes and guardrails.
- [Analytics and improvement](product/improvement.md) — Exploratory analysis, evidence-backed intervention and verification.
- [Workbench and interaction model](design/workbench.md) — Navigation, docking, editors and actions.
- [Personal installation CLI design](design/cli.md) — Proposed setup, startup, status and diagnostic flows.
- [Editorial Instrumentation](design/identity.md) — Visual identity, themes, customization and craftsmanship.
- [Analytical visualization vocabulary](design/visualizations.md) — Signature visualizations and evidence-linked drilldown.
- [Identity, access and review authority](security/identity.md) — Authentication, authorization and independent review.
- [Sensitive data, credentials and audit](security/data-governance.md) — Privacy boundaries, retention, erasure, credential storage and accountability.
- [Trust boundaries and secure operations](security/trust-boundaries.md) — Execution isolation, threat prevention, diagnostics and deployment safety.
- [Backend module structure](architecture/backend.md) — Routes, schemas, services, persistence and dependency rules.
- [Platform architecture and persistence](architecture/platform.md) — Language ownership, modular monolith, PostgreSQL and artifacts.
- [Frontend architecture](architecture/frontend.md) — React workbench, dependency selection and state ownership.
- [Deployment topology](deployment/topology.md) — Standalone runtime, Compose profiles, persistence and operations.
- [Backend operational logging](development/logging.md) — Logging configuration, safe events and contributor guidance.
- [Native metadata ingestion](development/native-ingestion.md) — Current first-increment API and limitations.
- [OTLP trace ingestion](development/otlp-ingestion.md) — In-progress receiver, mapping and capture limits.
- [Engineering quality and observability](development/quality.md) — Tests, operational instrumentation, CI and correctness checks.

## Cross-cutting references

- [Technology stack](architecture/stack.md)
- [Methodology](methodology/README.md) and [statistical contracts](methodology/statistical-contracts.md)
- [Shared workbench and CLI design decision](adr/057-one-identity-for-workbench-and-cli.md)
- [Visual references](design/references.md)
- [Diagrams](diagrams/README.md)
- [API](reference/api.md) · [SDK](reference/sdk.md) · [Telemetry](reference/telemetry.md) · [CLI](reference/cli.md)
- [Local HTTPS and browser trust research](development/local-https-trust-research.md) — Options and trade-offs for personal installations.

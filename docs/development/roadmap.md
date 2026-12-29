# Implementation roadmap

Deliver incremental vertical slices. Each slice includes relevant persistence, domain, API, user-facing integration, tests and docs, not horizontal batches of unverified infrastructure. M00 precedes product work. The roadmap is a planning target, not a release-date promise. The detailed feature breakdown is a starting proposal; refine scope and dependencies through approved plans.

| Milestone | Release target | Goal |
|---|---|---|
| M00 — Development harness | Foundation | Establish a reproducible repository baseline and public design source of truth. |
| M01 — Application foundation | Foundation | Bootstrap Python, TS and Go projects incrementally; identity, DB, shell and deployment. |
| M02 — Execution evidence | Foundation | Ingest and explore versioned traces with authentic evidence. |
| M03 — Error analysis | v0.1 Analyze | Discover and measure observed failure modes. |
| M04 — Human review | v0.1 Analyze | Calibrated independent review and authority. |
| M05 — Datasets | v0.1 Analyze | Curate portable immutable evaluation datasets. |
| M06 — Evaluation engine | v0.2 Measure | Execute deterministic, judge and external evaluators reliably. |
| M07 — Measurement validity | v0.2 Measure | Empirically validate judges and quantify uncertainty. |
| M08 — Experiments and regression | v0.2 Measure | Compare variants and gate releases using evidence. |
| M09 — Conversation evaluation | v0.3 Specialize | Assess session behavior, simulations and perturbations. |
| M10 — Retrieval evaluation | v0.3 Specialize | Assess retrieval and generation independently. |
| M11 — Agent evaluation | v0.3 Specialize | Assess tools, contracts, trajectories and adversarial cases. |
| M12 — Production monitoring | v0.4 Improve | Measure representative production traffic asynchronously. |
| M13 — Improvement workflows | v0.4 Improve | Link discovery to intervention and independent verification. |
| M14 — Advanced capabilities | v0.4 Improve | Extend multimodal, integration and advanced workflow coverage. |
| M15 — Stabilization | v1.0 Stable | Verify compatibility, operations, security and release readiness. |

## Application onboarding

The first real application check uses the native evidence API in [TRC-006](../../harness/plans/active/TRC-006.md). [TRC-007](../../harness/plans/active/TRC-007.md) extends that journey from a downloaded CLI through repository initialization, scoped capture and inspection. It depends on the installation foundation and native content capture. TRC-005 covers broader SDK instrumentation and isolated demo onboarding. Use the [registry](../../harness/features.json) for current status.

## Release boundaries

- v0.1 Analyze: usable evidence ingestion, error analysis, independent human review and curated datasets. Include safe installation, basic SDK/OTLP and privacy/authorization from first use. Precomputed demo, documented limitations and real screenshots.
- v0.2 Measure: durable evaluators, calibration, uncertainty, trust, experiments, regressions and CI. Closes the core Analyze–Measure–Improve loop at controlled-experiment level.
- v0.3 Specialize: conversation, retrieval, tools and agents through the same canonical model.
- v0.4 Improve: asynchronous production measurement, drift, feedback and intervention verification; advanced capabilities when ready.
- v1.0: stability and verified operational, security, performance and compatibility commitments. These checks apply at appropriate risk before every public release; M15 is not permission to defer basic security.

## Milestone acceptance

Relevant criteria implemented, domain/integration tests pass, public contracts consistent, security and privacy verified, usable workflows and visual review when applicable, docs current, reproducible installation, recorded verification evidence and human-reviewed Git checkpoint. No claim of completed functionality before evidence. Exact dependency versions and risky implementation contracts are resolved through spikes and active plans, not guessed upfront.

See [feature registry](../../harness/features.json), [workflow](workflow.md) and [verification](verification.md).

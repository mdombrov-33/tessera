# Repository working agreement

Tessera is a self-hosted evaluation platform; target specifications are not shipped features. Inspect Git state before changes and preserve unrelated work. Work on an agreed, bounded slice; resolve unclear scope or architectural trade-offs explicitly.

## Start here

- Use the [documentation index](docs/README.md), [architecture](ARCHITECTURE.md), [glossary](docs/GLOSSARY.md) and applicable [ADRs](docs/adr/README.md). Read the local guide for [CLI](cli/AGENTS.md), [backend](backend/AGENTS.md) or [frontend](frontend/AGENTS.md).
- For features, run `just next` and `just feature <id>`. Consult the issue, plan and specifications. Follow the [workflow](docs/development/workflow.md) and [handoff](harness/handoff.md). Keep scope, blockers and next action current.
- Follow [verification](docs/development/verification.md), [toolchain](docs/development/toolchain.md) and, for evaluation work, [methodology](docs/methodology/README.md). Use native generators for lockfiles, clients, schemas and migration identifiers. Report unavailable generators.

## Invariants

- Use canonical contracts and domain language; respect module ownership. No cross-domain private repository access, duplicate evaluator engines or handwritten generated clients.
- Preserve provenance, authorized evidence, immutable revisions subject to erasure, and separate execution status, evidence completeness, verdict and measurement validity. Never count missing or unassessed evidence as a pass; protect train/dev/test exposure and independent human authority. Make statistical assumptions explicit and test them.
- Authorize resource and outbound access server-side. Keep arbitrary uploaded code outside the trusted core; treat captured content as untrusted. Keep secrets and sensitive fixtures out of Git, logs and public plans.
- Run checks appropriate to the change; never weaken tests, requirements or verification gates to obtain a pass. Report failures and unverified work. Verified features require passing evidence and human review.
- Do not commit, push or perform destructive operations without authorization. Record consequential decisions and leave work restartable.

Issue tracking and triage: [tracker](docs/agents/issue-tracker.md), [labels](docs/agents/triage-labels.md); [domain guidance](docs/agents/domain.md).

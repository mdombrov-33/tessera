# Repository working agreement

Tessera is a self-hosted evaluation platform; target specifications are not shipped features. Inspect Git state before changes and preserve unrelated work. Work on an agreed, bounded slice; resolve unclear scope or architectural trade-offs explicitly.

## Context

- Use [architecture](ARCHITECTURE.md) and the [documentation map](docs/README.md) to find relevant context. Search [glossary](docs/GLOSSARY.md) for terms and read only applicable [ADRs](docs/adr/README.md).
- For feature work, use `just next` and `just feature <id>`; consult its plan, linked issue and specifications as needed. Record current scope, blockers and next action in the feature plan. [Workflow](docs/development/workflow.md) scales planning and handoff to the work.
- Consult [verification](docs/development/verification.md) for applicable checks and [toolchain](docs/development/toolchain.md) when initializing, generating, migrating or managing dependencies. Use native tools; never hand-edit lockfiles, generated clients, schemas or migration identifiers. Report unavailable generators.
- For backend module structure follow [backend architecture](docs/architecture/backend.md). For backend logging follow [operational logging](docs/development/logging.md).
- For UI work follow [identity](docs/design/identity.md) and [references](docs/design/references.md). Design the complete user flow, inspect and reuse suitable existing shadcn components, and review the actual screens in a browser with realistic, isolated example data. Check populated, empty, loading and error states, keyboard interaction and responsive layouts; refine the result rather than stopping at functional markup. Record what was reviewed and any gaps. For evaluation or statistical work consult [methodology](docs/methodology/README.md).

## Invariants

- Use canonical contracts and domain language; respect module ownership. No cross-domain private repository access, duplicate evaluator engines or handwritten generated clients.
- Preserve provenance, authorized evidence, immutable revisions subject to erasure, and separate execution status, evidence completeness, verdict and measurement validity. Never count missing or unassessed evidence as a pass; protect train/dev/test exposure and independent human authority. Make statistical assumptions explicit and test them.
- Authorize resource and outbound access server-side. Keep arbitrary uploaded code outside the trusted core; treat captured content as untrusted. Keep secrets and sensitive fixtures out of Git, logs and public plans.
- Run checks appropriate to the change; never weaken tests, requirements or verification gates to obtain a pass. Report failures and unverified work. Verified features require passing evidence and human review.
- Do not commit, push or perform destructive operations without authorization. Record consequential decisions and leave work restartable.

Issue tracking and triage: [tracker](docs/agents/issue-tracker.md), [labels](docs/agents/triage-labels.md); [domain guidance](docs/agents/domain.md).

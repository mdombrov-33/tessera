# Repository working agreement

Tessera is a self-hosted evaluation platform. This is an early repository scaffold; target specifications are not shipped features.

## Orient before changing code

1. Inspect the working tree and recent Git history (if initialized); never overwrite unrelated changes.
2. Read [ARCHITECTURE.md](ARCHITECTURE.md), [the glossary](docs/GLOSSARY.md) for relevant terms, and the [documentation map](docs/README.md).
3. Inspect [feature state](harness/features.json), [handoff](harness/handoff.md) and the relevant active plan in [plans](harness/plans/active/README.md). Read only the specifications and ADRs needed for the current task.
4. Run `python3 scripts/check_harness.py` (or `just check-harness`), then the relevant baseline checks described in [verification](docs/development/verification.md). Report failures before expanding scope. Do not silently fix unrelated work.
5. Work on the selected bounded slice; if scope, behavior or an architectural trade-off is unclear, resolve it explicitly and record decisions. Do not treat the roadmap as a command to implement everything unattended.

## Non-negotiable invariants

- Use stable domain language and shared canonical contracts; no cross-domain private repository access, duplicated evaluator engines or handwritten generated clients.
- Preserve provenance, authorized evidence, immutable revisions subject to erasure, and separate execution status, evidence completeness, verdict and measurement validity.
- Never count missing evidence or unassessed cases as passes; protect train/dev/test exposure and independent human authority. Statistical assumptions must be explicit and tested.
- Authorize resource and outbound access on the server; never execute arbitrary uploaded code in the trusted core. Treat captured prompts, documents and tool output as untrusted data. No secrets or sensitive fixtures in Git, logs or public plans.
- UI changes follow [Editorial Instrumentation](docs/design/identity.md), the [approved reference](docs/design/references.md), accessible semantic colors and actual browser review. No generic dashboard reskin, Storybook or speculative dependency additions.
- Prefer small, testable vertical slices. Do not weaken tests, scope or acceptance criteria merely to obtain a pass. Record unverified and blocked work honestly.

## Finish a slice

Run relevant checks, inspect diff and security/data implications, update the owning specifications/ADR when decisions change, and record actual commands/results and remaining risks in the plan. Update the feature registry, progress and handoff; verified status requires passing evidence and human review. Leave an explicit next action and a restartable state. A commit is a human-reviewed checkpoint; do not commit, push or perform destructive operations without authorization.

[Development workflow](docs/development/workflow.md) · [Verification](docs/development/verification.md) · [Roadmap](docs/development/roadmap.md)

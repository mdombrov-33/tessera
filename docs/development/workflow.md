# Development workflow and repository harness

The repository is the persistent source of truth for product and engineering knowledge. The harness is a set of readable rules, structured state and executable checks; it is not an autonomous coding runtime. Humans select tasks, make product decisions and review checkpoints. Any coding tool may use the same documents and commands.

![Development lifecycle](../diagrams/development-loop.svg)

## Source of truth

| Artifact | Authority |
|---|---|
| Domain specifications and glossary | Required target behavior and terminology |
| Architecture and ADRs | Boundaries, accepted trade-offs and rationale |
| Roadmap | Release goals and dependency-oriented sequencing |
| `harness/features.json` | Actual implementation status, dependencies, required evidence |
| `harness/plans/active/` | Selected bounded slice, concrete acceptance and executable verification |
| `harness/plans/completed/` | Finished plans and evidence |
| `harness/progress.md` / `handoff.md` | Concise public engineering continuity, not transcripts or private notes |
| Tests and CI | Mechanical evidence for implemented behavior |

If target documents conflict, stop and resolve the discrepancy through an explicit specification change or ADR. The latest accepted ADR governs architecture, while product requirements govern externally visible behavior. Never rewrite old evidence to conceal changed requirements. Generated contracts and code are not substitutes for product decisions.

## Starting a slice

Use [the registry](../../harness/features.json) and `python3 scripts/feature_status.py` to identify ready work. One active feature by default; parallel work needs independent ownership and branches/worktrees. Copy the [plan template](../../harness/templates/feature-plan.md) into the active directory and record its feature ID, goal, references, scope/exclusions, risks, test plan and exact commands. Inspect Git status; run relevant baseline; identify existing failing checks separately. Mark the selected feature in-progress only after scope is agreed. Do not pick blocked or dependency-incomplete work without an explicit spike plan.

## Implementation and verification

Use incremental changes and TDD when appropriate. Test meaningful behavior and invariants at the appropriate layer. For cross-language API changes update the source schema first, regenerate clients and test compatibility. For migrations test old/new compatibility, clean initialization and recovery. For UI inspect actual browser state with the approved reference, keyboard accessibility, loading/empty/error and supported themes. For statistics require known-answer and degenerate cases plus reference cross-checks. For sensitive operations prove authorization and privacy on the server. See [quality](quality.md) and [verification](verification.md).

## Closing a slice

Record exact commands, actual outcome, scope and evidence references. State skipped/blocked checks with reasons. A feature is verified only when its dependencies and relevant acceptance criteria are met, required checks passed, a reviewer accepted the result and the change is restartable. Registry schema requires passing evidence and review metadata; the validator cannot prove commands actually ran or establish human approval. Record the real evidence in the plan and versioned history. Move completed plans, update progress/handoff and checkpoint after human review. If incomplete, keep in-progress or blocked, list the remaining gap and next action. Never invent evidence or a commit hash. Avoid writing sensitive logs, personal notes or full chat histories into a public repository.

## Maintaining the harness

Keep AGENTS.md short. Add domain facts to the owning specification and update links. Introduce mechanical rules when repeated failures or costly invariants warrant them; test the rules themselves. Avoid a large parallel planning system or elaborate custom agent tooling. No automatic commits, external installations, remote scripts or destructive bootstrap commands. Tool selection remains optional; the core harness has no external agent dependencies.

## Reference

The harness structure draws on the repository-as-source-of-truth, scoped work, verification and continuity patterns described in [Learn Harness Engineering](https://github.com/walkinglabs/learn-harness-engineering). This is an original project-specific adaptation.

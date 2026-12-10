# Development workflow and repository harness

The repository is the persistent source of truth for product and engineering knowledge. The harness is a set of readable rules, structured state and executable checks; it is not an autonomous coding runtime. Humans select tasks, make product decisions and review checkpoints. Any coding tool may use the same documents and commands.

![Development lifecycle](../diagrams/development-loop.svg)

## Source of truth

| Artifact                             | Authority                                                          |
| ------------------------------------ | ------------------------------------------------------------------ |
| Domain specifications and glossary   | Required target behavior and terminology                           |
| Architecture and ADRs                | Boundaries, accepted trade-offs and rationale                      |
| Roadmap                              | Release goals and dependency-oriented sequencing                   |
| `harness/features.json`              | Actual implementation status, dependencies, required evidence      |
| `harness/plans/active/`              | Plans for slices that need them; scope and executable verification |
| `harness/plans/completed/`           | Finished plans and evidence                                        |
| `harness/progress.md` / `handoff.md` | Optional history / concise current public engineering continuity   |
| Tests and CI                         | Mechanical evidence for implemented behavior                       |

If target documents conflict, stop and resolve the discrepancy through an explicit specification change or ADR. The latest accepted ADR governs architecture, while product requirements govern externally visible behavior. Never rewrite old evidence to conceal changed requirements. Generated contracts and code are not substitutes for product decisions.

## Scope and context

Inspect Git state and the affected code first. Consult only the relevant specifications, glossary terms and ADRs; the [architecture map](../../ARCHITECTURE.md) and [documentation index](../README.md) locate them. Run a relevant baseline where useful and report existing failures separately.

- **Maintenance:** For a bounded fix or documentation change, use targeted verification. A feature plan, registry update, progress entry and handoff are unnecessary unless feature state or continuity actually changes.
- **Feature:** Use `just next` and `just feature <id>` (or `python3 scripts/feature_status.py next` / `feature <id>`) to retrieve state and requirements. Consult the relevant plan and specifications. Agree scope before marking a feature in progress. By default work on one active feature; parallel work needs independent ownership and branches/worktrees. Do not start blocked or dependency-incomplete work without an explicit spike plan. Record evidence and remaining work as described below.
- **Complex or consequential work:** For architectural trade-offs, uncertain scope, high-risk boundaries or a multi-session slice, use the [plan template](../../harness/templates/feature-plan.md) or update an existing active plan with scope, risks, references, test strategy and verification. Resolve decisions explicitly and update the owning specification or ADR when appropriate.

The registry suggests ready candidates; it does not authorize starting work. Historical progress is available when needed, not a startup prerequisite.

## Implementation and verification

Use incremental changes and TDD when appropriate. Test meaningful behavior and invariants at the appropriate layer. For cross-language API changes update the source schema first, regenerate clients and test compatibility. For migrations test old/new compatibility, clean initialization and recovery. For UI inspect actual browser state with the approved reference, keyboard accessibility, loading/empty/error and supported themes. For statistics require known-answer and degenerate cases plus reference cross-checks. For sensitive operations prove authorization and privacy on the server. See [quality](quality.md) and [verification](verification.md).

## Closing a slice

For feature work, record exact commands, actual outcomes, scope and evidence references in the registry and, when used, its plan. State skipped/blocked checks with reasons. A feature is verified only when its dependencies and relevant acceptance criteria are met, required checks passed, a human reviewer accepted the result and the change is restartable. Registry schema requires passing evidence and review metadata; the validator cannot prove commands actually ran or establish human approval. Preserve evidence in versioned history. Move a completed plan if one exists. Update the handoff when current feature state or the next action changes; add progress entries when useful, not mechanically. If incomplete, keep in-progress or blocked and record the gap and next action. Never invent evidence or a commit hash. Keep sensitive logs, personal notes and chat histories out of the public repository. Commit and push only with authorization.

## Maintaining the harness

Keep AGENTS.md short. Add domain facts to the owning specification and update links. Introduce mechanical rules when repeated failures or costly invariants warrant them; test the rules themselves. Avoid a large parallel planning system or elaborate custom agent tooling. No automatic commits, external installations, remote scripts or destructive bootstrap commands. Tool selection remains optional; the core harness has no external agent dependencies.

### Keep working context bounded

- **Handoff:** Replace stale state on each relevant update; keep current work, blockers, key references and the next action. Aim for at most 15 lines. It is a snapshot, not a log.
- **Progress:** Keep a short milestone-level summary of recent work, aiming for at most 50 lines. Consolidate older entries once their meaningful state and evidence are recorded in the registry or completed plans; committed history remains available in Git. Do not remove evidence, review decisions or unresolved risks to meet a size target.
- **Plans and registry evidence:** Keep active plans focused on current scope, actual results, unresolved risks and next action. Record concise evidence with durable references rather than transcripts or repeated logs. Preserve relevant failed or skipped checks and their resolution; never discard evidence needed to assess acceptance or review. Completed plans remain durable records, not a growing central log.
- **Verification guide:** Maintain current commands, prerequisites and applicable gates in place. Record individual run results with the feature evidence, not by appending them to the guide. Keep obsolete commands only when they are needed to reproduce supported workflows.
- **Indexes and release history:** The registry, ADR index, completed-plan index and changelog may grow with features, decisions and releases. Keep entries concise and retrieve individual features, plans and ADRs selectively; retain release history and accepted decisions. Reorganize an index only when navigation warrants it, without deleting its records.

These line counts are review prompts, not automated limits or permission to drop required information.

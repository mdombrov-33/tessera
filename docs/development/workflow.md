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
| `harness/plans/paused/`              | Paused plans, their remaining work and evidence                    |
| `harness/plans/completed/`           | Finished plans and evidence                                        |
| `harness/handoff.md` | Stable guides to status and feature-specific continuity            |
| Tests and CI                         | Mechanical evidence for implemented behavior                       |

If target documents conflict, stop and resolve the discrepancy through an explicit specification change or ADR. The latest accepted ADR governs architecture, while product requirements govern externally visible behavior. Never rewrite old evidence to conceal changed requirements. Generated contracts and code are not substitutes for product decisions.

## Scope and context

Inspect Git state and the affected code first. Consult only the relevant specifications, glossary terms and ADRs; the [architecture map](../../ARCHITECTURE.md) and [documentation index](../README.md) locate them. Run a relevant baseline where useful and report existing failures separately.

- **Maintenance:** For a bounded fix or documentation change, use targeted verification. A feature plan, registry update, handoff are unnecessary unless feature state or continuity actually changes.
- **Feature:** Use `just next` and `just feature <id>` (or `python3 scripts/feature_status.py next` / `feature <id>`) to retrieve state and requirements. Consult the relevant plan and specifications. Agree scope before marking a feature in progress. By default work on one active feature; parallel work needs independent ownership and branches/worktrees. Do not start blocked or dependency-incomplete work without an explicit spike plan. Record evidence and remaining work as described below.
- **Complex or consequential work:** For architectural trade-offs, uncertain scope, high-risk boundaries or a multi-session slice, use the [plan template](../../harness/templates/feature-plan.md) or update an existing active plan with scope, risks, references, test strategy and verification. Resolve decisions explicitly and update the owning specification or ADR when appropriate.

The registry suggests ready candidates; it does not authorize starting work. Consult historical evidence when it bears on the current slice.

When work is deliberately deferred, mark the feature `paused`, move its plan to `harness/plans/paused/`, and record why, what remains and how to resume. Paused features remain unverified and do not satisfy dependencies. When resuming, agree the scope, return the plan to `active/` and mark the feature `in-progress`.

## Branches, pull requests and promotion

`main` is the stable integration branch; `dev` is the shared integration branch for accepted work. Do not commit directly to either branch. Start each bounded change from an up-to-date `dev` on a short-lived branch named for its scope: `feature/<area>-<outcome>`, `fix/<area>-<problem>`, `chore/<scope>`, `docs/<scope>`, or `refactor/<scope>`. Use lowercase kebab-case; an issue number may be included when useful. Keep unrelated changes on separate branches.

1. Create or identify a GitHub issue describing the work, acceptance criteria and any relevant feature ID. Start a branch from `dev`, implement the agreed scope, and run the relevant local checks.
2. Open a pull request from the working branch into `dev`, link the issue, describe the change and verification, and request human review. Wait for all applicable CI checks to pass and resolve review feedback before merging. Prefer squash merge for an individual change, then delete its working branch. A pull request is not a substitute for the human acceptance needed to mark a feature verified.
3. Promote accepted changes from `dev` to `main` using a pull request. Review the included changes, confirm applicable checks and release evidence, and merge only after approval. Use a merge commit for promotion to preserve the shared branch ancestry. Never push directly to `main` or `dev`, and do not force-push them. Resolve any divergence through a reviewed pull request.
4. Close issues when their acceptance criteria are met and the agreed delivery point is reached. GitHub's automatic closing keywords take effect when the linked pull request reaches the default branch; a pull request targeting `dev` alone does not automatically close the issue. Link the issue in the promotion pull request or close it explicitly with the resolution when appropriate.

GitHub branch protection requires pull requests, resolved conversations, and passing `project` and `backend` checks for both long-lived branches; force pushes and branch deletion are disabled, including for administrators. GitHub does not require a separate approving reviewer, so human review remains a team requirement. The `project` check becomes available once the CI change that introduces it runs on a pull request; until then it blocks merging. Review and any additional release-specific tests remain required even when CI is green. Do not bypass a failing gate to merge. Emergency work follows the same branch and pull request path, with a suitably narrow scope.

### Commits

Keep commits focused and describe the completed change in the subject using `type(scope): action`, for example `feat(identity): add project selector` or `fix(workbench): handle expired sessions`. Use a short, meaningful scope and an imperative action; common types are `feat`, `fix`, `refactor`, `docs`, `test`, `build`, `ci`, and `chore`. Add a body when the reason, trade-off, or migration needs explanation. Avoid unrelated changes and vague subjects.

Reference the issue in the commit subject or body when it provides useful context, for example `ci(workflow): add frontend checks (#2)`. GitHub also links a merged pull request to its commits; put the issue link in the PR description regardless of whether individual commits mention it. Use closing keywords such as `Closes #2` in the PR that delivers the change to the default branch, rather than assuming a reference alone closes an issue. On squash merge, write the resulting commit message to the same standard and retain useful issue and PR references.

## Implementation and verification

Use incremental changes and TDD when appropriate. Test meaningful behavior and invariants at the appropriate layer. For cross-language API changes update the source schema first, regenerate clients and test compatibility. For migrations test old/new compatibility, clean initialization and recovery. For UI inspect actual browser state with the approved reference, keyboard accessibility, loading/empty/error and supported themes. For statistics require known-answer and degenerate cases plus reference cross-checks. For sensitive operations prove authorization and privacy on the server. See [quality](quality.md) and [verification](verification.md).

## Closing a slice

For feature work, record exact commands, actual outcomes, scope and evidence references in the registry and, when used, its plan. State skipped/blocked checks with reasons. A feature is verified only when its dependencies and relevant acceptance criteria are met, required checks passed, a human reviewer accepted the result and the change is restartable. Registry schema requires passing evidence and review metadata; the validator cannot prove commands actually ran or establish human approval. Preserve evidence in versioned history. Move a completed plan if one exists. If incomplete, keep in-progress or blocked and record the gap and next action in its plan. Never invent evidence or a commit hash. Keep sensitive logs, personal notes and chat histories out of the public repository. Commit and push only with authorization.

## Maintaining the harness

Keep AGENTS.md short. Add domain facts to the owning specification and update links. Introduce mechanical rules when repeated failures or costly invariants warrant them; test the rules themselves. Avoid a large parallel planning system or elaborate custom agent tooling. No automatic commits, external installations, remote scripts or destructive bootstrap commands. Tool selection remains optional; the core harness has no external agent dependencies.

### Keep working context bounded

- **Handoff:** Keep this as a short, stable guide to the registry, plans and tracker. Do not duplicate feature status, branch names, issue state or next actions in it. Git retains prior progress entries.
- **Plans and registry evidence:** Keep active plans focused on current scope, actual results, unresolved risks and next action. Record concise evidence with durable references rather than transcripts or repeated logs. Preserve relevant failed or skipped checks and their resolution; never discard evidence needed to assess acceptance or review. Completed plans remain durable records, not a growing central log.
- **Verification guide:** Maintain current commands, prerequisites and applicable gates in place. Record individual run results with the feature evidence, not by appending them to the guide. Keep obsolete commands only when they are needed to reproduce supported workflows.
- **Indexes and release history:** The registry, ADR index, completed-plan index and changelog may grow with features, decisions and releases. Keep entries concise and retrieve individual features, plans and ADRs selectively; retain release history and accepted decisions. Reorganize an index only when navigation warrants it, without deleting its records.

### Tools and retrospectives

Repository maintainers own the checked-in agent guides. Tessl is optional personal tooling. Keep its configuration and generated instructions outside the repository.

Prefer project-scoped tool selection. Keep Go, browser testing, one design workflow and one Matt Pocock skill installation. For Tessera, omit unused Vercel, Rust, document and media tools.

For an optional Codex profile, create `~/.codex/tessera.config.toml` (or `tessera.config.toml` under `$CODEX_HOME`). Use the plugin IDs from `codex plugin list` to disable unused tools for this profile. For example, if you use the Vercel plugin elsewhere, add

```toml
[plugins."vercel@claude-plugins-official"]
enabled = false
```

Start Codex from the repository root with `codex --profile tessera`. This layers the file over your usual settings for that session.

Check `codex plugin list` for an installed, enabled Matt Pocock plugin. If you already have the skills, reuse that installation. Otherwise, add the marketplace if absent and install the plugin once.

```sh
codex plugin marketplace add mattpocock/skills
codex plugin add mattpocock-skills@mattpocock
```

Start a new session and type `$retro` to find the skill in the picker. Select `mattpocock-skills:retro` explicitly. After substantial PRs, run it on the coding session or review the corrections manually. Turn recurring mistakes into a focused check, regression test or concise local instruction. Keep private session details out of the repository.

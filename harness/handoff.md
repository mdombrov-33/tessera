# Work handoff

1. Check `git status -sb` and compare the current branch with `origin/dev`. Identify local commits and review the linked PR before switching branches.
2. Run `just next` and `just feature <id>`. Read the [active plan](plans/active/README.md) for the exact next action, evidence and blockers. Check [paused plans](plans/paused/README.md) for dependencies.
3. Check the [issue tracker](../docs/agents/issue-tracker.md) and PRs. Distinguish local verification, user acceptance, integration into dev and promotion to main.
4. Resume only the agreed scope. Record new results and the next action in the feature plan. Update the registry and plan indexes when status changes.

Keep project-specific instructions and test data in the appropriate plan. Keep credentials and captured application content out of Git and issue reports.

Resume the [standalone onboarding plan](plans/active/FND-005.md) for #72 under #60. Focus on the Go launcher and its pinned alpha.2 runtime. Resume other installation channels after development.

# Work handoff

1. Check `git status -sb` and compare the current branch with `origin/dev`. Identify local commits and review the linked PR before switching branches.
2. Run `just next` and `just feature <id>`. Read the [active plan](plans/active/README.md) for the exact next action, evidence and blockers. Check [paused plans](plans/paused/README.md) for dependencies.
3. Check the [issue tracker](../docs/agents/issue-tracker.md) and PRs. Distinguish local verification, user acceptance, integration into dev and promotion to main.
4. Resume only the agreed scope. Record new results and the next action in the feature plan. Update the registry and plan indexes when status changes.

Keep project-specific instructions and test data in the appropriate plan. Keep credentials and captured application content out of Git and issue reports.

The local application onboarding spike is in [TRC-007](plans/active/TRC-007.md). Use the installed CLI from Parcel Desk for the workbench on port 8544. See the plan for candidate provenance, the separate native development database, and remaining checks. Do not copy the password or ingestion tokens into Git.

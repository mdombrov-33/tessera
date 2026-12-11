# Implementation state

- [Feature registry](features.json): initial dependency graph and acceptance criteria; `not-started`, `in-progress`, `paused`, `blocked`, `verified`.
- [Schema](features.schema.json): machine-readable shape. The stdlib validator also enforces dependencies, cycles, paths and evidence shape.
- [Active plans](plans/active/README.md), [paused plans](plans/paused/README.md), and [completed plans](plans/completed/README.md): plans and evidence when needed.
- [Progress](progress.md) and [handoff](handoff.md): short milestone summary and current continuity. See [retention guidance](../docs/development/workflow.md#keep-working-context-bounded).
- [Plan template](templates/feature-plan.md), [evidence template](templates/verification-evidence.md), [ADR template](templates/adr.md).

Run `just status` for milestone counts, `just next` for current and dependency-ready work, or `just feature FND-002` for one feature's requirements and dependency statuses. Without Just, use `python3 scripts/feature_status.py`, `python3 scripts/feature_status.py next` or `python3 scripts/feature_status.py feature FND-002`. These reports validate the registry and never change it. Follow the [workflow](../docs/development/workflow.md) for evidence and review. Feature IDs are stable implementation references. The initial registry is a proposed decomposition of the target specifications, not an exhaustive work breakdown or a commitment to implement every feature at once.

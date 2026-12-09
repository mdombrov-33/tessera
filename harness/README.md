# Implementation state

- [Feature registry](features.json): initial dependency graph and acceptance criteria; `not-started`, `in-progress`, `blocked`, `verified`.
- [Schema](features.schema.json): machine-readable shape. The stdlib validator also enforces dependencies, cycles, paths and evidence shape.
- [Active plans](plans/active/README.md) and [completed plans](plans/completed/README.md): bounded slices and durable evidence.
- [Progress](progress.md) and [handoff](handoff.md): public development state only.
- [Plan template](templates/feature-plan.md), [evidence template](templates/verification-evidence.md), [ADR template](templates/adr.md).

Run `just status` or `python3 scripts/feature_status.py` to view ready features. Status and evidence are maintained deliberately; the check script never changes the registry. Feature IDs are stable implementation references. The initial registry is a proposed decomposition of the target specifications, not an exhaustive work breakdown or a commitment to implement every feature at once.

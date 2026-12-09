# ADR 027: Unified scenarios and independently evaluated simulation

**Status:** Accepted (target architecture)

Context: fixed scripts are repeatable but adaptive users expose different trajectories; synthetic data can be unrealistic or contaminate evaluation.

Alternatives: scripts only, autonomous simulators only, independent synthetic dataset subsystem.

Decision: shared versioned scenarios/templates with scripted, adaptive, hybrid, replay and custom execution; independent evaluator, explicit information boundaries, existing dataset publication and lineage.

Consequences: record simulator fidelity, termination and provenance separately from application results, constrain budgets and target side effects, validate generated expectations and protect related scenario variants across splits. Synthetic coverage does not establish population representativeness. Exact simulation protocol remains open.

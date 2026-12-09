# ADR 031: Shared RAG experiments, context interventions and acquisition trajectories

**Status:** Accepted (target architecture)

Context: retrieval optimization can improve proxy metrics without improving answers; causal diagnosis and iterative search require controlled comparisons and observed evidence relationships.

Alternatives: managed optimization/index engine, automatic failure attribution, separate agentic RAG subsystem.

Decision: shared parameterized experiments with staged screening and downstream verification, explicit context interventions through supported execution targets, and trajectory-aware acquisition criteria on canonical traces.

Consequences: qualify artifact reuse, preserve holdouts, record uncertainty and costs, distinguish evidence gained from retained evidence, evaluate decisions without hindsight and avoid mandating exact search paths. No universal context interception or autonomous research engine; extend shared agent evaluation.

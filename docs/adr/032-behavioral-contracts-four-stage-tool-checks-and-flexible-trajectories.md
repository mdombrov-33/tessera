# ADR 032: Behavioral contracts, four-stage tool checks and flexible trajectories

**Status:** Accepted (target architecture)

Context: a successful final answer can conceal unauthorized actions, incorrect tool inputs or ordering violations; multiple legitimate execution paths may exist.

Alternatives: exact reference trajectory only, all-judge evaluation, mandatory formal policy language.

Decision: optional contextual behavioral contracts, four-stage independent tool evaluation, and composable trajectory assertions with deterministic checks where possible and validated semantic checks where needed.

Consequences: retain local correctness, upstream dependencies, missing/not-reached states, time-specific authorization and persistent violations; evaluate initiative relative to specification and permit multiple valid paths. Reuse criteria, expectations, canonical traces and evaluator contracts. Application owns runtime enforcement and orchestration.

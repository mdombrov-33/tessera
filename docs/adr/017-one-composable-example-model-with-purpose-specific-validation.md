# ADR 017: One composable example model with purpose-specific validation

**Status:** Accepted (target architecture)

Context: passive review, judge validation, regression, retrieval and agent simulation need different information, and reference outputs are not always unique or necessary.

Alternatives: generic untyped rows, independent dataset systems, exact-output-only expectations.

Decision: shared versioned examples with typed extensions and composable expectations, reusable source recipes and structured generation.

Consequences: validate per intended workflow, separate observed behavior from reference and human label, record synthetic provenance, avoid mandatory fields irrelevant to a workflow, preserve stochastic repetitions when required and accept multiple valid trajectories. Define schemas and assertion contracts later.

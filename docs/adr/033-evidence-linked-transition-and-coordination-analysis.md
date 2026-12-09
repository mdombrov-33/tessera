# ADR 033: Evidence-linked transition and coordination analysis

**Status:** Accepted (target architecture)

Context: complex parallel and multi-agent systems may fail at boundaries even when individual operations are locally correct.

Alternatives: component-only counts, automated causal attribution, dedicated multi-agent framework.

Decision: versioned analytical states, first-failure count and exposure-aware transition views, observed dependency relationships and independent delegation/handoff/collective criteria.

Consequences: preserve branch-local failures, incomplete instrumentation and uncertainty; drill into evidence and reuse existing human review, failure studies and controlled interventions; do not equate transition hotspots with verified causes or require an orchestration protocol. Compare rates only with explicit comparable exposures and sampling semantics. Exact transition computation remains open.

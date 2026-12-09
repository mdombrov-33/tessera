# ADR 028: Shared transformations for robustness and diagnostic investigation

**Status:** Accepted (target architecture)

Context: conversational failures may reflect ordinary task weaknesses, stochastic variance or context-dependent behavior; changing inputs can legitimately change expected results.

Alternatives: manual-only tests, opaque automated causal diagnosis, separate robustness and debugging engines.

Decision: explicit transformations and behavioral relationships on shared experiment infrastructure, with distinct robustness and failure-isolation workflows.

Consequences: retain lineage and original evidence, validate transformed expectations, support controlled repeated comparisons, expose unavailable replay/state capabilities, qualify brittleness statistics and causal hypotheses, and keep naturalistic robustness separate from adversarial security objectives. No universal robustness score or automatic causal attribution.

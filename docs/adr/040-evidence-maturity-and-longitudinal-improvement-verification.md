# ADR 040: Evidence maturity and longitudinal improvement verification

**Status:** Accepted (target architecture)

Context: a passing offline experiment does not establish sustained production improvement; subsequent recurrence and incompatible measurements can invalidate apparent progress.

Alternatives: mark fixed on experiment pass, autonomous release/rollback and issue closure.

Decision: connect existing improvement records to controlled and independent evidence, regression policies, observed deployments, production confirmation and recurrence handling, with risk-proportionate verification and human acceptance.

Consequences: preserve historical and unsuccessful interventions, version boundaries, report provenance and reopening history; no causal attribution based solely on deployment timing, no automatic application changes and no permanent resolution guarantee. Reuse existing monitoring/alert/experiment mechanisms rather than introduce a parallel lifecycle engine.

# ADR 026: Session-first measurement and evidence-linked conversational context

**Status:** Accepted (target architecture)

Context: exhaustive turn scoring is costly and may misrepresent overall task success; changing requirements, incomplete traces and correlated turns complicate interpretation.

Alternatives: session-only evaluation, mandatory turn scoring, compulsory structured state machines.

Decision: session-first measurement with targeted and independently required checks, optional temporal state expectations and distinct outcome/termination/recovery dimensions.

Consequences: preserve actual model context separately from expected state, respect time-specific evidence, support explicit critical violations, segment by length with coverage and uncertainty, and avoid causal attribution from observational correlations. Reuse session, expectation, review and statistics contracts; no application memory or workflow engine.

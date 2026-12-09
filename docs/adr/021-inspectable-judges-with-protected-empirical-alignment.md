# ADR 021: Inspectable judges with protected empirical alignment

**Status:** Accepted (target architecture)

Context: approved criteria and plausible LLM explanations do not establish accuracy; uncontrolled optimization compromises held-out estimates.

Alternatives: opaque generated judges, prompt-only editing, optimization on all examples.

Decision: structured authoring with full prompt inspection/control and versioned inputs, iterative development-set alignment, protected training examples and frozen held-out validation.

Consequences: preserve candidate and judgment histories, track exposure, compare actual human agreement, require fresh holdout when tuning uses test information, treat observed evidence as untrusted and validate structured output. No default tool access or claim of guaranteed injection immunity. Reuse data, registry and review infrastructure.

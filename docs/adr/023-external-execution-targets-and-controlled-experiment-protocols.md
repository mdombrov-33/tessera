# ADR 023: External execution targets and controlled experiment protocols

**Status:** Accepted (target architecture)

Context: simple prompt tests and full application comparisons need different invocation mechanisms; LLM application and evaluator nondeterminism can undermine causal claims.

Alternatives: standalone comparisons only, hosting entire applications, mandatory repeated trials.

Decision: common experiment abstraction over shared durable runs with external/SDK targets and lightweight native prompts, progressive experimental controls and separate application/judge repetitions.

Consequences: record resolved configurations and unverifiable differences, enforce actual isolation at the responsible boundary, account for clustered observations and selection bias, and allow cheap exploration without presenting it as rigorous confirmation. Exact target and statistical contracts remain open.

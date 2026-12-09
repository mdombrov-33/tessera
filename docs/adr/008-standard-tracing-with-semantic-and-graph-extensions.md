# ADR 008: Standard tracing with semantic and graph extensions

**Status:** Accepted (target architecture)

Context: simple and distributed AI applications must share one model while supporting specialized diagnostics.

Alternatives: generic spans only, strictly typed spans, graph-only executions or separate evaluation engines.

Decision: fixed resource hierarchy, standard trace/span nesting with explicit links, extensible semantic types, explicit evaluation scopes and contextual explorer views.

Consequences: retain generic fallback, validate evaluator prerequisites, maintain open-standard mapping, preserve shared identity and avoid inferring unsupported dependencies.

# ADR 030: Independent retrieval and generation measurements

**Status:** Accepted (target architecture)

Context: ranking metrics, sufficient evidence, correct answers and grounded answers answer distinct questions; incomplete judgments and missing context undermine naive aggregate metrics.

Alternatives: universal RAG score, mandatory claim decomposition, silent treatment of unknown evidence as irrelevant.

Decision: deterministic stage-aware ranking metrics, explicitly qualified evidence coverage/sufficiency, independent answer criteria and optional claim/citation diagnostics under a grounding policy.

Consequences: preserve exact metric semantics, cutoffs, denominators, judgment coverage and corpus provenance; distinguish unjudged, unsupported and incorrect; validate semantic judges, track extraction errors and avoid universal aggregation. Exact metric conventions remain open.

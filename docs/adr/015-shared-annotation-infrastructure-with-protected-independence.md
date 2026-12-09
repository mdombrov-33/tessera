# ADR 015: Shared annotation infrastructure with protected independence

**Status:** Accepted (target architecture)

Context: heterogeneous review tasks need different presentations and assignments, while reliable human agreement requires independent judgments.

Alternatives: separate review systems, generic JSON-only interfaces, full visual builder, automatic majority voting.

Decision: shared configurable queues, reusable declarative review layouts, independent calibration with appropriate per-criterion statistics and criterion-focused disagreement resolution.

Consequences: enforce blind visibility, preserve individual labels, support assignment overlap and audit, avoid AI-induced correlated judgments, and separate adjudication from agreement calculations. No general collaboration or no-code builder scope.

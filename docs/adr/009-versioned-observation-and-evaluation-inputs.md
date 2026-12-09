# ADR 009: Versioned observation and evaluation inputs

**Status:** Accepted (target architecture)

Context: live telemetry can be incomplete, late and mutable; evaluation results need attributable stable inputs.

Alternatives: completed-only ingestion or evaluation on mutable live records.

Decision: reconcile live execution records while referencing stable evaluation snapshots with configurable provenance.

Consequences: design idempotent ingestion, completeness semantics, revision boundaries and deletion-aware reproducibility. Do not promise deterministic replay or indefinite retention.

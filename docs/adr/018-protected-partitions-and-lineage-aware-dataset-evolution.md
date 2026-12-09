# ADR 018: Protected partitions and lineage-aware dataset evolution

**Status:** Accepted (target architecture)

Context: reuse and derivation can silently contaminate judge holdouts; evolving references and labels can invalidate comparisons.

Alternatives: manual split conventions, ID-only partitions, mutable datasets, full Git clone.

Decision: purpose-aware partitions and protection/exposure tracking across lineage, immutable revisions and lightweight derivation with explicit comparison and publication.

Consequences: group related examples when required, enforce protected-set policies in supported workflows, treat similarity as a signal, track affected consumers, require fresh holdouts after tuning on exposed test examples, and retain historical attribution subject to privacy/deletion. Off-platform leakage cannot be guaranteed absent.

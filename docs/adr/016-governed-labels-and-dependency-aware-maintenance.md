# ADR 016: Governed labels and dependency-aware maintenance

**Status:** Accepted (target architecture)

Context: human judgments have varying authority and may change; untracked revisions can undermine automated measurement.

Alternatives: direct annotation reuse, mutable datasets, manual-only maintenance.

Decision: explicit finalized labels with provenance, immutable dataset versions, purpose-specific checks, and scheduled/event-triggered review with dependency-aware trust status.

Consequences: track source versions and affected consumers, distinguish drift types, support corrections via new versions, retain historical attribution subject to privacy/deletion, and require appropriate revalidation before relying on materially affected evaluators.

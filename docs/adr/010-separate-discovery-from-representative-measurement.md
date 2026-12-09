# ADR 010: Separate discovery from representative measurement

**Status:** Accepted (target architecture)

Context: investigating rare or negative examples requires targeted selection, while estimating population quality requires defensible sampling.

Decision: separate collection, content, retention, automated evaluation and review policies; preserve selection provenance and qualify measurements.

Consequences: sampling bias must be surfaced; statistical estimators and eligibility rules require explicit design. Context-sensitive sampling should avoid breaking needed execution history.

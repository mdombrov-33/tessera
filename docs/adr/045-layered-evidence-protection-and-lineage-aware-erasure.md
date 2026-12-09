# ADR 045: Layered evidence protection and lineage-aware erasure

**Status:** Accepted (target architecture)

Context: raw evidence supports diagnosis and reproducibility but can contain sensitive data that must not be captured, exported or retained indefinitely.

Alternatives: rely solely on instrumented apps, mandatory universal PII detection, simplistic expiration, full compliance suite.

Decision: multiple protection boundaries and destination policies plus lineage-aware retention/deletion overriding immutability where required.

Consequences: record policy and evidence availability in measurements, distinguish privacy limitations from failures, clean derivatives and prevent restore resurrection, disclose external data limits, preserve lawful non-sensitive historical aggregates without silently changing denominators. No promise of perfect PII detection or exact reproducibility after erasure.

# ADR 029: Stage-aware RAG evaluation and source-level evidence identity

**Status:** Accepted (target architecture)

Context: retrieval pipelines vary and changing chunk boundaries can invalidate identifier-only references; alternative and complementary evidence complicate relevance assessment.

Alternatives: fixed RAG pipeline, platform-owned production corpus, single gold chunk.

Decision: composable stage semantics on canonical traces, external corpus identities with optional snapshots and source anchors, composable evidence requirements and versioned relevance judgments.

Consequences: support partial instrumentation, cross-chunking comparisons only where mappings permit, provenance and stale reference review, explicit unknown relevance, pooled annotation and human-verified reference expectations. Reuse existing artifacts, datasets and review tools. No production index or ingestion platform.

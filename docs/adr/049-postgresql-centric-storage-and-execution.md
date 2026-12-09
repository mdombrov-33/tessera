# ADR 049: PostgreSQL-centric storage and execution

**Status:** Accepted (target architecture)

Context: trace analytics, similarity search, durable evaluation, transactional resources and large evidence must coexist in an easy self-hosted installation.

Alternatives: all artifacts in PostgreSQL, dedicated ClickHouse/Qdrant/Redis, Celery or Temporal.

Decision: Postgres + pgvector/FTS, artifact adapter (filesystem/S3), embedded Python analytical processing, Procrastinate durable queue with domain coordinator and authoritative DB state.

Consequences: smaller footprint, explicit workload management, external artifact consistency and at-least-once reconciliation; verify queue primitives in spike, measure scalability before introducing specialized systems. No exactly-once claim for external effects.

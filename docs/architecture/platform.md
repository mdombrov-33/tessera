# Platform architecture and persistence

> Target specification. This describes intended behavior, not currently shipped functionality.

Language ownership, modular monolith, PostgreSQL and artifacts.

## Python-first platform with compiled CLI

Python owns the backend, native evaluation workers, execution coordination, model integrations and analytical computation; TypeScript/React owns the browser workbench. Python and TypeScript SDKs and separately managed custom runners communicate through versioned contracts. A standalone compiled Go CLI is required. CLI owns installation/deployment orchestration and API interaction, not a duplicate evaluation engine. No additional primary backend language solely for performance or portfolio value; extract components into Go/Rust only if measured needs warrant it.

## Domain-oriented modular monolith

Use one Python application codebase with independently runnable API, worker and scheduler entrypoints. Domain modules own business logic, persistence operations and explicit public interfaces: identity, workspaces, integrations, ingestion, traces, analysis, review, datasets, evaluators, execution, experiments, monitoring, analytics, improvements, governance; shared infrastructure and entrypoints. Module map is provisional. Use transaction boundaries for consequential operations, internal events where useful and architecture tests for meaningful dependency restrictions. No mandatory inter-module HTTP calls, microservices, general-purpose event sourcing/CQRS or forced layers in simple CRUD modules. Custom executable evaluation remains outside trusted core. Split services only for demonstrated scaling/isolation requirements.

## PostgreSQL-centric persistence and externalizable artifacts

PostgreSQL authoritative for transactional resources, trace/span/session metadata, execution state, sessions, jobs and results; SQLAlchemy 2, Psycopg 3, Alembic. Typed indexed columns for frequent queries, JSONB for flexible attributes, individual relational spans rather than only large JSON trace blobs; native full-text search and pgvector for semantic search, exact initially and approximate indexing when justified. Enforce access scopes in both lexical and vector paths; inspect filtered ANN recall; optional rank fusion and deduplication. Large/binary artifacts use a common storage contract with shared filesystem volume default and optional S3-compatible backend, checksums, metadata, access control and lifecycle reconciliation. SQL for filtering, pagination and grouped aggregates; NumPy/SciPy for numerical/statistical computation, Polars for analytical processing, PyArrow when needed for interoperability. Expensive computations asynchronous with bounded batches, not indiscriminate full table loads. Bulk ingestion, connection limits, indexes, cursor pagination and incremental aggregates; partition/read replicas when measured. DuckDB, ClickHouse, Qdrant and separate search infrastructure deferred. Keep artifact/database consistency, backups and deletion explicit; no claim that DB and object-store writes share a transaction.

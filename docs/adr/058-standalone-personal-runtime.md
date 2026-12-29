# ADR 058 — Standalone personal runtime

**Status** Accepted target for [#60](https://github.com/mdombrov-33/tessera/issues/60). This supersedes the default personal deployment in [ADR 004](004-scaffolded-installation-versioned-runtime.md) and [ADR 051](051-compose-first-distribution-and-practical-engineering-quality.md). Shared and explicit Compose deployments retain their existing contracts.

## Decision

A new personal installation starts with a native Tessera executable. The CLI manages a version-matched runtime in private user storage. It supplies the same Python services, compiled workbench, PostgreSQL and pgvector as the container deployment. The user's application runs independently. A platform is eligible for standalone distribution after native installation, authentication, persistence, recovery and upgrade tests.

The CLI verifies components before activation. Keep runtime files separate from persistent state. Serialize lifecycle changes per installation. Bind the database to an owner-only local transport and the workbench to loopback. Require authenticated access and protect browser mutations against cross-origin requests. The unauthenticated personal API assumes a trusted network boundary and is unsuitable for a native listener. Use the existing identity service and preserve scoped ingestion. A browser exchange must be single-use, expire and bind to the initiating CLI. On explicit consent, trust only this installation’s non-CA localhost server certificate for TLS in the current user’s browser trust store. Verify the pinned live service before changing trust. Never install a system-wide authority. The native supervisor alone enables local grants. The CLI creates a private, single-use digest file, and the browser sends the matching secret from a URL fragment to the existing login endpoint. The server consumes the grant atomically within 90 seconds and issues the ordinary owner session. No reusable password is stored by the CLI.

Keep existing installations explicitly addressable. Require a deliberate migration with backup and restore checks before changing persistent data. Failed downloads and incompatible packages leave the active version usable. A binary rollback must never start against an incompatible schema.

## Trade-offs

Bundling PostgreSQL retains transaction locks, migrations and evidence semantics from [ADR 049](049-postgresql-centric-storage-and-execution.md). SQLite would require a second persistence contract and concurrency model. A container engine adds a host dependency. Bundling native components adds platform-specific builds, licensing, patching and process supervision. Test relocation, private permissions and recovery on clean machines before advertising support.

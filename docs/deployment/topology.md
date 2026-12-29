# Deployment topology

> Target specification. This describes intended behavior, not currently shipped functionality.

The [personal runtime](../adr/058-standalone-personal-runtime.md) supplies the CLI, backend, workbench and private database on the host. The distribution and verification requirements live in [issue #60](https://github.com/mdombrov-33/tessera/issues/60).

## Compose deployment with configurable profiles

Docker, Compose v2, Buildx AMD64/ARM64, GHCR official versioned images, GitHub Actions, Justfile. One primary application image with compiled Vite assets, API/worker/scheduler/migrate entrypoints, controlled one-shot migrations. Optional personal Compose deployment API, worker, scheduler, PostgreSQL+pgvector, DB and shared artifact volumes, loopback only. Shared authenticated profile uses secure transport (optional Caddy/Nginx or existing proxy), configurable external Postgres and S3, independently scalable workers; scaled configuration same architecture, no separate mandatory profile semantics. CLI wraps Compose but direct Compose remains supported; no Python/Bun host requirement for users. Development hybrid native backend/frontend hot reload with Docker DB; Justfile consistent setup/infra/dev/migrate/test/lint/build. Health/readiness, graceful shutdown, non-root runtime, persistent volumes, pinned versions, backups and tested restoration, migration compatibility and explicit upgrade path, connection/resource limits; no Docker socket from web application. No Kubernetes/Helm/Terraform/service mesh initially. Deployment topology and package layout are provisional at file/command level.

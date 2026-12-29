# Backend module structure

The Python backend is a domain-oriented modular monolith. Use the following
conventions when extending existing domains or introducing a new one.

```text
tessera_backend/
  api/
    app.py                   application composition and startup
    browser_session.py       browser authentication and CSRF
    errors.py                domain error to HTTP translation
    frontend.py              compiled workbench serving
    middleware/              origin, caching and request logging
    identity/
      routes.py
      schemas.py
    evidence/
      routes.py
      schemas.py
  domains/
    identity/
      contracts.py           typed application values
      models.py              SQLAlchemy mappings
      repository.py          persistence queries and row operations
      service.py             provisioning, projects and memberships
      sessions.py            account and session lifecycle
      credentials.py         ingestion credentials
      projects.py            transaction-aware public project operations
      errors.py
    evidence/
      contracts.py           canonical evidence types and invariants
      ingestion_contract.py  bounded native ingress and retained record shapes
      snapshot_contract.py   application command for snapshot selection
      models.py
      repository.py
      service.py             ingestion and evidence retrieval
      snapshots.py           snapshot selection and retention
      errors.py
  artifacts/                 authorized artifact storage and reconciliation
  database.py                shared SQLAlchemy metadata
  settings.py                validated operator configuration
```

## Responsibilities and dependencies

- Routes handle HTTP authentication, transport validation, cookies and response
  serialization. Inject services at the composition root. Do not open database
  sessions, construct other services, or reach into repositories from routes.
- API schemas are typed Pydantic requests and responses. Reuse a domain contract
  directly when it already describes exactly the supported wire shape. Keep
  HTTP-only shapes in the owning API package. Use explicit response types and
  regenerate the frontend client when the schema changes. The combined OpenAPI
  document represents both personal and shared identity responses.
- Services implement use cases, enforce resource authorization and own
  transaction boundaries. Workers and other trusted entrypoints use these
  same operations. Split services by cohesive responsibility as they grow.
- Repositories hold SQLAlchemy queries, mapping and persistence operations.
  Give them the caller's active session. They may flush to satisfy dependencies
  but must not independently commit or close a transaction. Avoid generic CRUD
  base classes and repository interfaces without a concrete need.
- Models describe tables and constraints. Contracts describe domain values,
  inputs and results. Do not expose ORM rows through the HTTP boundary.
- Expected application errors derive from DomainError and use fixed, safe
  descriptions. The HTTP boundary maps specific error types to status codes.
  Unexpected faults are handled by the existing request logging middleware.
  Validation responses never include raw input or exception context.
  Follow [operational logging](../development/logging.md) for log events.

Domain modules cannot import HTTP adapters. Other domains may use declared
public service and transaction-aware functions, such as Identity's
`require_project_access`, `lock_project_for_write` and `authorize_ingestion`.
They must not import another domain's models or repositories. The SQLAlchemy
session is passed across these public functions when an operation needs to
share one database transaction. Alembic is a composition entrypoint and must
load all persisted models. Tests enforce the import boundaries.

## Preserve important operation boundaries

- Identity owns actor access, project scope and credentials. Evidence owns
  captured records, versions and evaluation snapshots. Ingestion verification
  and persistence share the project lock and transaction with credential
  revocation. Keep these operations atomic when changing either module.
- Password reset and login synchronize on the account row. Invitation
  acceptance serializes by normalized username, and membership, grant and
  invitation consumption commit together.
- Snapshot creation validates the selected retained evidence using the same
  version lookup as retrieval. Keep the selected versions immutable when
  later metadata arrives.
- Native ingestion manually streams a bounded request before validation.
  Preserve the opt-in content capture policy and the body limit when changing
  routes or schemas.
- Artifact storage has a separate consistency model because PostgreSQL and
  the filesystem cannot commit atomically. Preserve its failure and
  reconciliation behavior. Resource-level metadata integration belongs to
  Evidence when that capability is implemented.

Small modules may remain simple. Create additional files when they own useful
responsibilities. Avoid speculative service layers for trivial system routes.

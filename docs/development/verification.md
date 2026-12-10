# Verification and bootstrap

The repository has working harness validation and
an initial Python backend with a FastAPI application,
a liveness endpoint, unit tests and architecture tests.

Additional verification gates are introduced alongside
the corresponding implementation.

## Current commands

Prerequisites: Python 3.10+ for harness scripts; Just optional for convenience. From repository root:

| Operation                                     | Direct command                                                                         | Just equivalent      |
| --------------------------------------------- | -------------------------------------------------------------------------------------- | -------------------- |
| Inspect prerequisites                         | `python3 scripts/doctor.py`                                                            | `just doctor`        |
| Validate registry, dependencies and doc links | `python3 scripts/check_harness.py`                                                     | `just check-harness` |
| Run harness unit tests                        | `python3 -m unittest discover -s tests/harness -v`                                     | `just test-harness`  |
| List feature state and ready slices           | `python3 scripts/feature_status.py`                                                    | `just status`        |
| Show current and dependency-ready features    | `python3 scripts/feature_status.py next`                                               | `just next`          |
| Show one feature's requirements               | `python3 scripts/feature_status.py feature FND-002`                                    | `just feature FND-002` |
| Run all implemented baseline checks           | See backend commands below in addition to the harness commands above                   | `just check`         |

`./scripts/bootstrap.sh` is a non-installing baseline check; it does not install dependencies, modify Git, start Docker or fetch network content. Doctor distinguishes required scaffold tooling from future prerequisites. `--strict` requires all listed developer tools and a working Docker Compose command; full project runtime versions are to be pinned during M01. GitHub Actions runs current harness checks with no provider credentials.

## Backend commands

Run from the repository root.

| Command                  | Purpose                                          |
| ------------------------ | ------------------------------------------------ |
| `just format-backend`    | Format Python code and fix supported lint issues |
| `just lint-backend`      | Verify formatting and linting                    |
| `just typecheck-backend` | Run strict mypy checks                           |
| `just test-backend`      | Run backend unit and architecture tests          |
| `just check-backend`     | Run all backend quality checks                   |
| `just dev-backend`       | Start the local HTTP application                 |

The `just check` command includes both harness and
backend verification.

GitHub Actions uses the same backend verification
commands as local development.

## Development PostgreSQL

Start the local PostgreSQL 17/pgvector service with `just infra`
(`docker compose -f compose.dev.yaml up -d --wait`). This is development
infrastructure, not the application deployment configuration. It binds only
to loopback on port 55432 and uses disposable development credentials.

Create a separate test database once:
`docker compose -f compose.dev.yaml exec postgres createdb -U tessera tessera_test`.
Run migrations and integration tests against that database with:

```sh
export TESSERA_TEST_DATABASE_URL=postgresql://tessera:tessera_dev@127.0.0.1:55432/tessera_test
just test-integration
```

The integration command upgrades the configured database. The migration test
also creates and drops uniquely named temporary databases, so the test user
needs `CREATEDB`. Use a disposable test database and server, never production.
Tests requiring PostgreSQL are skipped
when the test URL is absent; `just check` alone does not verify them.
For an application database, set `TESSERA_DATABASE_URL` and run `just migrate`.
The volume persists across container restarts. Stop the service with
`docker compose -f compose.dev.yaml stop`.

## Planned checks, activate only with real implementation

| Gate                                                  | Required behavior when introduced                                        |
| ----------------------------------------------------- | ------------------------------------------------------------------------ |
| `just setup`, `just dev`                              | Repeatable dependency setup and native hot reload                        |
| `just test`, `just test-e2e`                          | Real domain and browser checks; no empty passing placeholder             |
| `just check-architecture`                             | Enforce actual dependency boundaries; verify violations are detected     |
| `just check-contracts`                                | Regenerate OpenAPI and clients and reject drift                          |
| `just build`, `just smoke`                            | Package build and installation smoke                                    |

Tests should cover statistical validity, trace ingestion duplicates/late data, durable task recovery, authorization and erasure, UI review workflows and contract conformance; use deterministic providers in routine CI. Relevant release smoke/security/recovery checks must precede each public release. Do not rely on broad coverage percentage as a proxy for meaningful tests.

## M00 acceptance

Review the scaffold, initialize Git, select compatible tool versions and verify local commands. Record the real results in the active plan. Pin Python/Node-compatible/Bun/Go/PostgreSQL and dependencies as each implementation project begins. Do not claim application readiness from harness checks. See [quality](quality.md), [roadmap](roadmap.md).

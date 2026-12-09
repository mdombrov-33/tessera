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
| Run all implemented baseline checks           | `python3 scripts/check_harness.py && python3 -m unittest discover -s tests/harness -v` | `just check`         |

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

## Planned checks, activate only with real implementation

| Gate                                                  | Required behavior when introduced                                        |
| ----------------------------------------------------- | ------------------------------------------------------------------------ |
| `just setup`, `just infra`, `just dev`                | Repeatable dependency setup, development DB and native hot reload        |
| `just test`, `just test-integration`, `just test-e2e` | Real domain, PostgreSQL and browser checks; no empty passing placeholder |
| `just check-architecture`                             | Enforce actual dependency boundaries; verify violations are detected     |
| `just check-contracts`                                | Regenerate OpenAPI and clients and reject drift                          |
| `just migrate`, `just build`, `just smoke`            | Controlled migrations, package build and installation smoke              |

Tests should cover statistical validity, trace ingestion duplicates/late data, durable task recovery, authorization and erasure, UI review workflows and contract conformance; use deterministic providers in routine CI. Relevant release smoke/security/recovery checks must precede each public release. Do not rely on broad coverage percentage as a proxy for meaningful tests.

## M00 acceptance

Review the scaffold, initialize Git, select compatible tool versions and verify local commands. Record the real results in the active plan. Pin Python/Node-compatible/Bun/Go/PostgreSQL and dependencies as each implementation project begins. Do not claim application readiness from harness checks. See [quality](quality.md), [roadmap](roadmap.md).

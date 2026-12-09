# Verification and bootstrap

The initial scaffold has working documentation/registry checks, harness unit tests and a toolchain diagnostic. It has no application code, generated API or deployed services. Product-specific recipes are introduced alongside the corresponding component, rather than green no-op placeholders.

## Current commands

Prerequisites: Python 3.10+ for harness scripts; Just optional for convenience. From repository root:

| Operation | Direct command | Just equivalent |
|---|---|---|
| Inspect prerequisites | `python3 scripts/doctor.py` | `just doctor` |
| Validate registry, dependencies and doc links | `python3 scripts/check_harness.py` | `just check-harness` |
| Run harness unit tests | `python3 -m unittest discover -s tests/harness -v` | `just test-harness` |
| List feature state and ready slices | `python3 scripts/feature_status.py` | `just status` |
| Run all implemented baseline checks | `python3 scripts/check_harness.py && python3 -m unittest discover -s tests/harness -v` | `just check` |

`./scripts/bootstrap.sh` is a non-installing baseline check; it does not install dependencies, modify Git, start Docker or fetch network content. Doctor distinguishes required scaffold tooling from future prerequisites. `--strict` requires all listed developer tools and a working Docker Compose command; full project runtime versions are to be pinned during M01. GitHub Actions runs current harness checks with no provider credentials.

## Planned checks, activate only with real implementation

| Gate | Required behavior when introduced |
|---|---|
| `just setup`, `just infra`, `just dev` | Repeatable dependency setup, development DB and native hot reload |
| `just test`, `just test-integration`, `just test-e2e` | Real domain, PostgreSQL and browser checks; no empty passing placeholder |
| `just check-architecture` | Enforce actual dependency boundaries; verify violations are detected |
| `just check-contracts` | Regenerate OpenAPI and clients and reject drift |
| `just migrate`, `just build`, `just smoke` | Controlled migrations, package build and installation smoke |

Tests should cover statistical validity, trace ingestion duplicates/late data, durable task recovery, authorization and erasure, UI review workflows and contract conformance; use deterministic providers in routine CI. Relevant release smoke/security/recovery checks must precede each public release. Do not rely on broad coverage percentage as a proxy for meaningful tests.

## M00 acceptance

Review the scaffold, initialize Git, select compatible tool versions and verify local commands. Record the real results in the active plan. Pin Python/Node-compatible/Bun/Go/PostgreSQL and dependencies as each implementation project begins. Do not claim application readiness from harness checks. See [quality](quality.md), [roadmap](roadmap.md).

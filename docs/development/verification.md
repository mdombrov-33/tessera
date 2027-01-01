# Verification and bootstrap

Run `just doctor` to inspect tools. See the [toolchain](toolchain.md) for runtime
requirements. From the repository root, install locked dependencies and the Go linter.

```sh
uv sync --directory backend --locked
bun install --cwd frontend --frozen-lockfile
go install github.com/golangci/golangci-lint/v2/cmd/golangci-lint@v2.16.0
```

Add the Go binary directory to your PATH. Run `just check` or `make check`.
Both run the same two groups as CI on pushes to main and dev and on pull requests.

| Command | Coverage |
| --- | --- |
| `just check-project` | Harness, launcher, CLI, API contracts and frontend |
| `just check-backend` | Ruff, strict mypy and pytest, including architecture tests |
| `just check-harness` | Registry, dependencies and documentation links |
| `just test-harness` | Harness unit tests |
| `just check-launcher` | Root Go module and Python distribution and recovery tests |
| `just check-cli` | Go module under `cli/` |
| `just check-architecture` | Backend architecture tests alone, including domain repository ownership |
| `just check-contracts` | Frontend and Go client drift |
| `just lint-frontend` | Biome formatting, lint and import organization |
| `just test-frontend` | Vitest |
| `just build-frontend` | TypeScript and Vite production build |

Both Go checks run golangci-lint with gofmt, compiler directive validation,
TODO and FIXME detection, ineffective assignment and unused code checks,
and Staticcheck's SA rules. Each runs `go vet ./...` and `go test ./...` in
its module. Launcher tests require temporary loopback listeners.

Biome discovers JavaScript, TypeScript and CSS throughout `frontend/`,
including tests and configuration scripts. It honors Git ignores and excludes
build output and the generated `src/api/schema.ts`.

CI also runs PostgreSQL integration and the personal runtime workflow.
Run applicable browser and packaged deployment checks separately. Record
skips and failures alongside passing results. Human acceptance remains separate.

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

## Development PostgreSQL

Start the local PostgreSQL 17/pgvector service with `just infra`
(`docker compose -f compose.dev.yaml up -d --wait`). This is development
infrastructure, not the application deployment configuration. It binds only
to loopback on port 55432 and uses disposable development credentials.

Run the integration suite with:

```sh
just test-integration
```

By default this starts a separate `postgres-test` Compose service on loopback
port 55433, waits for it to become healthy, and migrates its test database.
Its storage is temporary: stopping the container discards its data. Stop it
with `just stop-test-db`. `just infra`
starts only the development database; the test service is in the `test` profile.

To use another disposable PostgreSQL server, set `TESSERA_TEST_DATABASE_URL`
before running `just test-integration`; the command then uses that server
without starting the Compose test service. The integration command upgrades
the configured database. The migration test also creates and drops uniquely
named temporary databases, so the test user needs `CREATEDB`. Use a disposable
test database and server, never production.
Tests requiring PostgreSQL are skipped
when the test URL is absent; `just check` alone does not verify them.
For an application database, set `TESSERA_DATABASE_URL` and run `just migrate`.
The volume persists across container restarts. Stop the service with
`docker compose -f compose.dev.yaml stop`.

## Workbench development

For a separate local demo with fictional traces and a sample study, run `just demo-setup`, then start `just demo-backend` and `just demo-frontend` in separate terminals. Open `http://127.0.0.1:5174`. The demo uses its own PostgreSQL service and volume on port 55434, separate from development and test data. Re-running setup preserves changes and avoids duplicating the examples. Stop the servers with Ctrl-C and the database with `just stop-demo-db`.

In **Analyze**, select the demo study or create a study with a name and purpose. Choose **New cohort** and select manual IDs, a filtered random sample, a stratified sample by outcome or targeted discovery. See the [workbench examples](../../frontend/README.md#investigate-an-execution-outcome). Initial selection uses up to 100 traces from a frame of at most 10,000 matching retained traces in the current environment. Open **Selection details** to verify the filters, creator, time and any initial sampling probabilities. Trace links open captured versions in Explore.

Use **Add traces** to add up to 100 IDs in the same scope with a reason. Verify that existing members are kept, each addition records its own provenance and the initial sample probabilities exclude additions. The cohort limit is 1,000 traces. A measurement label records intent. Sampling probabilities describe the matching retained traces at creation.

From `frontend`, use `bun install --frozen-lockfile`, `bun run lint`, `bun run test`, and `bun run build`. The matching root commands are `just lint-frontend`, `just test-frontend`, and `just build-frontend`. For the browser smoke, start the configured personal backend on port 8080 and the Vite server on port 5173, then run `just test-e2e-frontend`; the test requires Google Chrome and a disposable database. Vite proxies identity requests to the local backend. This development server is not a production deployment.

To serve the compiled workbench from the configured Python application, build the frontend and set `TESSERA_FRONTEND_DIST` to the absolute path of `frontend/dist` before starting the backend. Startup fails if the configured directory lacks `index.html` or `assets`. The server exposes the current workbench routes, favicon and assets on the same origin as the API; unknown routes and missing assets remain 404s. This is a serving mechanism, not a packaged deployment image. Without the variable, the backend remains API-only.

For the shared-mode HTTPS browser smoke, start the test service with `docker compose -f compose.dev.yaml up -d --wait postgres-test`, export `TESSERA_TEST_DATABASE_URL=postgresql://tessera_test:tessera_test@127.0.0.1:55433/tessera_test`, and run `just test-e2e-shared`. Alternatively, set the URL to another disposable PostgreSQL server. It requires Bun, Google Chrome, OpenSSL and a disposable PostgreSQL server whose test user can create databases. The command builds the frontend, creates and migrates a temporary database, starts a local HTTPS server with a temporary self-signed certificate, exercises real sign-in, authorization, project selection, reload and sign-out, then stops the server and drops its temporary database. Chrome is configured to accept that test certificate only for this smoke.

The real Explore browser integration test also requires the frontend build, installed frontend dependencies, Node, Chrome and a disposable PostgreSQL server with `CREATEDB`. After `just build-frontend`, set `TESSERA_TEST_DATABASE_URL` and `TESSERA_EXPLORE_BROWSER_TEST=1`, then run `just test-integration`. It starts a personal-mode API with its own migrated database and exercises session navigation, filters, captures and unscoped evidence. It is skipped without the opt-in variable; the normal PostgreSQL suite does not require browser tooling.

The Analysis browser integration test uses the same prerequisites. After building the frontend, set `TESSERA_TEST_DATABASE_URL` and `TESSERA_ANALYSIS_BROWSER_TEST=1`, then run `backend/.venv/bin/pytest -q backend/tests/integration/test_analysis.py`. It uses a temporary migrated database and exercises study and cohort creation and captured-trace navigation in Chrome.

For the Caddy-backed local installation, build the local image with `docker build -t tessera:local .`, then run `python3 scripts/smoke_compose_local_auth.py` from the repository root. It requires Docker Compose, Go, Node, installed frontend dependencies and Google Chrome. It creates and removes a uniquely named disposable Compose project and volume. The Python client verifies HTTPS against the disposable installation CA. The smoke also recreates services with direct Compose and checks CA persistence. Chrome exercises the workbench with test-only certificate bypass. User trust stores are untouched.

To exercise an extracted CLI archive instead of `go run`, set `TESSERA_SMOKE_CLI` to the absolute path of its executable when running the same smoke. For an archive configured with a pinned registry image, also set `TESSERA_SMOKE_IMAGE` to that exact reference. Otherwise the smoke expects `tessera:local`.

Run `python3 scripts/smoke_compose_direct.py --image tessera:local` to test a fresh installation without the Tessera CLI. The script uses the specified local image ID, bootstraps a disposable owner, verifies HTTPS and sign-in, removes and recreates containers with the existing volumes, and checks that the session persists. It removes its own test services and volumes on exit.

To exercise a particular variant of a local multi-platform candidate, pass `--platform linux/arm64` or `--platform linux/amd64`. The smoke checks the architecture inside the running application container. Record whether the platform ran natively or under emulation.

## API contract drift

`just check-contracts` regenerates both clients in temporary directories and
compares them with the committed files. The frontend uses the combined
personal and shared OpenAPI contract. The Go client uses the CLI identity
subset. Format the backend contracts first and regenerate the affected client.

For frontend types, run the following from the root.

```sh
backend/.venv/bin/python scripts/generate_personal_openapi.py > /private/tmp/tessera-openapi.json
(cd frontend && bunx openapi-typescript /private/tmp/tessera-openapi.json -o src/api/schema.ts)
```

For the Go client, run this from the root.

```sh
backend/.venv/bin/python scripts/check_cli_contract.py --write
```

Run `just check-contracts` again and review the generated diff.

## Release checks

Tests should cover statistical validity, trace ingestion duplicates/late data, durable task recovery, authorization and erasure, UI review workflows and contract conformance; use deterministic providers in routine CI. Relevant release smoke/security/recovery checks must precede each public release. Do not rely on broad coverage percentage as a proxy for meaningful tests.

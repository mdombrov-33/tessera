# Development toolchain

## Runtime targets

| Component        | Baseline                      |
| ---------------- | ----------------------------- |
| Python platform  | Python 3.14.x                 |
| Python tooling   | uv                            |
| Frontend tooling | Bun 1.4.x                     |
| CLI              | Go 1.27.x                     |
| Database         | PostgreSQL 17.x with pgvector |
| Containers       | Docker 29.x                   |
| Orchestration    | Docker Compose                |
| Task runner      | Just                          |

Python is managed through uv independently of the system
interpreter. The repository declares its Python version
in `backend/.python-version`.

Exact dependency versions are managed through native
manifests and committed lockfiles.

Runtime compatibility is verified incrementally as
application components are introduced.

## Development conventions

- Use uv for Python dependencies and virtual environments.
- Use Bun for frontend dependency management.
- Use Go modules for CLI dependencies.
- Use Docker Compose for local infrastructure.
- Expose common engineering commands through Just.
- Do not install application dependencies globally.
- Do not introduce dependencies before they are needed.

## Native tooling conventions

Use official project tooling to initialize projects
and generate tool-managed artifacts. Customize the
generated baseline rather than recreating it manually.

### Python

- Initialize packages using `uv init`.
- Manage Python versions using `uv python`.
- Add dependencies using `uv add`.
- Remove dependencies using `uv remove`.
- Resolve dependencies using `uv lock`.
- Synchronize environments using `uv sync`.
- Execute project tools using `uv run`.
- Never manually edit `uv.lock`.

### TypeScript

- Initialize applications using official framework
  scaffolding commands.
- Manage dependencies using Bun.
- Generate shadcn/ui components using its CLI.
- Never manually edit dependency lockfiles.

### Go

- Initialize modules using `go mod init`.
- Manage dependencies using native Go module tooling.
- Synchronize module dependencies using `go mod tidy`.
- Format Go code using gofmt.
- Never manually construct go.sum entries.

### Database migrations

- Initialize Alembic using its CLI.
- Generate revision files using `alembic revision`.
- Use autogeneration for supported schema changes.
- Manually review and correct generated migration logic.
- Never fabricate revision identifiers or manually
  construct migration history.
- Verify migrations against a real test database.

### Generated contracts

- Generate OpenAPI specifications from the backend.
- Generate clients using the selected code generators.
- Modify authoritative schemas rather than generated
  client files.
- Regenerate affected artifacts after contract changes.

Run `just check-contracts` from the repository root after installing the
locked backend and frontend dependencies. It compares both clients with
freshly generated output in temporary directories. The workbench uses the
combined personal and shared schema. The CLI uses only the six identity
operations selected by `scripts/generate_personal_openapi.py --cli`.

To regenerate the Go client, run

```sh
backend/.venv/bin/python scripts/check_cli_contract.py --write
```

The script uses `go run` with oapi-codegen v2.5.1. Go may need access to
the module proxy and checksum database. Review the generated diff and run
`just check-contracts` again.

### Exceptions

Handwritten application code, configuration adjustments,
custom migration logic, tests, and documentation are
expected.

When an official generator is unavailable or unsuitable,
document the reason before using an alternative approach.

## Environment verification

Run `just doctor` to inspect installed development tools
and `just check` to verify the repository harness.

Tool detection does not establish application runtime
compatibility or service health.

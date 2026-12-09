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
in `.python-version`.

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

## Environment verification

Run `just doctor` to inspect installed development tools
and `just check` to verify the repository harness.

Tool detection does not establish application runtime
compatibility or service health.

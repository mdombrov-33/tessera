# Current handoff

- M00 completed.
- FND-001 verified.
- Python backend initialized with uv and Python 3.14.
- FastAPI application factory and liveness endpoint available.
- Ruff, mypy, pytest and architecture checks configured.
- FND-002 is verified; review and verification evidence, including remaining risks, are in `harness/plans/completed/FND-002.md`.
- FND-003 is verified: identity persistence, shared authentication, project scope and review evidence are recorded in `harness/plans/completed/FND-003.md`. Shared deployment currently supports direct TLS only.
- FND-004 is verified with human acceptance; the Paper workbench passed personal and shared browser smoke and contract drift checks. FND-005 owns packaged installation smoke. See `harness/plans/completed/FND-004.md`.
- FND-005 is in progress. `tessera init` starts the authenticated workbench behind Caddy and offers current-user browser trust during interactive setup. The disposable install smoke passed HTTPS verification, wrong-password rejection on retry, direct Compose recreation, and Chrome workbench sign-in and sign-out. Platform trust verification, release image distribution and the rest of the CLI lifecycle remain open. See `harness/plans/active/FND-005.md`.

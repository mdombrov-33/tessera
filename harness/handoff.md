# Current handoff

- M00 completed.
- FND-001 verified.
- Python backend initialized with uv and Python 3.14.
- FastAPI application factory and liveness endpoint available.
- Ruff, mypy, pytest and architecture checks configured.
- FND-002 is verified; review and verification evidence, including remaining risks, are in `harness/plans/completed/FND-002.md`.
- FND-003 is verified: identity persistence, shared authentication, project scope and review evidence are recorded in `harness/plans/completed/FND-003.md`. Shared deployment currently supports direct TLS only.
- FND-004 is in progress: the Paper shell uses Tailwind/shadcn, supports shared sign-in and server-authorized project discovery, and has passed a real shared HTTPS browser smoke against the backend and PostgreSQL. Packaged-deployment verification, contract drift enforcement and human review remain. See `harness/plans/active/FND-004.md`.

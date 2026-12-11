# Current handoff

- M00 completed.
- FND-001 verified.
- Python backend initialized with uv and Python 3.14.
- FastAPI application factory and liveness endpoint available.
- Ruff, mypy, pytest and architecture checks configured.
- FND-002 is verified; review and verification evidence, including remaining risks, are in `harness/plans/completed/FND-002.md`.
- FND-003 is verified: identity persistence, shared authentication, project scope and review evidence are recorded in `harness/plans/completed/FND-003.md`. Shared deployment currently supports direct TLS only.
- FND-004 is verified with human acceptance; the Paper workbench passed personal and shared browser smoke and contract drift checks. FND-005 owns packaged installation smoke. See `harness/plans/completed/FND-004.md`.
- FND-005 is in progress and its installation issues are being closed by user decision as product work resumes. `init`, `up`, `status` and `doctor` exist; candidate CLI and direct Compose installation checks pass. Public-release security review, native platform and browser trust/recovery, provenance, clean downloads and human acceptance remain open. See `docs/deployment/personal-installation-status.md` for the consolidated status and `harness/plans/active/FND-005.md` for historical evidence.
- TRC-001 is dependency-ready and is the proposed next product feature; agree its scope before starting. FND-005 remains unverified and does not satisfy dependencies requiring it verified.

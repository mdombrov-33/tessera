# Only real, implemented scaffold commands. Add product recipes with product code.
default:
    @just --list

doctor:
    python3 scripts/doctor.py

check-harness:
    python3 scripts/check_harness.py

test-harness:
    python3 -m unittest discover -s tests/harness -v

check: check-harness test-harness check-backend

status:
    python3 scripts/feature_status.py

bootstrap:
    bash scripts/bootstrap.sh

format-backend:
    cd backend && uv run --locked ruff format .
    cd backend && uv run --locked ruff check --fix .

lint-backend:
    cd backend && uv run --locked ruff format --check .
    cd backend && uv run --locked ruff check .

typecheck-backend:
    cd backend && uv run --locked mypy

test-backend:
    cd backend && uv run --locked pytest -v

check-backend: lint-backend typecheck-backend test-backend

dev-backend:
    cd backend && uv run --locked uvicorn tessera_backend.api.app:create_app --factory --reload --host 127.0.0.1 --port 8080

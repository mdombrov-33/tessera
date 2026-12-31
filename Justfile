# Only real, implemented scaffold commands. Add product recipes with product code.
default:
    @just --list

doctor:
    python3 scripts/doctor.py

check-harness:
    python3 scripts/check_harness.py

test-harness:
    python3 -m unittest discover -s tests/harness -v

check: check-project check-backend

check-project: check-harness test-harness check-launcher check-cli check-contracts lint-frontend test-frontend build-frontend

status:
    python3 scripts/feature_status.py

next:
    python3 scripts/feature_status.py next

feature id:
    python3 scripts/feature_status.py feature {{quote(id)}}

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

check-architecture:
    cd backend && uv run --locked pytest -q tests/architecture

check-launcher:
    golangci-lint run
    go vet ./...
    go test ./...
    python3 -m unittest scripts.test_distribution_release scripts.test_verify_distribution

check-cli:
    cd cli && golangci-lint run
    cd cli && go vet ./...
    cd cli && go test ./...

check-contracts:
    backend/.venv/bin/python scripts/check_frontend_contract.py
    backend/.venv/bin/python scripts/check_cli_contract.py

lint-frontend:
    cd frontend && bun run lint

test-frontend:
    cd frontend && bun run test

build-frontend:
    cd frontend && bun run build

test-e2e-frontend:
    cd frontend && bun run test:e2e

test-e2e-shared: build-frontend
    test -n "${TESSERA_TEST_DATABASE_URL:-}"
    cd backend && TESSERA_SHARED_BROWSER_TEST=1 uv run --locked pytest -q -s tests/integration/test_identity.py::test_shared_workbench_in_browser

dev-backend:
    cd backend && TESSERA_ENV_FILE=${TESSERA_ENV_FILE:-{{quote(justfile_directory() / ".env")}}} uv run --locked uvicorn tessera_backend.api.app:create_configured_app --factory --reload --host 127.0.0.1 --port 8080 --no-proxy-headers --no-access-log

infra:
    docker compose -f compose.dev.yaml up -d --wait

stop-test-db:
    docker compose -f compose.dev.yaml stop postgres-test

demo-setup:
    docker compose -f compose.dev.yaml --profile demo up -d --wait postgres-demo
    cd backend && uv run --locked python ../scripts/seed_demo.py --provision
    cd backend && TESSERA_DATABASE_URL=postgresql://tessera_demo:tessera_demo@127.0.0.1:55434/tessera_traces uv run --locked alembic upgrade head
    cd backend && uv run --locked python ../scripts/seed_demo.py

demo-backend:
    cd backend && TESSERA_DATABASE_URL=postgresql://tessera_demo:tessera_demo@127.0.0.1:55434/tessera_traces TESSERA_MODE=personal uv run --locked uvicorn tessera_backend.api.app:create_configured_app --factory --host 127.0.0.1 --port 8081 --no-proxy-headers --no-access-log

demo-frontend:
    cd frontend && VITE_TESSERA_DEMO=1 TESSERA_API_ORIGIN=http://127.0.0.1:8081 bun run dev --host 127.0.0.1 --port 5174 --strictPort --bypass-lock

stop-demo-db:
    docker compose -f compose.dev.yaml --profile demo stop postgres-demo

migrate:
    cd backend && TESSERA_ENV_FILE=${TESSERA_ENV_FILE:-{{quote(justfile_directory() / ".env")}}} uv run --locked alembic upgrade head

test-integration:
    #!/usr/bin/env bash
    set -eu
    if [ -z "${TESSERA_TEST_DATABASE_URL:-}" ]; then
        docker compose -f compose.dev.yaml up -d --wait postgres-test
        export TESSERA_TEST_DATABASE_URL=postgresql://tessera_test:tessera_test@127.0.0.1:55433/tessera_test
    fi
    cd backend
    TESSERA_DATABASE_URL="$TESSERA_TEST_DATABASE_URL" uv run --locked alembic upgrade head
    uv run --locked pytest -v tests/integration

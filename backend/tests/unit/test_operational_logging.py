import json
from uuid import uuid4

from fastapi.testclient import TestClient

from tessera_backend.api.app import create_app, create_configured_app
from tessera_backend.api.operational_logging import make_logger


def records(stderr: str) -> list[dict[str, object]]:
    return [json.loads(line) for line in stderr.splitlines() if line.startswith("{")]


def test_request_correlation_and_sensitive_data_are_safe(capsys, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("TESSERA_LOG_FORMAT", "json")
    app = create_app()
    supplied = str(uuid4())
    with TestClient(app) as client:
        response = client.get(
            "/health/live?token=secret-query",
            headers={"X-Request-ID": supplied, "Authorization": "Bearer secret-header"},
        )
        missing = client.get(
            "/secret-path?password=secret-query", headers={"X-Request-ID": "secret-invalid"}
        )
    events = records(capsys.readouterr().err)
    assert response.headers["x-request-id"] == supplied
    assert missing.headers["x-request-id"] != "secret-invalid"
    assert len(events) == 2
    assert events[0]["request_id"] == supplied
    assert events[0]["route"] == "/health/live"
    assert events[1]["route"] == "unmatched"
    assert events[1]["status"] == 404
    assert "secret" not in json.dumps(events)


def test_exception_is_logged_once_without_secret(capsys, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("TESSERA_LOG_FORMAT", "json")
    app = create_app()

    @app.get("/broken")
    async def broken() -> None:
        raise RuntimeError("secret-error-value")

    with TestClient(app) as client:
        response = client.get("/broken")
    events = records(capsys.readouterr().err)
    assert response.status_code == 500
    assert response.headers["x-request-id"] == events[0]["request_id"]
    assert len(events) == 1
    assert events[0]["level"] == "error"
    assert events[0]["error_type"] == "RuntimeError"
    assert events[0]["stack"]
    assert "secret-error-value" not in json.dumps(events)


def test_console_output_and_startup_failure(capsys, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("TESSERA_LOG_FORMAT", "console")
    monkeypatch.delenv("TESSERA_DATABASE_URL", raising=False)
    try:
        create_configured_app()
    except RuntimeError:
        pass
    else:
        raise AssertionError("missing database URL accepted")
    output = capsys.readouterr().err
    assert "startup_failed" in output
    assert "ValueError" in output
    assert "missing_database_url" in output


def test_redaction_and_debug_filter(capsys, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("TESSERA_LOG_FORMAT", "json")
    monkeypatch.setenv("TESSERA_LOG_LEVEL", "INFO")
    logger = make_logger()
    logger.debug("hidden_debug")
    logger.info("test_event", nested={"password": "secret-value"})
    events = records(capsys.readouterr().err)
    assert len(events) == 1
    assert events[0]["nested"] == {"password": "[redacted]"}


def test_request_context_is_bound_and_reset(capsys, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from fastapi import Request

    monkeypatch.setenv("TESSERA_LOG_FORMAT", "json")
    app = create_app()

    @app.get("/context")
    async def context(request: Request) -> dict[str, bool]:
        request.app.state.logger.info("operation_complete")
        return {"ok": True}

    with TestClient(app) as client:
        first = client.get("/context")
        second = client.get("/context")
    events = records(capsys.readouterr().err)
    assert len(events) == 4
    assert events[0]["request_id"] == events[1]["request_id"] == first.headers["x-request-id"]
    assert events[2]["request_id"] == events[3]["request_id"] == second.headers["x-request-id"]
    assert first.headers["x-request-id"] != second.headers["x-request-id"]


def test_startup_exception_does_not_expose_connection_details(capsys, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import pytest

    monkeypatch.setenv("TESSERA_LOG_FORMAT", "json")
    monkeypatch.setenv("TESSERA_DATABASE_URL", "postgresql://user:secret-password@localhost/db")

    def fail(_url: str) -> None:
        raise RuntimeError("secret-password")

    monkeypatch.setattr("tessera_backend.api.app.create_engine", fail)
    with pytest.raises(RuntimeError) as raised:
        create_configured_app()
    output = capsys.readouterr().err
    assert "secret-password" not in output
    assert "secret-password" not in str(raised.value)
    assert records(output)[0]["reason"] == "application_initialization_failed"


def test_security_rejection_is_correlated(capsys, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from typing import Any, cast

    monkeypatch.setenv("TESSERA_LOG_FORMAT", "json")
    monkeypatch.setattr("tessera_backend.api.app.IdentityService", lambda _engine: object())
    app = create_app(identity_engine=cast(Any, object()))
    with TestClient(app) as client:
        response = client.get("/health/live", headers={"Host": "untrusted.example"})
    events = records(capsys.readouterr().err)
    assert response.status_code == 403
    assert len(events) == 1
    assert events[0]["request_id"] == response.headers["x-request-id"]
    assert events[0]["status"] == 403

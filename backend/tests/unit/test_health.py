from fastapi.testclient import TestClient

from tessera_backend.api.app import create_app


def test_liveness_returns_ok() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_liveness_is_in_openapi_schema() -> None:
    app = create_app()
    schema = app.openapi()

    assert "/health/live" in schema["paths"]
    assert "get" in schema["paths"]["/health/live"]


def test_application_factory_creates_independent_instances() -> None:
    first = create_app()
    second = create_app()

    assert first is not second

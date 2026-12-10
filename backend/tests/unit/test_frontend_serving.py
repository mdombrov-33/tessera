from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from tessera_backend.api.app import create_app


def test_frontend_serves_only_known_workbench_routes_and_assets(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<html>workbench</html>")
    (tmp_path / "favicon.svg").write_text("<svg></svg>")
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("console.log('workbench')")

    with TestClient(create_app(frontend_dist=tmp_path)) as client:
        for path in ("/", "/projects/project-1/environments/env-1"):
            response = client.get(path)
            assert response.status_code == 200
            assert response.text == "<html>workbench</html>"
            assert response.headers["cache-control"] == "no-store"

        assert client.get("/assets/app.js").text == "console.log('workbench')"
        assert client.get("/favicon.svg").text == "<svg></svg>"
        assert client.get("/assets/missing.js").status_code == 404
        assert client.get("/identity/missing").status_code == 404
        assert client.get("/projects/project-1").status_code == 404
        assert client.get("/health/live").json() == {"status": "ok"}
        assert client.post("/projects/project-1/environments/env-1").status_code == 405


def test_frontend_requires_a_complete_build(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="frontend build"):
        create_app(frontend_dist=tmp_path)


def test_frontend_is_optional() -> None:
    with TestClient(create_app()) as client:
        assert client.get("/").status_code == 404


def test_frontend_respects_personal_loopback_protection(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("workbench")
    (tmp_path / "assets").mkdir()
    engine = create_engine("sqlite://")
    app = create_app(identity_engine=engine, frontend_dist=tmp_path)
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 1234)) as client:
        assert client.get("/").status_code == 200
        assert client.get("/", headers={"host": "example.com"}).status_code == 403
        assert client.get("/assets/missing.js", headers={"host": "example.com"}).status_code == 403
    engine.dispose()

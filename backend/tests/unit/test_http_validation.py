from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from tessera_backend.api.app import create_app
from tessera_backend.domains.identity.contracts import SessionIdentity


def test_invalid_credentials_do_not_echo_input() -> None:
    with patch("tessera_backend.api.app.IdentityService.has_shared_owner", return_value=True):
        app = create_app(
            identity_engine=MagicMock(), mode="shared", public_origin="https://example.test"
        )
    with TestClient(app, base_url="https://example.test") as client:
        for path, payload in (
            ("/identity/login", {"username": "test", "password": "synthetic-secret" * 100}),
            (
                "/identity/accept-invitation",
                {
                    "username": "test",
                    "password": "synthetic-secret",
                    "token": "synthetic-token" * 100,
                },
            ),
        ):
            response = client.post(path, json=payload, headers={"Origin": "https://example.test"})
            assert response.status_code == 422
            assert "synthetic-" not in response.text


def test_non_ascii_and_duplicate_csrf_headers_are_rejected() -> None:
    with patch("tessera_backend.api.app.IdentityService.has_shared_owner", return_value=True):
        app = create_app(
            identity_engine=MagicMock(), mode="shared", public_origin="https://example.test"
        )
    with (
        patch(
            "tessera_backend.domains.identity.sessions.SessionService.session_identity",
            return_value=SessionIdentity("actor", "csrf"),
        ),
        TestClient(app, base_url="https://example.test") as client,
    ):
        for values in (
            [(b"x-csrf-token", b"\xff")],
            [(b"x-csrf-token", b"csrf"), (b"x-csrf-token", b"csrf")],
        ):
            response = client.post(
                "/identity/logout", headers=[(b"origin", b"https://example.test"), *values]
            )
            assert response.status_code == 403

import hashlib
import os
import socket
import subprocess
import sys
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.api.app import create_app
from tessera_backend.domains.identity.models import Environment
from tessera_backend.domains.identity.service import IdentityService
from tessera_backend.domains.identity.sessions import SessionService


@pytest.fixture
def identity_database() -> Iterator[Engine]:
    url = os.environ.get("TESSERA_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TESSERA_TEST_DATABASE_URL to a disposable PostgreSQL database")
    database = "tessera_identity_" + uuid.uuid4().hex
    parts = urlsplit(url)
    isolated_url = urlunsplit(
        (parts.scheme, parts.netloc, "/" + database, parts.query, parts.fragment)
    )
    backend = Path(__file__).resolve().parents[2]
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database)))
        engine = create_engine(isolated_url.replace("postgresql://", "postgresql+psycopg://", 1))
        try:
            subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                cwd=backend,
                env=os.environ | {"TESSERA_DATABASE_URL": isolated_url},
                check=True,
            )
            yield engine
        finally:
            engine.dispose()
            conn.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(database)))


def test_personal_owner_and_default_project_survive_restart(identity_database: Engine) -> None:
    first = IdentityService(identity_database).personal_owner()
    after_restart = IdentityService(identity_database).personal_owner()

    assert first == after_restart
    assert first.actor_id
    assert first.workspace_id
    assert first.project_id
    assert first.application_id
    assert first.environment_id


def test_shared_bootstrap_links_existing_owner_and_requires_valid_credentials(
    identity_database: Engine,
) -> None:
    service = IdentityService(identity_database)
    owner = service.personal_owner()
    service.bootstrap_shared_owner("owner@example.test", "correct horse battery staple")

    assert (
        SessionService(identity_database).authenticate(
            "owner@example.test", "correct horse battery staple"
        )
        == owner.actor_id
    )
    assert (
        SessionService(identity_database).authenticate("owner@example.test", "wrong password")
        is None
    )
    assert service.personal_owner() == owner
    with pytest.raises(ValueError):
        service.bootstrap_shared_owner("other@example.test", "another valid password")


def test_personal_identity_is_available_only_to_local_same_origin_requests(
    identity_database: Engine,
) -> None:
    app = create_app(identity_engine=identity_database, mode="personal")
    with TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 50000)) as client:
        response = client.get("/identity/me")
        assert response.status_code == 200
        assert (
            response.json()["actor_id"]
            == IdentityService(identity_database).personal_owner().actor_id
        )
        assert (
            client.get("/identity/me", headers={"Origin": "https://attacker.example"}).status_code
            == 403
        )
        assert client.get("/identity/me", headers={"Host": "attacker.example"}).status_code == 403
    with TestClient(app, base_url="http://localhost:8080", client=("192.0.2.4", 50000)) as remote:
        assert remote.get("/identity/me").status_code == 403


def test_invited_account_has_only_its_assigned_project_scope(identity_database: Engine) -> None:
    service = IdentityService(identity_database)
    owner = service.personal_owner()
    service.bootstrap_shared_owner("owner@example.test", "correct horse battery staple")
    other_project = service.create_project(owner.actor_id, owner.workspace_id, "Private")
    invitation = service.invite(owner.actor_id, owner.project_id)
    reviewer = service.accept_invitation(
        invitation, "reviewer@example.test", "another long password"
    )

    assert (
        SessionService(identity_database).authenticate(
            "reviewer@example.test", "another long password"
        )
        == reviewer
    )
    assert service.can_access_project(reviewer, owner.project_id)
    assert not service.can_access_project(reviewer, other_project)
    assert {p.id for p in service.accessible_projects(owner.actor_id)} == {
        owner.project_id,
        other_project,
    }
    assert [p.id for p in service.accessible_projects(reviewer)] == [owner.project_id]
    assert service.accessible_projects(str(uuid.uuid4())) == []
    assert not service.can_access_project(reviewer, str(uuid.uuid4()))
    assert not service.can_access_project(str(uuid.uuid4()), owner.project_id)
    with pytest.raises(ValueError):
        service.accept_invitation(invitation, "replay@example.test", "another long password")
    with pytest.raises(PermissionError):
        service.invite(reviewer, owner.project_id)
    second_invitation = service.invite(owner.actor_id, other_project)
    with pytest.raises(ValueError):
        service.accept_invitation(second_invitation, "reviewer@example.test", "incorrect password")
    linked = service.accept_invitation(
        second_invitation, "reviewer@example.test", "another long password"
    )
    assert linked == reviewer
    assert service.can_access_project(reviewer, other_project)
    grants = service.project_access_history(owner.actor_id, other_project)
    assert len(grants) == 1
    assert grants[0].actor_id == reviewer
    assert grants[0].granted_by == owner.actor_id


def test_shared_http_requires_authentication_scope_and_csrf(identity_database: Engine) -> None:
    service = IdentityService(identity_database)
    owner = service.personal_owner()
    service.bootstrap_shared_owner("owner@example.test", "correct horse battery staple")
    other_project = service.create_project(owner.actor_id, owner.workspace_id, "Private")
    reviewer = service.accept_invitation(
        service.invite(owner.actor_id, owner.project_id),
        "reviewer@example.test",
        "another long password",
    )
    app = create_app(
        identity_engine=identity_database, mode="shared", public_origin="https://example.test"
    )
    with TestClient(app, base_url="https://example.test") as client:
        assert client.get("/identity/me").status_code == 401
        assert client.get("/identity/projects").status_code == 401
        assert (
            client.post(
                "/identity/login",
                json={"username": "reviewer@example.test", "password": "another long password"},
            ).status_code
            == 403
        )
        response = client.post(
            "/identity/login",
            headers={"Origin": "https://example.test"},
            json={"username": "reviewer@example.test", "password": "another long password"},
        )
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        csrf = response.json()["csrf_token"]
        assert (
            "HttpOnly" in response.headers["set-cookie"]
            and "Secure" in response.headers["set-cookie"]
        )
        assert client.get("/identity/me").json()["actor_id"] == reviewer
        connection = {
            "project_id": str(uuid.uuid4()),
            "environment_id": str(uuid.uuid4()),
            "credential_id": str(uuid.uuid4()),
            "token_hash": "a" * 64,
            "project_name": "Development app",
            "environment_name": "Development",
            "create_project": True,
            "create_environment": True,
            "capture_content": False,
        }
        assert (
            client.put(
                "/identity/connection",
                headers={"Origin": "https://example.test", "X-CSRF-Token": csrf},
                json=connection,
            ).status_code
            == 404
        )
        discovery = client.get("/identity/projects")
        assert discovery.status_code == 200
        assert discovery.json() == [
            {
                "id": owner.project_id,
                "name": "Default",
                "environments": [{"id": owner.environment_id, "name": "Default"}],
            }
        ]
        previous_cookie = client.cookies.get("__Host-tessera_session")
        rotated = client.post(
            "/identity/login",
            headers={"Origin": "https://example.test"},
            json={"username": "reviewer@example.test", "password": "another long password"},
        )
        assert rotated.status_code == 200
        assert client.cookies.get("__Host-tessera_session") != previous_cookie
        assert SessionService(identity_database).session_identity(previous_cookie or "") is None
        csrf = rotated.json()["csrf_token"]
        assert client.get(f"/projects/{owner.project_id}").status_code == 200
        assert client.get(f"/projects/{other_project}").status_code == 404
        assert client.get(f"/projects/{uuid.uuid4()}").status_code == 404
        assert (
            client.post("/identity/logout", headers={"Origin": "https://example.test"}).status_code
            == 403
        )
        assert (
            client.post(
                "/identity/logout", headers={"Origin": "https://evil.example", "X-CSRF-Token": csrf}
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/identity/logout", headers={"Origin": "https://example.test", "X-CSRF-Token": csrf}
            ).status_code
            == 200
        )
        assert client.get("/identity/me").status_code == 401
        assert client.get("/identity/projects").status_code == 401


def test_shared_configuration_fails_closed_without_https(identity_database: Engine) -> None:
    with pytest.raises(ValueError):
        create_app(
            identity_engine=identity_database, mode="shared", public_origin="http://example.test"
        )
    with pytest.raises(ValueError):
        create_app(mode="shared", public_origin="https://example.test")
    with pytest.raises(ValueError, match="bootstrapped owner"):
        create_app(
            identity_engine=identity_database, mode="shared", public_origin="https://example.test"
        )


def test_shared_login_rate_limit_survives_app_restart(identity_database: Engine) -> None:
    service = IdentityService(identity_database)
    service.bootstrap_shared_owner("owner@example.test", "correct horse battery staple")
    for _ in range(5):
        assert (
            SessionService(identity_database).login(
                "owner@example.test", "wrong password", "192.0.2.10"
            )
            is None
        )
    assert (
        SessionService(identity_database).login(
            "owner@example.test", "correct horse battery staple", "192.0.2.10"
        )
        is None
    )
    assert SessionService(identity_database).login(
        "owner@example.test", "correct horse battery staple", "192.0.2.11"
    )


def test_shared_owner_invites_account_through_http(identity_database: Engine) -> None:
    service = IdentityService(identity_database)
    owner = service.personal_owner()
    service.bootstrap_shared_owner("owner@example.test", "correct horse battery staple")
    app = create_app(
        identity_engine=identity_database, mode="shared", public_origin="https://example.test"
    )
    with TestClient(app, base_url="https://example.test") as owner_client:
        response = owner_client.post(
            "/identity/login",
            headers={"Origin": "https://example.test"},
            json={"username": "owner@example.test", "password": "correct horse battery staple"},
        )
        csrf = response.json()["csrf_token"]
        invitation = owner_client.post(
            f"/projects/{owner.project_id}/invitations",
            headers={"Origin": "https://example.test", "X-CSRF-Token": csrf},
        )
        assert invitation.status_code == 200
        with TestClient(app, base_url="https://example.test") as invitee:
            registered = invitee.post(
                "/identity/accept-invitation",
                headers={"Origin": "https://example.test"},
                json={
                    "token": invitation.json()["token"],
                    "username": "member@example.test",
                    "password": "another long password",
                },
            )
            assert registered.status_code == 200
            assert service.can_access_project(registered.json()["actor_id"], owner.project_id)


def test_upgrade_preserves_existing_memberships_with_unknown_grant_provenance(
    identity_database: Engine,
) -> None:
    backend = Path(__file__).resolve().parents[2]
    env = os.environ | {
        "TESSERA_DATABASE_URL": identity_database.url.render_as_string(hide_password=False)
    }
    subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "154440a5419b"],
        cwd=backend,
        env=env,
        check=True,
    )
    service = IdentityService(identity_database)
    owner = service.personal_owner()
    member = str(uuid.uuid4())
    with identity_database.begin() as connection:
        connection.execute(
            text("INSERT INTO actors (id, kind, display_name) VALUES (:id, 'human', 'Member')"),
            {"id": member},
        )
        connection.execute(
            text(
                "INSERT INTO project_memberships (actor_id, project_id, role) "
                "VALUES (:actor, :project, 'reviewer')"
            ),
            {"actor": member, "project": owner.project_id},
        )
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=backend, env=env, check=True
    )
    grants = service.project_access_history(owner.actor_id, owner.project_id)
    assert len(grants) == 1
    assert grants[0].actor_id == member
    assert grants[0].granted_by is None
    assert grants[0].granted_at is None
    assert service.can_access_project(member, owner.project_id)


def test_configured_shared_server_accepts_direct_tls(
    identity_database: Engine, tmp_path: Path
) -> None:
    service = IdentityService(identity_database)
    service.bootstrap_shared_owner("owner@example.test", "correct horse battery staple")
    certificate, key = tmp_path / "cert.pem", tmp_path / "key.pem"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
            "-keyout",
            str(key),
            "-out",
            str(certificate),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    origin = f"https://localhost:{port}"
    env = os.environ | {
        "TESSERA_DATABASE_URL": identity_database.url.render_as_string(hide_password=False).replace(
            "postgresql+psycopg://", "postgresql://", 1
        ),
        "TESSERA_MODE": "shared",
        "TESSERA_PUBLIC_ORIGIN": origin,
    }
    backend = Path(__file__).resolve().parents[2]
    server = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "tessera_backend.api.app:create_configured_app",
            "--factory",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--no-proxy-headers",
            "--ssl-keyfile",
            str(key),
            "--ssl-certfile",
            str(certificate),
        ],
        cwd=backend,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        with httpx.Client(base_url=origin, verify=False, trust_env=False) as client:
            deadline = time.monotonic() + 10
            while True:
                try:
                    response = client.post(
                        "/identity/login",
                        headers={"Origin": origin},
                        json={
                            "username": "owner@example.test",
                            "password": "correct horse battery staple",
                        },
                    )
                    break
                except httpx.ConnectError:
                    if server.poll() is not None or time.monotonic() >= deadline:
                        raise
                    time.sleep(0.05)
            assert response.status_code == 200
            assert client.get("/identity/me").status_code == 200
    finally:
        server.terminate()
        server.wait(timeout=5)


@pytest.mark.skipif(
    os.environ.get("TESSERA_SHARED_BROWSER_TEST") != "1",
    reason="Set TESSERA_SHARED_BROWSER_TEST=1 to run the shared HTTPS browser smoke",
)
def test_shared_workbench_in_browser(identity_database: Engine, tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[3]
    frontend = root / "frontend"
    assert (frontend / "dist" / "index.html").is_file(), "Build the frontend first"
    service = IdentityService(identity_database)
    owner = service.personal_owner()
    service.bootstrap_shared_owner("owner@example.test", "test owner password")
    second = service.create_project(owner.actor_id, owner.workspace_id, "Second")
    private = service.create_project(owner.actor_id, owner.workspace_id, "Private")
    environment = str(uuid.uuid4())
    with Session(identity_database) as session, session.begin():
        session.add(Environment(id=environment, project_id=second, name="Test"))
        session.add(Environment(id=str(uuid.uuid4()), project_id=private, name="Secret"))
    for project in (owner.project_id, second):
        service.accept_invitation(
            service.invite(owner.actor_id, project),
            "reviewer@example.test",
            "test reviewer password",
        )

    certificate, key = tmp_path / "cert.pem", tmp_path / "key.pem"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
            "-keyout",
            str(key),
            "-out",
            str(certificate),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    origin = f"https://localhost:{port}"
    env = os.environ | {
        "TESSERA_DATABASE_URL": identity_database.url.render_as_string(hide_password=False).replace(
            "postgresql+psycopg://", "postgresql://", 1
        ),
        "TESSERA_MODE": "shared",
        "TESSERA_PUBLIC_ORIGIN": origin,
        "TESSERA_FRONTEND_DIST": str(frontend / "dist"),
        "TESSERA_E2E_URL": origin,
        "TESSERA_E2E_PRIVATE_PROJECT": private,
        "TESSERA_E2E_PROJECT": second,
        "TESSERA_E2E_ENVIRONMENT": environment,
    }
    server = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "tessera_backend.api.app:create_configured_app",
            "--factory",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--no-proxy-headers",
            "--ssl-keyfile",
            str(key),
            "--ssl-certfile",
            str(certificate),
        ],
        cwd=root / "backend",
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        with httpx.Client(base_url=origin, verify=False, trust_env=False) as client:
            deadline = time.monotonic() + 10
            while True:
                try:
                    assert client.get("/health/live").status_code == 200
                    break
                except httpx.ConnectError:
                    if server.poll() is not None or time.monotonic() >= deadline:
                        raise
                    time.sleep(0.05)
        subprocess.run(
            ["bun", "run", "playwright", "test", "--config", "e2e-shared/playwright.config.ts"],
            cwd=frontend,
            env=env,
            check=True,
            timeout=60,
        )
    finally:
        server.terminate()
        server.wait(timeout=5)


def test_concurrent_login_and_password_reset_leave_no_old_session(
    identity_database: Engine,
) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    identity = IdentityService(identity_database)
    sessions = SessionService(identity_database)
    username = "owner@example.test"
    old_password = "correct horse battery staple"
    identity.bootstrap_shared_owner(username, old_password)
    start = Barrier(2)

    def login() -> tuple[str, str] | None:
        start.wait(timeout=5)
        return sessions.login(username, old_password, "192.0.2.11")

    def reset() -> None:
        start.wait(timeout=5)
        sessions.reset_local_owner_password(username, "another correct password")

    with ThreadPoolExecutor(max_workers=2) as pool:
        login_result = pool.submit(login)
        reset_result = pool.submit(reset)
        result = login_result.result(timeout=15)
        reset_result.result(timeout=15)
    if result is not None:
        assert sessions.session_identity(result[0]) is None
    assert sessions.login(username, old_password, "192.0.2.12") is None
    assert sessions.login(username, "another correct password", "192.0.2.13") is not None


def test_concurrent_invitations_for_same_account_are_atomic(identity_database: Engine) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    identity = IdentityService(identity_database)
    owner = identity.personal_owner()
    invitations = [identity.invite(owner.actor_id, owner.project_id) for _ in range(2)]
    start = Barrier(2)

    def accept(token: str) -> str | None:
        start.wait(timeout=5)
        try:
            return identity.accept_invitation(token, "member@example.test", "another long password")
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(accept, token) for token in invitations]
        actors = [future.result(timeout=15) for future in futures]
    accepted = [actor for actor in actors if actor is not None]
    assert len(accepted) == 1
    assert identity.can_access_project(accepted[0], owner.project_id)
    assert [
        grant.actor_id
        for grant in identity.project_access_history(owner.actor_id, owner.project_id)
    ] == accepted


def test_explore_confirmation_requires_the_grant_session_and_scope(
    identity_database: Engine, tmp_path: Path
) -> None:
    service = IdentityService(identity_database)
    owner = service.personal_owner()
    service.bootstrap_shared_owner("owner", "correct horse battery staple")
    origin = "https://localhost:9443"
    app = create_app(
        identity_engine=identity_database,
        mode="shared",
        public_origin=origin,
        local_grants=tmp_path,
    )
    grant = "a" * 64
    attempt = hashlib.sha256(grant.encode()).hexdigest()
    (tmp_path / attempt).write_text(f"{owner.project_id}/{owner.environment_id}")
    confirmed = tmp_path / f"{attempt}.confirmed"
    with TestClient(app, base_url=origin, headers={"Origin": origin}) as client:
        login = client.post(
            "/identity/login", json={"username": "tessera-local", "password": grant}
        )
        assert login.status_code == 200
        assert not confirmed.exists()
        scope = {
            "project_id": owner.project_id,
            "environment_id": owner.environment_id,
            "attempt": attempt,
        }
        path = "/identity/explore"
        headers = {"X-CSRF-Token": login.json()["csrf_token"]}
        assert client.post(path, json=scope).status_code == 403
        for key in ("project_id", "environment_id", "attempt"):
            assert (
                client.post(
                    path, headers=headers, json=scope | {key: "b" * len(scope[key])}
                ).status_code
                == 403
            )
        assert not confirmed.exists()
        assert client.post(path, headers=headers, json=scope).status_code == 204
        assert confirmed.exists()
        assert client.post(path, headers=headers, json=scope).status_code == 403

"""Exercise a relocated runtime against disposable private storage.

Run with the bundled Python using -I -B. OpenSSL generates a temporary
test certificate for this check only. No system trust settings are changed.
"""

import hashlib
import http.client
import json
import os
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import quote


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_workbench(root, password):
    import uvicorn
    from tessera_backend.api.app import create_configured_app

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        origin = f"https://127.0.0.1:{port}"
        os.environ["TESSERA_PUBLIC_ORIGIN"] = origin
        server = uvicorn.Server(
            uvicorn.Config(
                create_configured_app(local_grants=root / "grants"),
                ssl_keyfile=str(root / "key"),
                ssl_certfile=str(root / "cert"),
                access_log=False,
                log_level="error",
            )
        )
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
        thread.start()
        context = ssl.create_default_context(cafile=str(root / "cert"))
        client = http.client.HTTPSConnection(
            "127.0.0.1", port, context=context, timeout=5
        )

        def request(path, status, body=None, headers=None):
            client.request("POST" if body else "GET", path, body, headers or {})
            response = client.getresponse()
            data = response.read()
            require(
                response.status == status,
                f"Unexpected status for {path}: {response.status}",
            )
            return response, data

        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            require(server.started, "Workbench failed to start")
            _, page = request("/", 200)
            require(b"/assets/" in page, "Missing compiled workbench")
            request("/identity/projects", 401)
            grants = root / "grants"
            grants.mkdir(exist_ok=True)
            secret = secrets.token_hex(32)
            grant = grants / hashlib.sha256(secret.encode()).hexdigest()
            grant.touch()
            body = json.dumps({"username": "tessera-local", "password": secret})
            headers = {"Content-Type": "application/json", "Origin": origin}
            request("/identity/login", 200, body, headers)
            request("/identity/login", 401, body, headers)
            grant.touch()
            old = time.time() - 91
            os.utime(grant, (old, old))
            request("/identity/login", 401, body, headers)
            body = json.dumps({"username": "owner", "password": password})
            headers = {"Content-Type": "application/json"}
            request("/identity/login", 403, body, headers)
            response, _ = request(
                "/identity/login", 200, body, {**headers, "Origin": origin}
            )
            cookie = response.getheader("Set-Cookie").split(";")[0]
            _, data = request("/identity/projects", 200, headers={"Cookie": cookie})
            return json.loads(data)
        finally:
            client.close()
            server.should_exit = True
            thread.join(5)


def smoke(bundle, root):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text
    from tessera_backend.domains.identity.service import IdentityService

    data = root / "data"
    socket_dir = root / "socket"
    socket_dir.mkdir(mode=0o700)
    binaries = bundle / "postgres/bin"
    subprocess.run(
        [
            binaries / "initdb",
            "-D",
            data,
            "-U",
            "tessera",
            "--locale=C",
            "--encoding=UTF8",
            "--auth-local=trust",
            "--auth-host=reject",
        ],
        check=True,
    )
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "ec",
            "-pkeyopt",
            "ec_paramgen_curve:prime256v1",
            "-nodes",
            "-days",
            "1",
            "-keyout",
            root / "key",
            "-out",
            root / "cert",
            "-subj",
            "/CN=localhost",
            "-addext",
            "subjectAltName=IP:127.0.0.1",
        ],
        check=True,
    )
    url = "postgresql://tessera@/postgres?host=" + quote(str(socket_dir), safe="")
    os.environ.update(
        TESSERA_DATABASE_URL=url,
        TESSERA_MODE="shared",
        TESSERA_FRONTEND_DIST=str(bundle / "workbench"),
    )
    password = secrets.token_urlsafe(32)
    projects = None
    for first in (True, False):
        control = [binaries / "pg_ctl", "-D", data, "-w"]
        options = (
            f"-k {socket_dir} -c listen_addresses='' -c unix_socket_permissions=0700"
        )
        subprocess.run(
            [*control, "-l", root / "database.log", "-o", options, "start"], check=True
        )
        try:
            if first:
                command.upgrade(Config(str(bundle / "alembic.ini")), "head")
            engine = create_engine(url.replace("postgresql:", "postgresql+psycopg:"))
            try:
                with engine.connect() as connection:
                    require(
                        connection.scalar(text("show listen_addresses")) == "",
                        "TCP enabled",
                    )
                    distance = connection.scalar(
                        text("select '[1,2]'::vector <-> '[1,2]'::vector")
                    )
                    require(distance == 0, "pgvector failed")
                if first:
                    IdentityService(engine).bootstrap_shared_owner("owner", password)
            finally:
                engine.dispose()
            current = check_workbench(root, password)
            require(
                current and (first or projects == current),
                "Projects were not preserved",
            )
            projects = current
        finally:
            subprocess.run([*control, "-m", "fast", "stop"], check=True)


if __name__ == "__main__":
    if not sys.dont_write_bytecode:
        raise SystemExit("Run bundled Python with -I -B to prevent runtime bytecode writes")
    bundle = Path(sys.executable).resolve().parents[2]
    sys.path.insert(0, str(bundle / "packages"))
    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir="/tmp") as directory:
        smoke(bundle, Path(directory).resolve())
    print(
        "PASS: private socket, migrations, pgvector, HTTPS, authentication and restart"
    )

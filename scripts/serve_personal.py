"""Run a single authenticated personal workbench from a verified runtime."""

import os
import secrets
import shlex
import socket
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

BUNDLE = Path(__file__).resolve().parent
sys.path.insert(0, str(BUNDLE / "packages"))

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from tessera_backend.api.app import create_configured_app
from tessera_backend.domains.identity.service import IdentityService


class Workbench(uvicorn.Server):
    async def on_tick(self, counter):
        if Path("stop.request").exists():
            return True
        return await super().on_tick(counter)


def serve(state, port):
    data = state / "data"
    windows = os.name == "nt"
    sockets = state / "socket"
    if not windows:
        sockets.mkdir(mode=0o700, exist_ok=True)
    pg = BUNDLE / "postgres/bin"
    if sys.platform == "linux":
        os.environ["LD_LIBRARY_PATH"] = str(pg.parent / "lib")
    control = [pg / "pg_ctl", "-D", data, "-w"]
    options = f"-k {shlex.quote(str(sockets))} -c listen_addresses='' -c unix_socket_permissions=0700"
    password = sys.stdin.readline().rstrip("\n")
    if windows:
        # Windows PostgreSQL requires TCP. Use a private random password
        # and SCRAM on an ephemeral IPv4 loopback port.
        credential = state / "database.key"
        if not data.exists() and password and not credential.exists():
            with credential.open("x") as output:
                output.write(secrets.token_hex(32))
        with socket.socket() as reserve:
            reserve.bind(("127.0.0.1", 0))
            database_port = reserve.getsockname()[1]
        options = f"-h 127.0.0.1 -p {database_port}"
        host_auth = ["--auth-host=scram-sha-256", f"--pwfile={credential}"]
    else:
        host_auth = ["--auth-host=reject"]
    if not windows and len(os.fsencode(sockets)) > 80:
        raise RuntimeError(
            "Installation path is too long for the private database socket"
        )
    (state / "stop.request").unlink(missing_ok=True)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", port))
        if not data.exists() and password:
            staged = state / "initializing"
            subprocess.run(
                [
                    pg / "initdb",
                    "-D",
                    staged,
                    "-U",
                    "tessera",
                    "--locale=C",
                    "--encoding=UTF8",
                    "--auth-local=trust",
                    *host_auth,
                ],
                check=True,
            )
            staged.rename(data)
        if not (data / "PG_VERSION").is_file():
            raise RuntimeError("Missing database")
        if (data / "postmaster.pid").exists():
            status = subprocess.run(
                [*control, "status"], check=False, stdout=subprocess.DEVNULL
            )
            if status.returncode == 0:
                subprocess.run([*control, "-m", "fast", "stop"], check=True)
        subprocess.run(
            [*control, "-l", state / "postgres.log", "-o", options, "start"], check=True
        )
        try:
            url = "postgresql://tessera@/postgres?host=" + quote(str(sockets), safe="")
            if windows:
                secret = credential.read_text()
                url = (
                    f"postgresql://tessera:{secret}@127.0.0.1:{database_port}/postgres"
                )
            os.environ.update(
                TESSERA_DATABASE_URL=url,
                TESSERA_MODE="shared",
                TESSERA_PUBLIC_ORIGIN=f"https://localhost:{port}",
                TESSERA_FRONTEND_DIST=str(BUNDLE / "workbench"),
            )
            command.upgrade(Config(str(BUNDLE / "alembic.ini")), "head")
            engine = create_engine(url.replace("postgresql:", "postgresql+psycopg:"))
            try:
                identity = IdentityService(engine)
                if not identity.has_shared_owner():
                    identity.bootstrap_shared_owner("owner", password)
            finally:
                engine.dispose()
            config = uvicorn.Config(
                create_configured_app(local_grants=state / "grants"),
                ssl_keyfile=str(state / "server.key"),
                ssl_certfile=str(state / "local-ca.crt"),
                access_log=False,
                log_level="error",
            )
            Workbench(config).run(sockets=[listener])
        finally:
            subprocess.run([*control, "-m", "fast", "stop"], check=True)


if __name__ == "__main__":
    os.umask(0o077)
    state = Path.cwd()
    with (state / "running.lock").open("a") as lock:
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        serve(state, int(sys.argv[1]))

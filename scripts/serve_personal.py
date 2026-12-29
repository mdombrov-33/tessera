"""Run a single authenticated personal workbench from a verified runtime."""

import fcntl
import os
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
    sockets = state / "socket"
    sockets.mkdir(mode=0o700, exist_ok=True)
    pg = BUNDLE / "postgres/bin"
    control = [pg / "pg_ctl", "-D", data, "-w"]
    options = f"-k {shlex.quote(str(sockets))} -c listen_addresses='' -c unix_socket_permissions=0700"
    password = sys.stdin.readline().rstrip("\n")
    if len(os.fsencode(sockets)) > 80:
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
                    "--auth-host=reject",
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
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        serve(state, int(sys.argv[1]))

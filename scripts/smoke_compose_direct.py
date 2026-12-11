"""Verify a fresh authenticated installation using Compose without the Tessera CLI."""

import argparse
import http.cookiejar
import json
import os
import secrets
import shutil
import socket
import ssl
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


def smoke(image: str, platform: str | None) -> None:
    image_id = subprocess.check_output(
        ["docker", "image", "inspect", image, "--format", "{{.Id}}"], text=True
    ).strip()
    if len(image_id) != 71 or not image_id.startswith("sha256:"):
        raise RuntimeError("Could not resolve a single local application image ID")

    templates = Path(__file__).resolve().parents[1] / "cli/internal/installation"
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("TESSERA_", "COMPOSE_"))
    }
    owner_password = secrets.token_hex(16)

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    origin = f"https://localhost:{port}"

    with tempfile.TemporaryDirectory(prefix="tessera-compose-direct-") as temporary:
        directory = Path(temporary)
        project = "tessera-direct-" + secrets.token_hex(8)
        shutil.copyfile(templates / "Caddyfile", directory / "Caddyfile")
        manifest = (templates / "compose.yaml").read_text()
        image_line = f'image: "{image_id}"'
        if platform:
            image_line += f'\n    platform: "{platform}"'
        (directory / "compose.yaml").write_text(
            manifest.replace("image: tessera:local", image_line)
        )
        password = secrets.token_hex(32)
        settings = directory / ".env"
        settings.write_text(
            f"TESSERA_POSTGRES_PASSWORD={password}\n"
            f"TESSERA_DATABASE_URL=postgresql://tessera:{password}@postgres:5432/tessera\n"
            f"TESSERA_HTTPS_PORT={port}\n"
        )
        settings.chmod(0o600)
        base = ["docker", "compose", "-p", project, "--profile", "local-authenticated"]

        def compose(*args: str, input_text: str | None = None) -> str:
            result = subprocess.run(
                base + list(args),
                input=input_text,
                cwd=directory,
                env=env,
                text=True,
                capture_output=True,
                check=False,
                timeout=120,
            )
            if result.returncode != 0:
                raise RuntimeError(
                    f"Disposable Compose command {args[0]} failed ({result.returncode})"
                )
            return result.stdout

        def wait_for_https(opener: urllib.request.OpenerDirector) -> None:
            for attempt in range(30):
                try:
                    with opener.open(origin + "/health/live", timeout=2) as response:
                        if response.status == 200:
                            return
                except (OSError, urllib.error.URLError):
                    if attempt == 29:
                        raise
                time.sleep(1)
            raise RuntimeError("The disposable workbench did not become ready")

        try:
            compose("up", "-d", "--wait", "postgres")
            compose("run", "--rm", "--no-deps", "-T", "migrate")
            compose(
                "run",
                "--rm",
                "--no-deps",
                "-T",
                "bootstrap-owner",
                input_text=f"owner\n{owner_password}\n{owner_password}\n",
            )
            compose("up", "-d", "proxy")
            if platform:
                machine = compose(
                    "exec",
                    "-T",
                    "local-authenticated",
                    "python",
                    "-c",
                    "import platform; print(platform.machine())",
                ).strip()
                expected_machine = {"linux/amd64": "x86_64", "linux/arm64": "aarch64"}[
                    platform
                ]
                if machine != expected_machine:
                    raise RuntimeError(
                        f"Expected application platform {platform}, got {machine}"
                    )
            for attempt in range(30):
                try:
                    ca = compose(
                        "exec",
                        "-T",
                        "proxy",
                        "cat",
                        "/data/caddy/pki/authorities/local/root.crt",
                    )
                    break
                except RuntimeError:
                    if attempt == 29:
                        raise
                    time.sleep(1)

            opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({}),
                urllib.request.HTTPSHandler(
                    context=ssl.create_default_context(cadata=ca)
                ),
                urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
            )
            wait_for_https(opener)
            login = urllib.request.Request(
                origin + "/identity/login",
                data=json.dumps(
                    {"username": "owner", "password": owner_password}
                ).encode(),
                headers={"Content-Type": "application/json", "Origin": origin},
            )
            with opener.open(login, timeout=3) as response:
                assert response.status == 200
            with opener.open(origin + "/identity/me", timeout=3) as response:
                original_identity = json.load(response)
            with opener.open(origin, timeout=3) as response:
                assert b"Tessera Workbench" in response.read()

            compose("down")
            compose("up", "-d", "--wait", "postgres")
            compose("run", "--rm", "--no-deps", "-T", "migrate")
            compose("up", "-d", "proxy")
            wait_for_https(opener)
            with opener.open(origin + "/identity/me", timeout=3) as response:
                assert json.load(response) == original_identity
        finally:
            compose("down", "--volumes", "--remove-orphans")

    print(f"Clean direct Compose install and restart passed using {image_id}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--image", default="tessera:local", help="locally available image"
    )
    parser.add_argument(
        "--platform",
        choices=("linux/amd64", "linux/arm64"),
        help="application image platform to exercise",
    )
    args = parser.parse_args()
    smoke(args.image, args.platform)

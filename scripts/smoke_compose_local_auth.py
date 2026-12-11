import hashlib
import http.cookiejar
import json
import os
import socket
import ssl
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

cli_binary = os.environ.get("TESSERA_SMOKE_CLI")
cli = [cli_binary] if cli_binary else ["go", "run", "."]

with socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
origin = f"https://localhost:{port}"
with tempfile.TemporaryDirectory(
    prefix="tessera-tls-",
) as tmp:
    Path(tmp).chmod(0o700)
    install_dir = Path(tmp) / "installation"
    ca = install_dir / "local-ca.crt"
    project = (
        "tessera-"
        + hashlib.sha256(str(install_dir.resolve()).encode()).hexdigest()[:16]
    )
    base = [
        "docker",
        "compose",
        "-p",
        project,
        "-f",
        str(install_dir / "compose.yaml"),
        "--profile",
        "local-authenticated",
    ]
    init_command = cli + [
        "init",
        "--yes",
        "--dir",
        str(Path(tmp) / "workspace"),
        "--installation-dir",
        str(install_dir),
        "--port",
        str(port),
    ]
    try:
        subprocess.run(
            init_command,
            cwd="cli",
            env=os.environ | {"TESSERA_OWNER_PASSWORD": "temporary test password"},
            check=True,
            capture_output=True,
        )
    except subprocess.CalledProcessError as error:
        print(error.stderr.decode())
        if (install_dir / ".env").exists():
            subprocess.run(base + ["logs", "proxy", "local-authenticated"], check=False)
            subprocess.run(
                base
                + [
                    "down",
                    "--volumes",
                    "--remove-orphans",
                ],
                capture_output=True,
                check=True,
            )
        raise
    env = os.environ
    # Verify the issued chain with only this installation's pinned CA.
    context = ssl.create_default_context(cafile=str(ca))
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=context),
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
    )

    def request(path, *, data=None, headers=None):
        req = urllib.request.Request(origin + path, data=data, headers=headers or {})
        try:
            with opener.open(req, timeout=3) as response:
                return response.status, response.read(), response.headers
        except urllib.error.HTTPError as error:
            return error.code, error.read(), error.headers

    def inspect_cli(command, expected_exit=0):
        result = subprocess.run(
            cli + [command, "--installation-dir", str(install_dir), "--json"],
            cwd="cli",
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == expected_exit, result.stderr
        return json.loads(result.stdout)

    try:
        original_cert = ca.read_bytes()
        expected_image = os.environ.get("TESSERA_SMOKE_IMAGE")
        if not expected_image:
            expected_image = subprocess.check_output(
                ["docker", "image", "inspect", "tessera:local", "--format", "{{.Id}}"],
                text=True,
            ).strip()
        manifest = json.loads((install_dir / "installation.json").read_text())
        assert manifest["image"] == expected_image
        assert inspect_cli("status")["state"] == "ready"
        assert inspect_cli("doctor")["passed"]
        compose_file = install_dir / "compose.yaml"
        original_compose = compose_file.read_bytes()
        assert original_compose.count(f"image: {expected_image}".encode()) == 4
        try:
            compose_file.write_bytes(b"services: [test-secret-not-for-output\n")
            invalid_status = inspect_cli("status", expected_exit=1)
            invalid_doctor = inspect_cli("doctor", expected_exit=1)
            assert invalid_status["state"] == "invalid"
            assert not invalid_doctor["passed"]
            assert "test-secret-not-for-output" not in json.dumps(invalid_status)
            assert "test-secret-not-for-output" not in json.dumps(invalid_doctor)
        finally:
            compose_file.write_bytes(original_compose)
        wrong_password = subprocess.run(
            init_command,
            cwd="cli",
            env=os.environ | {"TESSERA_OWNER_PASSWORD": "incorrect test password"},
            capture_output=True,
            check=False,
        )
        assert wrong_password.returncode != 0, (
            "resume accepted incorrect owner password"
        )
        subprocess.run(
            base + ["stop", "proxy", "local-authenticated"],
            env=env,
            capture_output=True,
            check=True,
        )
        assert inspect_cli("status", expected_exit=1)["state"] == "stopped"
        with socket.socket() as occupied_port:
            occupied_port.bind(("127.0.0.1", port))
            occupied_port.listen()
            checks = inspect_cli("doctor", expected_exit=1)["checks"]
            assert any(
                check["name"] == "https_port" and check["result"] == "fail"
                for check in checks
            )
        up_command = cli + ["up", "--installation-dir", str(install_dir)]
        try:
            migration_command = b'command: ["alembic", "upgrade", "head"]'
            assert migration_command in original_compose
            compose_file.write_bytes(
                original_compose.replace(migration_command, b'command: ["false"]', 1)
            )
            failed_up = subprocess.run(
                up_command, cwd="cli", capture_output=True, text=True, check=False
            )
            assert failed_up.returncode != 0 and "database migration" in failed_up.stderr
            assert inspect_cli("status", expected_exit=1)["state"] == "stopped"
        finally:
            compose_file.write_bytes(original_compose)
        for _ in range(2):
            startup = subprocess.run(
                up_command, cwd="cli", capture_output=True, text=True, check=True
            )
            assert "Workbench is ready" in startup.stdout and origin in startup.stdout
        assert ca.read_bytes() == original_cert
        assert inspect_cli("status")["state"] == "ready"
        print(
            "Verified CLI readiness, stopped services, invalid configuration, and a conflicting port."
        )
        print("Repeated up preserved the installed CA and stopped on a failed migration.")
        subprocess.run(
            init_command,
            cwd="cli",
            env=os.environ | {"TESSERA_OWNER_PASSWORD": "temporary test password"},
            capture_output=True,
            check=True,
        )
        assert ca.read_bytes() == original_cert
        print("Repeated init preserved installation files and rejected a wrong owner password.")
        subprocess.run(
            base + ["stop"], env=env, capture_output=True, check=True
        )
        assert inspect_cli("status", expected_exit=1)["state"] == "stopped"
        for args in (
            ["up", "-d", "--wait", "postgres"],
            ["run", "--rm", "--no-deps", "-T", "migrate"],
            ["up", "-d", "proxy"],
        ):
            subprocess.run(base + args, env=env, capture_output=True, check=True)
        for attempt in range(30):
            try:
                status, _, _ = request("/identity/me")
            except (OSError, urllib.error.URLError):
                if attempt == 29:
                    raise
            else:
                if status == 401:
                    break
                if status not in (502, 503, 504) or attempt == 29:
                    raise AssertionError(f"Unexpected identity status: {status}")
            time.sleep(1)
        assert status == 401, status
        assert inspect_cli("status")["state"] == "ready"
        print("Direct Compose stop and start reused the same installation.")
        assert request("/", headers={"Host": "attacker.example"})[0] >= 400
        assert (
            request(
                "/identity/login",
                data=b"{}",
                headers={
                    "Origin": "https://attacker.example",
                    "Content-Type": "application/json",
                },
            )[0]
            == 403
        )
        code, data, headers = request(
            "/identity/login",
            data=json.dumps(
                {"username": "owner", "password": "temporary test password"}
            ).encode(),
            headers={"Origin": origin, "Content-Type": "application/json"},
        )
        assert code == 200, (code, data)
        assert "Secure" in headers["Set-Cookie"] and "HttpOnly" in headers["Set-Cookie"]
        assert request("/identity/me")[0] == 200
        assert (
            request("/identity/logout", data=b"", headers={"Origin": origin})[0] == 403
        )
        assert (
            request(
                "/identity/logout",
                data=b"",
                headers={
                    "Origin": origin,
                    "X-CSRF-Token": json.loads(data)["csrf_token"],
                },
            )[0]
            == 200
        )
        assert request("/identity/me")[0] == 401
        subprocess.run(
            base + ["up", "-d", "--force-recreate", "proxy"],
            env=env,
            capture_output=True,
            check=True,
        )
        proxy_root = subprocess.check_output(
            base
            + [
                "exec",
                "-T",
                "proxy",
                "cat",
                "/data/caddy/pki/authorities/local/root.crt",
            ],
            env=env,
        )
        assert proxy_root == original_cert
        for attempt in range(30):
            try:
                assert request("/identity/me")[0] == 401
                break
            except (OSError, urllib.error.URLError, AssertionError):
                if attempt == 29:
                    raise
                time.sleep(1)
        for service, forbidden_paths in (
            ("local-authenticated", ("/data/caddy",)),
            ("proxy", ("/var/run/docker.sock",)),
        ):
            for path in forbidden_paths:
                subprocess.run(
                    base + ["exec", "-T", service, "test", "!", "-e", path],
                    env=env,
                    check=True,
                )
        app_id = subprocess.check_output(
            base + ["ps", "-q", "local-authenticated"], text=True
        ).strip()
        bindings = subprocess.check_output(
            [
                "docker",
                "inspect",
                "--format",
                "{{json .HostConfig.PortBindings}}",
                app_id,
            ],
            text=True,
        )
        assert not json.loads(bindings)
        print(
            "Verified HTTPS, cookie flags, Origin and CSRF defenses, and CA persistence after direct Compose recreation."
        )
        browser_test = """const { chromium } = require('@playwright/test');
(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    const page = await browser.newPage({ ignoreHTTPSErrors: true });
    await page.goto(process.env.TEST_ORIGIN);
    await page.getByRole('heading', { name: 'Sign in to your workspace' }).waitFor();
    await page.getByLabel('Username').fill('owner');
    await page.getByLabel('Password').fill('temporary test password');
    await page.getByRole('button', { name: 'Sign in', exact: true }).click();
    await page.getByRole('heading', { name: 'A place to begin' }).waitFor({ timeout: 15000 });
    await page.reload();
    await page.getByRole('heading', { name: 'A place to begin' }).waitFor();
    await page.getByRole('button', { name: 'Sign out' }).click();
    await page.getByRole('heading', { name: 'Sign in to your workspace' }).waitFor();
    console.log('Browser sign-in, workbench, reload and sign-out passed.');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exit(1); });"""
        subprocess.run(
            ["node", "-e", browser_test],
            cwd="frontend",
            env=env | {"TEST_ORIGIN": origin},
            check=True,
        )
        new_password = "replacement owner password"
        subprocess.run(
            base
            + [
                "run",
                "--rm",
                "--no-deps",
                "-T",
                "bootstrap-owner",
                "python",
                "-m",
                "tessera_backend.domains.identity.bootstrap",
                "--reset-password",
            ],
            input=f"owner\n{new_password}\n{new_password}\n",
            text=True,
            capture_output=True,
            check=True,
        )
        for attempted, expected in (
            ("temporary test password", 401),
            (new_password, 200),
        ):
            assert (
                request(
                    "/identity/login",
                    data=json.dumps(
                        {"username": "owner", "password": attempted}
                    ).encode(),
                    headers={"Origin": origin, "Content-Type": "application/json"},
                )[0]
                == expected
            )
        print("Local password recovery replaced the existing owner's login.")
        print(
            "Chrome bypassed trust in this disposable browser test. No user trust store was changed."
        )
    finally:
        subprocess.run(
            base
            + [
                "down",
                "--volumes",
                "--remove-orphans",
            ],
            env=env,
            capture_output=True,
            check=True,
        )

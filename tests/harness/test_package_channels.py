"""Resolve the packaged CLI through real npm clients against an isolated registry."""

import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
VERSION = "0.1.0-alpha.3"
PREFIX = f"tessera_{VERSION}"


@unittest.skipUnless(
    os.name == "posix" and shutil.which("npm") and shutil.which("npx"),
    "requires npm, npx and POSIX fixture executables",
)
class PackageChannels(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.app = self.home / "example app"
        self.app.mkdir()
        self.output = self.home / "channels"
        self.build = [
            sys.executable,
            ROOT / "scripts/package_channels.py",
            f"v{VERSION}",
            self.home,
            self.output,
        ]
        checksums = []
        for target in (
            "darwin_arm64",
            "darwin_amd64",
            "linux_arm64",
            "linux_amd64",
            "windows_amd64.exe",
        ):
            launcher = self.home / f"{PREFIX}_{target}"
            launcher.write_text(
                f'#!/bin/sh\necho "{target}"\npwd\nprintf "%s\\n" "$@"\n'
                'read -r reply\necho "$reply"\nexit 19\n'
            )
            checksums.append(
                f"{hashlib.sha256(launcher.read_bytes()).hexdigest()}  {launcher.name}\n"
            )
        (self.home / f"{PREFIX}_checksums.txt").write_text("".join(checksums))

    def registry(self):
        responses = {}

        class Registry(BaseHTTPRequestHandler):
            def do_GET(self):
                data = responses.get(unquote(self.path))
                if data is None:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header(
                    "Content-Type",
                    "application/octet-stream"
                    if self.path.endswith(".tgz")
                    else "application/json",
                )
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Registry)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}"
        env = {
            "PATH": os.environ["PATH"],
            "HOME": str(self.home),
            "npm_config_registry": url,
            "npm_config_prefix": str(self.home / "global"),
            "npm_config_audit": "false",
            "npm_config_fetch_retries": "0",
            "npm_config_yes": "true",
        }
        for package in (self.output / "npm").iterdir():
            manifest = json.loads((package / "package.json").read_text())
            name = manifest["name"]
            archive = subprocess.check_output(
                ["npm", "pack", "--silent", package], cwd=self.home, env=env, text=True
            ).strip()
            data = (self.home / archive).read_bytes()
            responses["/" + archive] = data
            integrity = base64.b64encode(hashlib.sha512(data).digest()).decode()
            manifest["dist"] = {
                "tarball": f"{url}/{archive}",
                "integrity": "sha512-" + integrity,
            }
            responses["/" + name] = json.dumps(
                {
                    "name": name,
                    "dist-tags": {"alpha": VERSION},
                    "versions": {manifest["version"]: manifest},
                }
            ).encode()
        return env

    def test_npx_and_global_install_forward_the_session(self):
        subprocess.run(self.build, check=True)
        env = self.registry()
        target = subprocess.check_output(
            [
                "node",
                "-p",
                "process.platform+'_'+(process.arch==='x64'?'amd64':process.arch)",
            ],
            text=True,
        ).strip()
        cli = self.home / "global/bin/tessera"

        def check_session(*command):
            result = subprocess.run(
                [*command, "init", "a b", "$HOME"],
                check=False,
                env=env,
                cwd=self.app,
                capture_output=True,
                input="yes\n",
                text=True,
                timeout=30,
            )
            self.assertEqual(result.returncode, 19, result.stderr)
            self.assertEqual(
                result.stdout.splitlines(),
                [target, str(self.app), "init", "a b", "$HOME", "yes"],
            )

        check_session("npx", "@tessera/cli@alpha")
        self.assertEqual(list(self.app.iterdir()), [])
        self.assertFalse(cli.exists())
        subprocess.run(
            ["npm", "install", "-g", "@tessera/cli@alpha"],
            env=env,
            cwd=self.app,
            check=True,
            timeout=30,
        )
        check_session(cli)

    def test_corrupt_launcher_blocks_all_channels(self):
        (self.home / f"{PREFIX}_windows_amd64.exe").write_bytes(b"corrupted")
        result = subprocess.run(self.build, check=False, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("windows_amd64.exe", result.stderr)
        self.assertFalse(self.output.exists())

    def test_homebrew_formula_pins_the_release(self):
        subprocess.run(self.build, check=True)
        formula = self.output / "tessera.rb"
        if shutil.which("ruby"):
            subprocess.run(["ruby", "-c", formula], check=True)
        contents = formula.read_text()
        for target in ("darwin_arm64", "darwin_amd64", "linux_arm64", "linux_amd64"):
            asset = self.home / f"{PREFIX}_{target}"
            self.assertIn(f"/releases/download/v{VERSION}/{asset.name}", contents)
            self.assertIn(hashlib.sha256(asset.read_bytes()).hexdigest(), contents)
        self.assertNotIn("windows", contents)

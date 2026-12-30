"""Check the public verifier at its command boundary with disposable registry responses."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(os.name == "posix", "uses POSIX fixture commands")
class Verification(unittest.TestCase):
    def test_npx_refuses_replaced_platform_package_before_execution(self):
        self.refuses("npx", "Registry integrity mismatch for @tessera/cli-linux-x64")

    def test_brew_refuses_unrelated_core_formula(self):
        self.refuses("brew", "Unexpected Homebrew formula")

    def test_github_refuses_corrupt_launcher(self):
        self.refuses("github", "Invalid release checksum for tessera_1.0.0_linux_amd64")

    def test_go_refuses_another_default_version(self):
        self.refuses("go", "Unexpected Go module", tag="v0.1.0-alpha.2.go.1")

    def test_go_refuses_wrong_runtime_after_install(self):
        tag = "v0.1.0-alpha.2.go.1"
        self.refuses(
            "go",
            "tessera launcher v0.1.0-alpha.2.go.1 (runtime v0.1.0-alpha.2)",
            tag=tag,
            go=f"""case "$1" in
            list) echo '{{"Path":"github.com/mdombrov-33/tessera","Version":"{tag}"}}';;
            install)
                test "$2" = 'github.com/mdombrov-33/tessera@latest' || exit 1
                mkdir -p "$GOBIN"
                echo '#!/bin/sh
echo "tessera launcher {tag} (runtime v0.1.0-alpha.3)"' > "$GOBIN/tessera"
                chmod +x "$GOBIN/tessera";;
            version) echo 'mod github.com/mdombrov-33/tessera {tag}' ;;
            *) exit 1;; esac""",
        )

    def refuses(self, channel, reason, tag="v1.0.0", go=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            revision = "a" * 40
            (root / "provenance.json").write_text(
                json.dumps({"version": tag, "revision": revision})
            )
            (root / "npm-integrity.json").write_text(
                json.dumps(
                    {
                        "@tessera/cli": "sha512-wrapper",
                        "@tessera/cli-linux-x64": "sha512-original",
                    }
                )
            )
            (root / "tessera_1.0.0_checksums.txt").write_text(
                "".join(
                    f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n"
                    for p in root.glob("*.json")
                )
            )
            (root / "tessera_1.0.0_linux_amd64").write_text("corrupt")
            with (root / "tessera_1.0.0_checksums.txt").open("a") as checksums:
                print("0" * 64, "tessera_1.0.0_linux_amd64", sep="  ", file=checksums)
            for name, body in {
                "git": f'echo "{revision} refs/tags/{tag}"',
                "go": go
                or """if [ "$1" = list ]; then
                    echo '{"Path":"github.com/mdombrov-33/tessera","Version":"v0.8.0"}'
                else touch "$FIXTURES/executed"; fi""",
                "curl": 'cat "$FIXTURES/${url##*/}"',
                "npm": """case "$2" in
                @tessera/cli) echo '{"version":"1.0.0","dist.integrity":"sha512-wrapper"}';;
                @tessera/cli-linux-x64@1.0.0) echo '{"version":"1.0.0","dist.integrity":"sha512-other"}';;
                *) exit 1;; esac""",
                "brew": """if [ "$1" = info ]; then
                    echo '{"formulae":[{"tap":"homebrew/core","homepage":"https://example.com","versions":{"stable":"1.0.0"}}]}'
                else touch "$FIXTURES/executed"; fi""",
                "npx": 'touch "$FIXTURES/executed"',
            }.items():
                tool = root / name
                tool.write_text("#!/bin/sh\nfor url do :; done\n" + body + "\n")
                tool.chmod(0o755)
            result = subprocess.run(
                [
                    sys.executable,
                    Path(__file__).with_name("verify_distribution.py"),
                    channel,
                    tag,
                    revision,
                    "linux_amd64",
                ],
                check=False,
                env=os.environ
                | {
                    "FIXTURES": directory,
                    "GOBIN": str(root / "bin"),
                    "PATH": directory + os.pathsep + os.environ["PATH"],
                },
                cwd=root,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(reason, result.stderr)
            self.assertFalse((root / "executed").exists())

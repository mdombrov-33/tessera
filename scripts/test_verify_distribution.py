"""Check the public verifier at its command boundary with isolated Go and Git fixtures."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class RuntimePins(unittest.TestCase):
    def test_go_release_uses_launcher_runtime(self):
        from scripts.verify_distribution import RUNTIME

        root = Path(__file__).resolve().parents[1]
        self.assertIn(
            f'const runtimeVersion = "{RUNTIME}"',
            (root / "internal/launcher/release.go").read_text(),
        )
        escaped = RUNTIME.replace(".", r"\.")
        self.assertIn(
            f're.fullmatch(r"{escaped}\\.go\\.[1-9][0-9]*"',
            (root / "Makefile").read_text(),
        )
        self.assertIn(
            f'tags: ["{RUNTIME}.go.[1-9]*"]',
            (root / ".github/workflows/verify-distribution.yml").read_text(),
        )


@unittest.skipUnless(os.name == "posix", "uses POSIX fixture commands")
class Verification(unittest.TestCase):
    def test_corrupt_candidate_is_never_executed(self):
        with tempfile.TemporaryDirectory() as directory:
            assets = Path(directory)
            marker = assets / "executed"
            binary = assets / "tessera_0.1.0-alpha.2_linux_amd64_standalone"
            binary.write_text(f'#!/bin/sh\ntouch "{marker}"\n')
            binary.chmod(0o755)
            (assets / "tessera_0.1.0-alpha.2_checksums.txt").write_text(
                "0" * 64 + f"  {binary.name}\n"
            )
            result = subprocess.run(
                [
                    sys.executable,
                    Path(__file__).with_name("smoke_personal_package.py"),
                    assets,
                ],
                check=False,
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Invalid standalone checksum", result.stderr)
            self.assertFalse(marker.exists())

    def test_go_refuses_another_default_version(self):
        self.refuses("Unexpected Go module", tag="v0.1.0-alpha.2.go.12")

    def test_go_refuses_wrong_runtime_after_install(self):
        tag = "v0.1.0-alpha.2.go.1"
        self.refuses(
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

    def test_go_checks_help_with_install_directory_on_path(self):
        tag = "v0.1.0-alpha.2.go.1"
        self.refuses(
            "Missing offline onboarding help",
            tag=tag,
            go=f"""case "$1" in
            list) echo '{{"Path":"github.com/mdombrov-33/tessera","Version":"{tag}"}}';;
            install)
                mkdir -p "$GOBIN"
                echo '#!/bin/sh
test "$(command -v tessera)" = "$0" || exit 2
case "$1" in
    --version) echo "tessera launcher {tag} (runtime v0.1.0-alpha.2)";;
    --help) echo "missing usage";;
    *) exit 1;;
esac' > "$GOBIN/tessera"
                chmod +x "$GOBIN/tessera";;
            version) echo 'mod github.com/mdombrov-33/tessera {tag}' ;;
            *) exit 1;; esac""",
        )

    def refuses(self, reason, tag, go=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            revision = "a" * 40
            for name, body in {
                "git": f'echo "{revision} refs/tags/{tag}"',
                "go": go
                or """if [ "$1" = list ]; then
                    echo '{"Path":"github.com/mdombrov-33/tessera","Version":"v0.8.0"}'
                else touch "$FIXTURES/executed"; fi""",
            }.items():
                if name == "go":
                    body = (
                        'if [ "$1" = env ]; then echo linux; echo amd64; exit; fi\n'
                        + body
                    )
                tool = root / name
                tool.write_text("#!/bin/sh\n" + body + "\n")
                tool.chmod(0o755)
            result = subprocess.run(
                [
                    sys.executable,
                    Path(__file__).with_name("verify_distribution.py"),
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

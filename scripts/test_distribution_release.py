"""Exercise the release commands against disposable artifacts and registries."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parent
VERSION = "v0.1.0-alpha.3"
PREFIX = "tessera_0.1.0-alpha.3_"
CHECKSUMS = PREFIX + "checksums.txt"


class DistributionRelease(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.assets = self.root / "release"
        self.candidate(self.assets, ["compose.tar.gz"])
        for target in (
            "darwin-arm64",
            "darwin-amd64",
            "linux-arm64",
            "linux-amd64",
            "windows-amd64",
        ):
            stem = PREFIX + target.replace("-", "_")
            exe = ".exe" if target.startswith("windows") else ""
            installer = {"darwin": ".pkg", "linux": ".deb", "windows": ".msi"}[
                target.split("-")[0]
            ]
            self.candidate(
                self.root / "personal" / ("tessera-" + target),
                [
                    stem + exe,
                    stem + "_standalone" + exe,
                    stem + installer,
                    "install.ps1" if exe else "install.sh",
                ],
            )

    def candidate(self, directory, names):
        directory.mkdir(parents=True)
        with (directory / CHECKSUMS).open("w") as manifest:
            for name in names:
                data = name.encode()
                (directory / name).write_bytes(data)
                print(hashlib.sha256(data).hexdigest(), name, sep="  ", file=manifest)

    def assemble(self):
        return subprocess.run(
            [
                sys.executable,
                SCRIPTS / "assemble_release.py",
                VERSION,
                "a" * 40,
                "123",
                "release",
                "personal",
            ],
            cwd=self.root,
            text=True,
            capture_output=True,
        )

    def test_dry_run_binds_all_assets_to_one_revision(self):
        result = self.assemble()
        self.assertEqual(result.returncode, 0, result.stderr)
        provenance = json.loads((self.assets / "provenance.json").read_text())
        self.assertEqual(provenance["revision"], "a" * 40)
        self.assertEqual(provenance["candidate_run"], "123")
        self.assertEqual(provenance["version"], VERSION)
        self.assertEqual(len((self.assets / CHECKSUMS).read_text().splitlines()), 19)
        subprocess.run(
            ["shasum", "-a", "256", "-c", CHECKSUMS],
            cwd=self.assets,
            check=True,
            capture_output=True,
        )

    def test_corrupt_installer_stops_before_staging(self):
        next(self.root.rglob("*.msi")).write_bytes(b"corrupted")
        self.assertIn("Checksum mismatch", self.assemble().stderr)
        self.assertEqual(len(list(self.assets.iterdir())), 2)

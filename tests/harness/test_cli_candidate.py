"""Exercise candidate verification through its command-line interface."""

import hashlib
import io
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMAGE = "registry.example/tessera@sha256:" + "a" * 64
VERSION = "0.1.0-candidate"


class CandidateVerificationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        for os in ("darwin", "linux", "windows"):
            for arch in ("amd64", "arm64"):
                extension = "zip" if os == "windows" else "tar.gz"
                path = self.directory / f"tessera_{VERSION}_{os}_{arch}.{extension}"
                contents = b"executable containing " + IMAGE.encode()
                if extension == "zip":
                    with zipfile.ZipFile(path, "w") as archive:
                        archive.writestr("tessera.exe", contents)
                else:
                    with tarfile.open(path, "w:gz") as archive:
                        info = tarfile.TarInfo("tessera")
                        info.size = len(contents)
                        archive.addfile(info, io.BytesIO(contents))
        self.write_checksums()

    def write_checksums(self):
        entries = []
        for path in sorted(self.directory.glob("tessera_*.gz")) + sorted(
            self.directory.glob("tessera_*.zip")
        ):
            entries.append(
                f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
            )
        (self.directory / f"tessera_{VERSION}_checksums.txt").write_text(
            "".join(entries)
        )

    def run_verifier(self, image=IMAGE):
        return subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/verify_cli_candidate.py"),
                str(self.directory),
                "--version",
                VERSION,
                "--image",
                image,
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_valid_candidate(self):
        self.assertEqual(self.run_verifier().returncode, 0)

    def test_rejects_modified_archive(self):
        path = next(self.directory.glob("*.zip"))
        path.write_bytes(path.read_bytes() + b"changed")
        self.assertNotEqual(self.run_verifier().returncode, 0)

    def test_rejects_missing_archive_entry(self):
        next(self.directory.glob("*.zip")).unlink()
        self.write_checksums()
        self.assertNotEqual(self.run_verifier().returncode, 0)

    def test_rejects_wrong_or_mutable_image(self):
        self.assertNotEqual(
            self.run_verifier("registry.example/tessera:latest").returncode, 0
        )
        self.assertNotEqual(
            self.run_verifier("registry.example/tessera@sha256:" + "b" * 64).returncode,
            0,
        )

    def test_candidate_builder_rejects_public_registry(self):
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/build_release_candidate.py"),
                "--tag",
                "ghcr.io/example/tessera:candidate",
                "--output",
                str(self.directory / "output"),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("local registry", result.stderr)
        self.assertFalse((self.directory / "output").exists())


class CandidateScanTests(unittest.TestCase):
    def test_rejects_scanner_output_for_the_wrong_architecture(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            scanner = root / "trivy"
            scanner.write_text(
                "#!/usr/bin/env python3\n"
                "import json, sys\n"
                "if '--version' in sys.argv:\n"
                "    print('Version: 0.77.0')\n"
                "    sys.exit()\n"
                "output = sys.argv[sys.argv.index('--output') + 1]\n"
                "if 'cyclonedx' in sys.argv:\n"
                "    report = {'bomFormat': 'CycloneDX'}\n"
                "else:\n"
                "    report = {'ArtifactName': sys.argv[-1], 'Results': [], "
                "'Metadata': {'ImageConfig': {'os': 'linux', 'architecture': 'arm64'}}}\n"
                "with open(output, 'w') as f: json.dump(report, f)\n"
            )
            scanner.chmod(0o755)
            output = root / "report"
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts/scan_candidate_image.py"),
                    "--image",
                    IMAGE,
                    "--platform",
                    "linux/amd64",
                    "--output",
                    str(output),
                    "--trivy",
                    str(scanner),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((output / "summary.json").exists())


class GoReleaserVersionTests(unittest.TestCase):
    def test_accepts_official_and_go_installed_version_formats(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = root / "goreleaser"
            for version in ("2.20.5", "v2.20.5", "2.20.4"):
                with self.subTest(version=version):
                    binary.write_text(
                        f"#!/bin/sh\nprintf 'GitVersion:    {version}\\n'\n"
                    )
                    binary.chmod(0o755)
                    result = subprocess.run(
                        [
                            sys.executable,
                            str(ROOT / "scripts/verify_release_candidate.py"),
                            "--image",
                            IMAGE,
                            "--output",
                            str(root),
                            "--goreleaser",
                            str(binary),
                            "--allow-dirty",
                        ],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    if version == "2.20.4":
                        self.assertIn("GoReleaser v2.20.5 is required", result.stderr)
                    else:
                        # The existing output directory stops the command before
                        # any build, but only after it accepts the tool version.
                        self.assertIn("FileExistsError", result.stderr)


if __name__ == "__main__":
    unittest.main()

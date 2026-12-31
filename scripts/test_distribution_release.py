"""Exercise the release commands against disposable artifacts and registries."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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
        self.runtimes = set()
        for target in (
            "darwin-arm64",
            "darwin-amd64",
            "linux-arm64",
            "linux-amd64",
            "windows-amd64",
        ):
            stem = PREFIX + target.replace("-", "_")
            exe = ".exe" if target.startswith("windows") else ""
            runtime = stem + "_standalone" + exe
            self.runtimes.add(runtime)
            self.candidate(self.root / "personal" / ("tessera-" + target), [runtime])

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
            check=False,
            cwd=self.root,
            text=True,
            capture_output=True,
        )

    def test_release_stops_on_conflicting_public_tag(self):
        from scripts import release_alpha

        with (
            patch.object(release_alpha, "run", return_value="123") as command,
            patch.object(release_alpha, "remote_tag", return_value="b" * 40),
        ):
            with self.assertRaisesRegex(SystemExit, "already points"):
                release_alpha.publish_runtime(VERSION, "a" * 40)
            command.assert_called_once_with(
                "sh", "scripts/release_candidate.sh", "a" * 40, VERSION
            )

    def test_dry_run_binds_all_assets_to_one_revision(self):
        result = self.assemble()
        self.assertEqual(result.returncode, 0, result.stderr)
        provenance = json.loads((self.assets / "provenance.json").read_text())
        self.assertEqual(provenance["revision"], "a" * 40)
        self.assertEqual(provenance["candidate_run"], "123")
        self.assertEqual(provenance["version"], VERSION)
        self.assertEqual(
            {p.name for p in self.assets.iterdir()},
            self.runtimes | {CHECKSUMS, "provenance.json"},
        )
        subprocess.run(
            ["shasum", "-a", "256", "-c", CHECKSUMS],
            cwd=self.assets,
            check=True,
            capture_output=True,
        )

    def test_corrupt_runtime_stops_before_staging(self):
        next(self.root.rglob("*_standalone.exe")).write_bytes(b"corrupted")
        self.assertIn("Checksum mismatch", self.assemble().stderr)
        self.assertFalse(self.assets.exists())

    def test_retry_resumes_draft_and_never_replaces_public_assets(self):

        self.assertEqual(self.assemble().returncode, 0)
        gh = self.root / "gh"
        gh.write_text("""#!/usr/bin/env python3
import hashlib,json,sys
from pathlib import Path
state = Path("registry.json")
release = json.loads(state.read_text()) if state.exists() else None
args = sys.argv[1:]
if args[0] == 'api':
    print(json.dumps([[release] if release else []]))
elif args[:2] == ['release', 'create']:
    assert release is None and '--draft' in args and '--prerelease' in args
    release = dict(tag_name=args[2],draft=True,prerelease=True,assets=[])
elif args[:2] == ['release', 'upload']:
    assert release['draft'] and '--clobber' not in args
    for file in map(Path,args[3:]):
        assert file.name not in [a['name'] for a in release['assets']]
        release['assets'].append(dict(name=file.name,digest='sha256:'+hashlib.sha256(file.read_bytes()).hexdigest()))
        if len(release['assets']) == 2:
            state.write_text(json.dumps(release))
            sys.exit(1)
elif args[:2] == ['release','edit']:
    assert release['draft'] and '--draft=false' in args and len(release['assets']) == 7
    release['draft'] = False
else:
    raise Exception(args)
state.write_text(json.dumps(release))
""")
        gh.chmod(0o755)

        def publish(accepted="runtime-" + VERSION):
            return subprocess.run(
                [sys.executable, SCRIPTS / "publish_release.py", VERSION, "release"],
                check=False,
                cwd=self.root,
                env=os.environ
                | {
                    "PATH": f"{self.root}:{os.environ['PATH']}",
                    "GH_REPO": "owner/repo",
                    "TESSERA_NATIVE_ACCEPTED_TAG": accepted,
                },
                text=True,
                capture_output=True,
            )

        registry = self.root / "registry.json"
        for tag in ("", VERSION, "runtime-v0.1.0-alpha.2"):
            self.assertIn("TESSERA_NATIVE_ACCEPTED_TAG", publish(tag).stderr)
            self.assertFalse(registry.exists())
        self.assertNotEqual(publish().returncode, 0)
        self.assertTrue(json.loads(registry.read_text())["draft"])
        for _ in range(2):
            result = publish()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(json.loads(registry.read_text())["draft"])
        changed = json.loads(registry.read_text())
        self.assertEqual(changed["tag_name"], "runtime-" + VERSION)
        changed["assets"][0]["digest"] = "sha256:" + "0" * 64
        registry.write_text(json.dumps(changed))
        self.assertNotEqual(publish().returncode, 0)

    def test_go_release_requires_successful_dev_checks_without_native_assets(self):
        gh = self.root / "gh"
        gh.write_text("""#!/bin/sh
case "$*" in
  *status=success*) echo "$DEV_RUN";;
  *artifacts*) exit 1;;
  *) echo failure;;
esac
""")
        gh.chmod(0o755)
        for run in ("", "123"):
            result = subprocess.run(
                ["sh", SCRIPTS / "verified_dev_run.sh", "a" * 40],
                check=False,
                cwd=SCRIPTS.parent,
                capture_output=True,
                text=True,
                env=os.environ
                | {"DEV_RUN": run, "PATH": f"{self.root}:{os.environ['PATH']}"},
            )
            if run:
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), run)
            else:
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("failure", result.stderr)

    def test_preflight_distinguishes_waiting_from_failed_checks(self):
        gh = self.root / "gh"
        gh.write_text("""#!/bin/sh
case "$*" in
  *status=success*) ;;
  *) echo "$RUN_STATE";;
esac
""")
        gh.chmod(0o755)
        for state in ["queued", "failure"]:
            result = subprocess.run(
                ["sh", SCRIPTS / "release_candidate.sh", "a" * 40, VERSION],
                check=False,
                cwd=SCRIPTS.parent,
                capture_output=True,
                text=True,
                env=os.environ
                | {"RUN_STATE": state, "PATH": f"{self.root}:{os.environ['PATH']}"},
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(state, result.stderr)

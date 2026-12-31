"""Resume an alpha release draft. Never overwrite an existing asset."""

import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path

from assemble_release import digest, manifest, runtime_assets


def find_release(version):
    pages = json.loads(
        subprocess.check_output(
            ["gh", "api", "--paginate", "--slurp", "repos/{owner}/{repo}/releases"]
        )
    )
    matches = [
        release for page in pages for release in page if release["tag_name"] == version
    ]
    if len(matches) > 1:
        raise SystemExit("Multiple drafts for this tag require review")
    return matches[0] if matches else None


def wait_for_release(tag):
    for _ in range(12):
        release = find_release(tag)
        if release is not None:
            return release
        time.sleep(5)
    raise SystemExit(f"GitHub has not returned {tag}. Retry publication.")


def remaining(release, expected):
    if not release["prerelease"]:
        raise SystemExit("Refusing to change a stable release")
    pending = expected.copy()
    for asset in release["assets"]:
        if asset["name"] not in pending or asset.get(
            "digest"
        ) != "sha256:" + pending.pop(asset["name"]):
            raise SystemExit(
                f"Unexpected or changed asset {asset['name']}. Review before retrying."
            )
    if pending and not release["draft"]:
        raise SystemExit("Published release incomplete. Review before retrying.")
    return pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    tag = "runtime-" + args.version
    if not re.fullmatch(r"v\d+\.\d+\.\d+-alpha\.\d+", args.version):
        parser.error("Only alpha releases are supported")
    name = f"tessera_{args.version[1:]}_checksums.txt"
    expected = manifest(args.directory, name)
    if set(expected) != set(runtime_assets(args.version)) | {"provenance.json"}:
        parser.error("Expected only the five standalone runtimes and provenance")
    expected[name] = digest(args.directory / name)
    if os.environ.get("TESSERA_NATIVE_ACCEPTED_TAG") != tag:
        parser.error(
            f"Native acceptance required. Set TESSERA_NATIVE_ACCEPTED_TAG={tag} after review"
        )
    release = find_release(tag)
    if release is None:
        notes = f"""Download the standalone executable for your platform below and verify its SHA-256 against `{name}`.
Rename it to `tessera` (Windows: `tessera.exe`). On macOS and Linux run `chmod +x tessera`.
Put it on your PATH to run `tessera` from any project.

When available, the matching Go launcher downloads and verifies the same executable on first use.

[Installation and recovery](https://github.com/{os.environ["GH_REPO"]}/blob/{tag}/docs/reference/cli.md)
"""
        subprocess.run(
            [
                "gh",
                "release",
                "create",
                tag,
                "--verify-tag",
                "--draft",
                "--prerelease",
                "--title",
                f"Tessera {tag}",
                "--notes",
                notes,
            ],
            check=True,
        )
        release = wait_for_release(tag)
    pending = remaining(release, expected)
    if pending:
        subprocess.run(
            [
                "gh",
                "release",
                "upload",
                tag,
                *(args.directory / file for file in pending),
            ],
            check=True,
        )
        release = wait_for_release(tag)
        if remaining(release, expected):
            raise SystemExit("Draft incomplete. Retry publication.")
    if release["draft"]:
        subprocess.run(
            ["gh", "release", "edit", tag, "--draft=false", "--prerelease"], check=True
        )
    print(f"Verified {len(expected)} GitHub assets for {tag}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Build an unpublished multi-platform image and verify its CLI snapshots."""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL_TAG = re.compile(
    r"127\.0\.0\.1:([0-9]{1,5})/([a-z0-9][a-z0-9._/-]*):([a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127})"
)
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tag", required=True, help="tag in an already-running local registry"
    )
    parser.add_argument(
        "--output", required=True, type=Path, help="new output directory"
    )
    parser.add_argument("--goreleaser", default="goreleaser")
    parser.add_argument("--trivy", default="trivy", help="Trivy v0.77.0 executable")
    parser.add_argument("--trivy-cache-dir", type=Path)
    parser.add_argument("--allow-dirty", action="store_true", help="development only")
    args = parser.parse_args()
    match = LOCAL_TAG.fullmatch(args.tag)
    if not match or not 1 <= int(match[1]) <= 65535:
        parser.error("--tag must identify a repository in a 127.0.0.1 local registry")
    if args.output.exists():
        parser.error("--output must not already exist")
    status = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=normal"],
        cwd=ROOT,
        text=True,
    )
    if status and not args.allow_dirty:
        parser.error(
            "source tree is dirty; commit changes or use --allow-dirty for development"
        )
    with tempfile.TemporaryDirectory(prefix="tessera-candidate-image-") as temporary:
        metadata = Path(temporary) / "image-metadata.json"
        subprocess.run(
            [
                "docker",
                "buildx",
                "build",
                "--pull",
                "--platform",
                "linux/amd64,linux/arm64",
                "--tag",
                args.tag,
                "--push",
                "--provenance=mode=max",
                "--metadata-file",
                str(metadata),
                ".",
            ],
            cwd=ROOT,
            check=True,
        )
        digest = json.loads(metadata.read_text()).get("containerimage.digest", "")
        if not DIGEST.fullmatch(digest):
            raise RuntimeError(
                "image build did not return an immutable manifest digest"
            )
        image = f"127.0.0.1:{match[1]}/{match[2]}@{digest}"
        command = [
            sys.executable,
            "scripts/verify_release_candidate.py",
            "--image",
            image,
            "--output",
            str(args.output.absolute()),
            "--goreleaser",
            args.goreleaser,
        ]
        if args.allow_dirty:
            command.append("--allow-dirty")
        subprocess.run(command, cwd=ROOT, check=True)
        (args.output / "image-build-metadata.json").write_text(metadata.read_text())
        result_path = args.output / "security-check.json"
        result = {
            "image": image,
            "status": "incomplete",
            "release_approval": "not assessed",
            "platforms": {},
        }
        result_path.write_text(json.dumps(result, indent=2) + "\n")
        repository = f"127.0.0.1:{match[1]}/{match[2]}"
        for arch in ("amd64", "arm64"):
            platform = f"linux/{arch}"
            subprocess.run(
                ["docker", "pull", "--platform", platform, image], check=True
            )
            inspection = subprocess.check_output(
                ["docker", "image", "inspect", "--platform", platform, image],
                text=True,
            )
            details = json.loads(inspection)
            if len(details) != 1 or details[0].get("Architecture") != arch:
                raise RuntimeError(f"image inspection did not return {platform}")
            child_digest = details[0].get("Id", "")
            if not DIGEST.fullmatch(child_digest):
                raise RuntimeError(
                    f"image inspection did not return a digest for {platform}"
                )
            child_image = f"{repository}@{child_digest}"
            # Pulling by this digest confirms it is a registry manifest, not a
            # local config ID (as returned by some Docker image stores).
            subprocess.run(["docker", "pull", child_image], check=True)
            scan = [
                sys.executable,
                "scripts/scan_candidate_image.py",
                "--image",
                child_image,
                "--platform",
                platform,
                "--output",
                str(args.output.absolute() / f"scan-linux-{arch}"),
                "--trivy",
                args.trivy,
            ]
            if args.trivy_cache_dir:
                scan += ["--cache-dir", str(args.trivy_cache_dir.absolute())]
            subprocess.run(scan, cwd=ROOT, check=True)
            result["platforms"][platform] = child_image
            result_path.write_text(json.dumps(result, indent=2) + "\n")
        result["status"] = "scans completed; findings require review"
        result_path.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()

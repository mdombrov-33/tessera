#!/usr/bin/env python3
"""Build and smoke-test CLI snapshots against an existing pinned candidate image."""

import argparse
import json
import os
import platform
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE = re.compile(r"[a-z0-9][a-z0-9._:/-]*@sha256:[0-9a-f]{64}")


def run(args, *, env=None):
    print("+", " ".join(str(arg) for arg in args), flush=True)
    subprocess.run(args, cwd=ROOT, env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--image", required=True, help="candidate registry image pinned by digest"
    )
    parser.add_argument(
        "--output", required=True, type=Path, help="new output directory"
    )
    parser.add_argument(
        "--goreleaser", default="goreleaser", help="GoReleaser v2.20.5 executable"
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="allow a dirty source tree for development only",
    )
    args = parser.parse_args()
    if not IMAGE.fullmatch(args.image):
        parser.error("--image must be a registry reference pinned by sha256 digest")

    tool_version = subprocess.check_output([args.goreleaser, "--version"], text=True)
    if not re.search(r"^GitVersion:\s+v?2\.20\.5\s*$", tool_version, re.MULTILINE):
        parser.error("GoReleaser v2.20.5 is required")

    status = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=normal"],
        cwd=ROOT,
        text=True,
    )
    if status and not args.allow_dirty:
        parser.error(
            "source tree is dirty; commit changes or use --allow-dirty for development"
        )
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    host_os = {"Darwin": "darwin", "Linux": "linux", "Windows": "windows"}.get(
        platform.system()
    )
    arch = {
        "x86_64": "amd64",
        "AMD64": "amd64",
        "aarch64": "arm64",
        "arm64": "arm64",
    }.get(platform.machine())
    if not host_os or not arch:
        parser.error("host platform cannot run a packaged CLI archive")

    output = args.output.absolute()
    output.mkdir(parents=True, exist_ok=False)
    dist = output / "dist"
    metadata = {
        "source_revision": revision,
        "source_dirty": bool(status),
        "image": args.image,
        "host_platform": f"{host_os}/{arch}",
        "status": "incomplete",
        "note": "Image-to-source provenance and native browser trust are not established by this check.",
    }
    metadata_file = output / "candidate-check.json"
    metadata_file.write_text(json.dumps(metadata, indent=2) + "\n")
    with tempfile.TemporaryDirectory(prefix="tessera-candidate-config-") as tmp:
        config = Path(tmp) / "goreleaser.yaml"
        original = (ROOT / ".goreleaser.yaml").read_text()
        config.write_text(
            original.replace(
                "version: 2\n", f"version: 2\ndist: {json.dumps(str(dist))}\n", 1
            )
        )
        env = os.environ | {"TESSERA_RELEASE_IMAGE": args.image}
        run(
            [
                args.goreleaser,
                "release",
                "--snapshot",
                "--parallelism=2",
                "--config",
                str(config),
            ],
            env=env,
        )
        checksums = list(dist.glob("tessera_*_checksums.txt"))
        if len(checksums) != 1:
            raise RuntimeError("expected exactly one candidate checksum file")
        version = (
            checksums[0].name.removeprefix("tessera_").removesuffix("_checksums.txt")
        )
        metadata["archive_version"] = version
        metadata_file.write_text(json.dumps(metadata, indent=2) + "\n")
        run(
            [
                sys.executable,
                "scripts/verify_cli_candidate.py",
                str(dist),
                "--version",
                version,
                "--image",
                args.image,
            ]
        )

        extension = "zip" if host_os == "windows" else "tar.gz"
        executable = "tessera.exe" if host_os == "windows" else "tessera"
        archive = dist / f"tessera_{version}_{host_os}_{arch}.{extension}"
        binary = Path(tmp) / executable
        if extension == "zip":
            with zipfile.ZipFile(archive) as contents:
                binary.write_bytes(contents.read(executable))
        else:
            with tarfile.open(archive, "r:gz") as contents:
                member = contents.extractfile(executable)
                if member is None:
                    raise RuntimeError("packaged executable is missing")
                binary.write_bytes(member.read())
        binary.chmod(0o700)

        run(["docker", "pull", args.image])
        smoke_env = os.environ | {
            "TESSERA_SMOKE_CLI": str(binary),
            "TESSERA_SMOKE_IMAGE": args.image,
        }
        run([sys.executable, "scripts/smoke_compose_local_auth.py"], env=smoke_env)
        run([sys.executable, "scripts/smoke_compose_direct.py", "--image", args.image])
    metadata["status"] = "passed"
    metadata_file.write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Candidate checks passed; artifacts and result are in {output}")


if __name__ == "__main__":
    main()

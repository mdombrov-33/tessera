"""Verify a downloaded candidate matrix and assemble one release without publishing."""

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def manifest(directory, name):
    entries = {}
    for line in (directory / name).read_text().splitlines():
        checksum, filename = line.split("  ")
        if (
            not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", filename)
            or filename in entries
        ):
            raise ValueError(f"Invalid or duplicate asset {filename}")
        if digest(directory / filename) != checksum:
            raise ValueError(f"Checksum mismatch for {filename}")
        entries[filename] = checksum
    if not entries or set(entries) != {p.name for p in directory.iterdir()} - {name}:
        raise ValueError(f"Incomplete checksums for {directory}")
    return entries


def runtime_assets(version):
    assets = {}
    for target in (
        "linux_amd64",
        "linux_arm64",
        "darwin_amd64",
        "darwin_arm64",
        "windows_amd64",
    ):
        extension = ".exe" if target.startswith("windows") else ""
        filename = f"tessera_{version[1:]}_{target}_standalone{extension}"
        assets[filename] = "tessera-" + target.replace("_", "-")
    return assets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("revision")
    parser.add_argument("candidate_run")
    parser.add_argument("release", type=Path)
    parser.add_argument("personal", type=Path)
    args = parser.parse_args()
    if (
        not re.fullmatch(r"v\d+\.\d+\.\d+-alpha\.\d+", args.version)
        or not re.fullmatch("[0-9a-f]{40}", args.revision)
        or not args.candidate_run.isdecimal()
    ):
        parser.error("Expected an alpha version, full commit SHA and candidate run ID")
    name = f"tessera_{args.version[1:]}_checksums.txt"
    entries = {}
    runtimes = runtime_assets(args.version)
    for filename, target in runtimes.items():
        candidate = manifest(args.personal / target, name)
        if set(candidate) != {filename}:
            raise ValueError(f"Expected only {filename} in {target}")
        entries.update(candidate)
    args.release.mkdir(parents=True)
    for filename, target in runtimes.items():
        shutil.copyfile(args.personal / target / filename, args.release / filename)
    provenance = args.release / "provenance.json"
    provenance.write_text(
        json.dumps(
            {
                "version": args.version,
                "revision": args.revision,
                "candidate_run": args.candidate_run,
            },
            indent=2,
        )
        + "\n"
    )
    entries[provenance.name] = digest(provenance)
    (args.release / name).write_text(
        "".join(f"{entries[key]}  {key}\n" for key in sorted(entries))
    )


if __name__ == "__main__":
    main()

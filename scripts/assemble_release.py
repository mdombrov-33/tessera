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
    prefix = f"tessera_{args.version[1:]}_"
    name = prefix + "checksums.txt"
    entries = manifest(args.release, name)
    copies = {}
    for system, installer in (
        ("linux", ".deb"),
        ("darwin", ".pkg"),
        ("windows", ".msi"),
    ):
        windows = system == "windows"
        exe = ".exe" if windows else ""
        for arch in ("amd64",) if windows else ("amd64", "arm64"):
            stem = prefix + system + "_" + arch
            directory = args.personal / f"tessera-{system}-{arch}"
            candidate = manifest(directory, name)
            for filename in (
                stem + exe,
                stem + "_standalone" + exe,
                stem + installer,
                "install.ps1" if windows else "install.sh",
            ):
                checksum = candidate[filename]
                if filename in entries and (
                    filename != "install.sh" or checksum != entries[filename]
                ):
                    raise ValueError(f"Conflicting asset {filename}")
                entries[filename] = checksum
                copies[filename] = directory / filename
    for path in copies.values():
        shutil.copyfile(path, args.release / path.name)
    provenance = args.release / "provenance.json"
    provenance.write_text(
        json.dumps(
            dict(
                version=args.version,
                revision=args.revision,
                candidate_run=args.candidate_run,
            ),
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

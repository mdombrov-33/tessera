#!/usr/bin/env python3
"""Verify GoReleaser CLI archives and their embedded candidate image."""

import argparse
import hashlib
import re
import sys
import tarfile
import zipfile
from pathlib import Path

IMAGE = re.compile(r"[a-z0-9][a-z0-9._:/-]*@sha256:[0-9a-f]{64}")
CHECKSUM = re.compile(r"([0-9a-f]{64})  ([^/\\]+)")
PLATFORMS = {
    (os, arch) for os in ("darwin", "linux", "windows") for arch in ("amd64", "arm64")
}


def verify(directory: Path, version: str, image: str | dict[str, str]) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+_-]*", version):
        raise ValueError("invalid candidate version")
    if isinstance(image, str) and not IMAGE.fullmatch(image):
        raise ValueError("image must be a registry reference pinned by sha256 digest")

    expected = {
        f"tessera_{version}_{os}_{arch}.{'zip' if os == 'windows' else 'tar.gz'}"
        for os, arch in PLATFORMS
    }
    checksum_file = directory / f"tessera_{version}_checksums.txt"
    checksums = {}
    for line in checksum_file.read_text(encoding="utf-8").splitlines():
        match = CHECKSUM.fullmatch(line)
        if not match or match[2] in checksums:
            raise ValueError("invalid or duplicate checksum entry")
        checksums[match[2]] = match[1]
    if set(checksums) != expected:
        raise ValueError("checksum entries do not match the six expected CLI archives")

    for name in sorted(expected):
        path = directory / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != checksums[name]:
            raise ValueError(f"checksum mismatch: {name}")
        executable = "tessera.exe" if name.endswith(".zip") else "tessera"
        if name.endswith(".zip"):
            with zipfile.ZipFile(path) as archive:
                members = archive.namelist()
                if members.count(executable) != 1:
                    raise ValueError(f"missing or duplicate executable: {name}")
                binary = archive.read(executable)
        else:
            with tarfile.open(path, "r:gz") as archive:
                members = [
                    member
                    for member in archive.getmembers()
                    if member.name == executable
                ]
                if len(members) != 1 or not members[0].isfile():
                    raise ValueError(f"missing or duplicate executable: {name}")
                extracted = archive.extractfile(members[0])
                if extracted is None:
                    raise ValueError(f"cannot read executable: {name}")
                binary = extracted.read()
        arch = name.removesuffix(".tar.gz").removesuffix(".zip").rsplit("_", 1)[1]
        reference = image if isinstance(image, str) else image[arch]
        if reference.encode() not in binary:
            raise ValueError(
                f"candidate image reference missing from executable: {name}"
            )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--image", required=True)
    args = parser.parse_args()
    try:
        verify(args.directory, args.version, args.image)
    except (ValueError, OSError, tarfile.TarError, zipfile.BadZipFile) as exc:
        print(f"Candidate verification failed: {exc}", file=sys.stderr)
        return 1
    print("Verified six CLI archives, checksums and embedded image references.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

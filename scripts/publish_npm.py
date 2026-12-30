"""Pack local npm candidates or publish the exact prepacked archives via trusted publishing."""

import argparse
import base64
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from package_channels import TARGETS

REGISTRY = "https://registry.npmjs.org"
PACKAGES = [f"cli-{system}-{cpu}" for system, cpu in TARGETS.values()] + ["cli"]


def integrity(archive):
    return (
        "sha512-"
        + base64.b64encode(hashlib.sha512(archive.read_bytes()).digest()).decode()
    )


def published(name, version, checksum):
    try:
        with urlopen(f"{REGISTRY}/{name.replace('/', '%2f')}", timeout=30) as response:
            metadata = json.load(response)
    except HTTPError as error:
        if error.code == 404:
            return False
        raise
    current = metadata["versions"].get(version)
    alpha = metadata["dist-tags"].get("alpha")
    if current:
        if current["dist"]["integrity"] != checksum:
            raise SystemExit(f"Registry integrity conflict for {name}@{version}")
        if alpha != version:
            raise SystemExit(f"Review {name} alpha tag {alpha}, expected {version}")
        return True
    if alpha and (
        not re.fullmatch(r"\d+\.\d+\.\d+-alpha\.\d+", alpha)
        or list(map(int, re.findall(r"\d+", alpha)))
        >= list(map(int, re.findall(r"\d+", version)))
    ):
        raise SystemExit(f"Review {name} alpha tag {alpha} before publishing")
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"v\d+\.\d+\.\d+-alpha\.\d+", args.tag):
        parser.error("Only alpha releases are supported")
    version = args.tag[1:]
    folder = args.directory.resolve()
    index = folder / "integrity.json"
    checksums = json.loads(index.read_text()) if args.publish else {}
    for package in PACKAGES:
        name = "@tessera/" + package
        archive = folder / f"tessera-{package}-{version}.tgz"
        if not args.publish:
            [result] = json.loads(
                subprocess.check_output(
                    [
                        "npm",
                        "pack",
                        "--json",
                        "--ignore-scripts",
                        "--pack-destination",
                        folder,
                    ],
                    cwd=folder / package,
                )
            )
            if (
                result["name"] != name
                or result["version"] != version
                or result["filename"] != archive.name
            ):
                raise SystemExit(f"Wrong package for {name}@{version}")
            checksums[name] = integrity(archive)
            print(f"Would publish {name}@{version} --tag alpha")
            continue
        if integrity(archive) != checksums[name]:
            raise SystemExit(f"Changed archive for {name}")
        if not published(name, version, checksums[name]):
            subprocess.run(
                [
                    "npm",
                    "publish",
                    archive,
                    "--ignore-scripts",
                    "--tag",
                    "alpha",
                    "--access",
                    "public",
                    "--registry",
                    REGISTRY,
                    "--provenance",
                ],
                check=True,
            )
            if not published(name, version, checksums[name]):
                raise SystemExit(
                    f"Registry has not resolved {name}@{version}. Retry after propagation."
                )
        print(f"Verified {name}@{version}")
    if not args.publish:
        index.write_text(json.dumps(checksums, indent=2) + "\n")


if __name__ == "__main__":
    main()

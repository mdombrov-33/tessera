"""Stage npm packages and a binary Homebrew formula from a verified Tessera launcher release."""

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {
    "darwin_arm64": ("darwin", "arm64"),
    "darwin_amd64": ("darwin", "x64"),
    "linux_arm64": ("linux", "arm64"),
    "linux_amd64": ("linux", "x64"),
    "windows_amd64": ("win32", "x64"),
}


def package(directory, version, **metadata):
    directory.mkdir(parents=True)
    manifest = {
        "name": "@tessera/" + directory.name,
        "version": version,
        "license": "Apache-2.0",
        "repository": "github:mdombrov-33/tessera",
        **metadata,
    }
    (directory / "package.json").write_text(json.dumps(manifest, indent=2) + "\n")
    shutil.copyfile(ROOT / "LICENSE", directory / "LICENSE")


def launchers(release, version):
    prefix = f"tessera_{version}"
    checksums = {}
    for line in (release / f"{prefix}_checksums.txt").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        if name in checksums:
            raise ValueError(f"Duplicate checksum for {name}")
        checksums[name] = digest

    binaries = {}
    for target in TARGETS:
        suffix = ".exe" if target.startswith("windows_") else ""
        name = f"{prefix}_{target}{suffix}"
        data = (release / name).read_bytes()
        if not data or hashlib.sha256(data).hexdigest() != checksums.get(name):
            raise ValueError(f"Missing or invalid checksum for {name}")
        binaries[target] = data
    return binaries


def homebrew(version, binaries):
    template = (ROOT / "packaging/tessera.rb.in").read_text()
    formula = template.replace("@VERSION@", version)
    base = f"https://github.com/mdombrov-33/tessera/releases/download/v{version}"
    for target, data in binaries.items():
        if target.startswith("windows_"):
            continue
        digest = hashlib.sha256(data).hexdigest()
        asset = f"{base}/tessera_{version}_{target}"
        formula = formula.replace(
            f"@{target}@", f'url "{asset}", using: :nounzip\n      sha256 "{digest}"'
        )
    return formula


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("release", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    number = r"(?:0|[1-9][0-9]*)"
    if not re.fullmatch(
        rf"v{number}\.{number}\.{number}(?:-(?:alpha|beta|rc)\.{number})?", args.tag
    ):
        parser.error(
            "expected vMAJOR.MINOR.PATCH with optional -alpha.N, -beta.N or -rc.N"
        )
    version = args.tag.removeprefix("v")
    binaries = launchers(args.release, version)
    npm = args.output / "npm"
    dependencies = {}
    for target, (system, cpu) in TARGETS.items():
        directory = npm / f"cli-{system}-{cpu}"
        dependencies["@tessera/" + directory.name] = version
        package(directory, version, os=[system], cpu=[cpu])
        suffix = ".exe" if system == "win32" else ""
        binary = directory / ("tessera" + suffix)
        binary.write_bytes(binaries[target])
        binary.chmod(0o755)

    cli = npm / "cli"
    package(
        cli, version, bin={"tessera": "tessera.cjs"}, optionalDependencies=dependencies
    )
    shutil.copyfile(ROOT / "packaging/tessera.cjs", cli / "tessera.cjs")
    (cli / "tessera.cjs").chmod(0o755)
    (args.output / "tessera.rb").write_text(homebrew(version, binaries))


if __name__ == "__main__":
    main()

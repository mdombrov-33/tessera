"""Stage npm packages from a verified Tessera launcher release."""

import argparse
import json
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("release", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    version = args.tag.removeprefix("v")
    npm = args.output / "npm"
    dependencies = {}
    for target, (system, cpu) in TARGETS.items():
        directory = npm / f"cli-{system}-{cpu}"
        dependencies["@tessera/" + directory.name] = version
        package(directory, version, os=[system], cpu=[cpu])
        suffix = ".exe" if system == "win32" else ""
        binary = directory / ("tessera" + suffix)
        shutil.copyfile(args.release / f"tessera_{version}_{target}{suffix}", binary)
        binary.chmod(0o755)

    cli = npm / "cli"
    package(cli, version, bin={"tessera": "tessera.cjs"}, optionalDependencies=dependencies)
    shutil.copyfile(ROOT / "packaging/tessera.cjs", cli / "tessera.cjs")
    (cli / "tessera.cjs").chmod(0o755)


if __name__ == "__main__":
    main()

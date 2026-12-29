"""Package an isolated, version-matched standalone executable."""

import argparse
import hashlib
import os
import platform
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = "github.com/mdombrov-33/tessera/cli/internal"


def package(bundle, assets, version):
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        raise ValueError("This standalone build targets macOS ARM64")
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+-alpha\.[0-9]+", version):
        raise ValueError("Expected a version such as v0.1.0-alpha.2")
    assets.mkdir(parents=True, exist_ok=False)
    name = f"tessera_{version[1:]}_darwin_arm64_standalone"
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp) / "cli"
        shutil.copytree(ROOT / "cli", source)
        archive = source / "internal/installation/runtime.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as output:
            for file in sorted(bundle.rglob("*")):
                if "__pycache__" in file.parts or file.suffix == ".pyc":
                    continue
                if file.is_symlink() and not file.resolve().is_relative_to(bundle):
                    raise ValueError("Runtime link escapes the bundle")
                if file.is_file():
                    output.write(file, file.relative_to(bundle))
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        flags = [
            "-s",
            "-w",
            f"-X {MODULE}/commands.version={version[1:]}",
            f"-X {MODULE}/installation.releaseBuild=true",
            f"-X {MODULE}/installation.embeddedDigest={digest}",
        ]
        subprocess.run(
            [
                "go",
                "build",
                "-trimpath",
                "-tags=standalone",
                "-ldflags",
                " ".join(flags),
                "-o",
                assets / name,
                ".",
            ],
            env={**os.environ, "CGO_ENABLED": "0"},
            cwd=source,
            check=True,
        )
    install = (ROOT / "scripts/install.sh").read_text().replace("@VERSION@", version)
    (assets / "install.sh").write_text(install)
    checksums = [
        f"{hashlib.sha256(item.read_bytes()).hexdigest()}  {item.name}"
        for item in sorted(assets.iterdir())
    ]
    (assets / f"tessera_{version[1:]}_checksums.txt").write_text(
        "\n".join(checksums) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("assets", type=Path)
    parser.add_argument("version")
    args = parser.parse_args()
    package(args.bundle.resolve(), args.assets.resolve(), args.version)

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
    system = {"Darwin": "darwin", "Linux": "linux", "Windows": "windows"}[
        platform.system()
    ]
    arch = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "amd64", "AMD64": "amd64"}[
        platform.machine()
    ]
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+-alpha\.[0-9]+", version):
        raise ValueError("Expected a version such as v0.1.0-alpha.2")
    assets.mkdir(parents=True, exist_ok=False)
    name = f"tessera_{version[1:]}_{system}_{arch}_standalone"
    if system == "windows":
        name += ".exe"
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
    launcher = assets / name.replace("_standalone", "")
    subprocess.run(
        [
            "go",
            "build",
            "-trimpath",
            "-ldflags",
            f"-s -w -X main.version={version}",
            "-o",
            launcher,
            ".",
        ],
        env={**os.environ, "CGO_ENABLED": "0"},
        cwd=ROOT,
        check=True,
    )
    identity = subprocess.check_output([launcher, "--version"], text=True).strip()
    if identity != f"tessera version {version[1:]}":
        raise ValueError("Launcher version does not match the standalone runtime")
    scripts = ["install.sh"]
    if system == "windows":
        scripts.append("install.ps1")
    for script in scripts:
        install = (ROOT / "scripts" / script).read_text().replace("@VERSION@", version)
        (assets / script).write_text(install)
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

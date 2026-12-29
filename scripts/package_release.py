"""Build and verify a GitHub release from the exact tagged source."""

import argparse
import gzip
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

from verify_cli_candidate import verify

ROOT = Path(__file__).resolve().parents[1]


def run(*args, env=None):
    subprocess.run(args, cwd=ROOT, check=True, env=env)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def runtime(tag, arch, output):
    name = f"tessera-runtime-linux-{arch}.tar.gz"
    destination = output / name
    with tempfile.TemporaryDirectory() as temp:
        archive = Path(temp) / "image.tar"
        run(
            "docker", "buildx", "build", "--platform", f"linux/{arch}",
            "--tag", f"tessera:{tag}-{arch}", "--output", f"type=docker,dest={archive}", ".",
        )
        with tarfile.open(archive) as image:
            manifest = json.load(image.extractfile("manifest.json"))
            if len(manifest) != 1:
                raise ValueError("Expected exactly one application image")
            config = image.extractfile(manifest[0]["Config"]).read()
            settings = json.loads(config)
            if settings["architecture"] != arch or settings["os"] != "linux":
                raise ValueError("Unexpected runtime platform")
            image_id = hashlib.sha256(config).hexdigest()
        with archive.open("rb") as source, gzip.open(destination, "wb", compresslevel=6) as target:
            shutil.copyfileobj(source, target)
    return f"{tag}:{digest(destination)}:{image_id}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("tag")
    args = parser.parse_args()
    tag = args.tag
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+-alpha\.[0-9]+", tag):
        parser.error("Expected a release tag such as v0.1.0-alpha.1")
    if git("status", "--porcelain") or git("rev-parse", "HEAD") != git("rev-parse", tag + "^{commit}"):
        parser.error("Check out the exact tag with a clean working tree")
    dist = ROOT / "dist"
    assets = dist / "release"
    if dist.exists():
        parser.error("Use a fresh checkout without a dist directory")
    with tempfile.TemporaryDirectory() as temp:
        output = Path(temp)
        runtimes = {arch: runtime(tag, arch, output) for arch in ("amd64", "arm64")}
        env = os.environ.copy()
        env.pop("TESSERA_RELEASE_IMAGE", None)
        env.update({"TESSERA_RUNTIME_" + arch.upper(): value for arch, value in runtimes.items()})
        run("goreleaser", "release", "--skip=publish", "--parallelism=2", env=env)
        version = tag[1:]
        verify(dist, version, runtimes)
        assets.mkdir()
        for archive in dist.glob("tessera_*"):
            if archive.is_file() and archive.name.endswith((".tar.gz", ".zip")):
                shutil.copyfile(archive, assets / archive.name)
        for path in output.glob("*.tar.gz"):
            shutil.copyfile(path, assets / path.name)
        checksums = [f"{digest(path)}  {path.name}" for path in sorted(assets.iterdir())]
        (assets / f"tessera_{version}_checksums.txt").write_text("\n".join(checksums) + "\n")

    arch = {"x86_64": "amd64", "arm64": "arm64", "aarch64": "arm64"}[platform.machine()]
    system = {"Linux": "linux", "Darwin": "darwin"}[platform.system()]
    with tempfile.TemporaryDirectory() as temp:
        binary = Path(temp) / "tessera"
        with tarfile.open(assets / f"tessera_{version}_{system}_{arch}.tar.gz") as archive:
            archive.extract("tessera", temp, filter="data")
        run(str(binary), "--version")
        run("docker", "load", "-i", str(assets / f"tessera-runtime-linux-{arch}.tar.gz"))
        image = "sha256:" + runtimes[arch].split(":")[2]
        run("docker", "image", "inspect", image, "--format", "{{.Id}}")
        run("python3", "scripts/smoke_compose_local_auth.py", env=os.environ | {
            "TESSERA_SMOKE_CLI": str(binary), "TESSERA_SMOKE_IMAGE": image,
        })
    print(f"Verified {tag} for {git('rev-parse', 'HEAD')}")


if __name__ == "__main__":
    main()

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
import zipfile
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
            index = json.load(image.extractfile("index.json"))["manifests"]
            if len(index) != 1:
                raise ValueError("Expected one platform manifest")
            manifest_id = index[0]["digest"].removeprefix("sha256:")
            platform_manifest = image.extractfile(f"blobs/sha256/{manifest_id}").read()
            if hashlib.sha256(platform_manifest).hexdigest() != manifest_id:
                raise ValueError("Invalid manifest digest")
            if json.loads(platform_manifest)["config"]["digest"] != "sha256:" + image_id:
                raise ValueError("Manifest does not reference the expected config")
        with archive.open("rb") as source, gzip.open(destination, "wb", compresslevel=6) as target:
            shutil.copyfileobj(source, target)
    return f"{tag}:{digest(destination)}:{image_id}:{manifest_id}"


def direct_executables(assets, version):
    for archive in sorted(assets.glob(f"tessera_{version}_*")):
        if archive.name.endswith(".zip"):
            output = assets / archive.name.removesuffix(".zip")
            with zipfile.ZipFile(archive) as source:
                Path(str(output) + "_compose.exe").write_bytes(source.read("tessera.exe"))
        elif archive.name.endswith(".tar.gz"):
            output = assets / (archive.name.removesuffix(".tar.gz") + "_compose")
            with tarfile.open(archive) as source:
                output.write_bytes(source.extractfile("tessera").read())
            output.chmod(0o755)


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
        direct_executables(assets, version)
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
        image = subprocess.check_output(
            ["docker", "image", "inspect", f"tessera:{tag}-{arch}", "--format", "{{.Id}}"], text=True
        ).strip()
        if image not in {"sha256:" + value for value in runtimes[arch].split(":")[2:]}:
            raise ValueError("Docker loaded the wrong image")
        run("python3", "scripts/smoke_compose_local_auth.py", env=os.environ | {
            "TESSERA_SMOKE_CLI": str(binary), "TESSERA_SMOKE_IMAGE": image,
        })
    print(f"Verified {tag} for {git('rev-parse', 'HEAD')}")


if __name__ == "__main__":
    main()

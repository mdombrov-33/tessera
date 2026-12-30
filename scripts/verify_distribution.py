"""Exercise public default resolution on an isolated hosted runner."""

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from package_channels import TARGETS

MODULE = "github.com/mdombrov-33/tessera"
SMOKE = Path(__file__).with_name("smoke_personal_package.py").resolve()


def output(command, *args):
    return subprocess.check_output(
        [shutil.which(command) or command, *args], text=True
    ).strip()


def release(tag, revision):
    def fetch(name):
        return subprocess.check_output(
            [
                "curl",
                "-fsSL",
                "--retry",
                "3",
                f"https://{MODULE}/releases/download/{tag}/{name}",
            ]
        )

    checksums = {}
    for line in fetch(f"tessera_{tag[1:]}_checksums.txt").decode().splitlines():
        checksum, name = line.split("  ")
        if name in checksums:
            raise SystemExit("Duplicate release checksum")
        checksums[name] = checksum

    def verified(name):
        data = fetch(name)
        if hashlib.sha256(data).hexdigest() != checksums[name]:
            raise SystemExit(f"Invalid release checksum for {name}")
        return data

    source = json.loads(verified("provenance.json"))
    if source["version"] != tag or source["revision"] != revision:
        raise SystemExit("Release provenance disagrees with requested tag or revision")
    return verified


def node_launcher(channel, version, target, verified):
    system, cpu = TARGETS[target]
    package = f"@tessera/cli-{system}-{cpu}"
    expected = json.loads(verified("npm-integrity.json"))
    os.environ.update(
        npm_config_registry="https://registry.npmjs.org",
        npm_config_cache=str(Path.cwd() / "cache"),
        npm_config_ignore_scripts="true",
        npm_config_yes="true",
    )
    for name in ("@tessera/cli", package):
        spec = name if name == "@tessera/cli" else f"{name}@{version}"
        info = json.loads(
            output("npm", "view", spec, "version", "dist.integrity", "--json")
        )
        if info["version"] != version or info["dist.integrity"] != expected[name]:
            raise SystemExit(
                f"Registry integrity mismatch for {name} or unexpected default version"
            )

    # Resolve once without lifecycle scripts, then constrain default installs and
    # subsequent npx calls to this clean cache to prevent a latest-tag race.
    if channel == "npx":
        output(
            "npm",
            "exec",
            "--package=@tessera/cli",
            "--",
            shutil.which("node"),
            "--version",
        )
        [lock] = Path("cache/_npx").glob("*/package-lock.json")
    else:
        output("npm", "install", "--prefix", "probe", "--no-audit", "@tessera/cli")
        lock = Path("probe/package-lock.json")
    packages = json.loads(lock.read_text())["packages"]
    for name in ("@tessera/cli", package):
        entry = packages["node_modules/" + name]
        if entry["version"] != version or entry["integrity"] != expected[name]:
            raise SystemExit(f"Cached package disagrees with release for {name}")
    os.environ["npm_config_offline"] = "true"
    if channel == "npm":
        output("npm", "install", "-g", "@tessera/cli")
        return shutil.which("tessera.cmd" if os.name == "nt" else "tessera")
    return shutil.which("npx.cmd" if os.name == "nt" else "npx")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("channel", choices=["github", "go", "brew", "npm", "npx"])
    parser.add_argument("tag")
    parser.add_argument("revision")
    parser.add_argument("target", choices=TARGETS)
    args = parser.parse_args()
    go_only = args.channel == "go" and args.tag == "v0.1.0-alpha.2.go.1"
    if not go_only and not re.fullmatch(
        r"v[0-9]+\.[0-9]+\.[0-9]+(?:-(?:alpha|beta|rc)\.[0-9]+)?", args.tag
    ):
        parser.error("Unexpected release tag")
    if not re.fullmatch(r"[a-f0-9]{40}", args.revision):
        parser.error("Expected a release tag and full source commit")
    verified = None if args.channel == "go" else release(args.tag, args.revision)
    version = args.tag[1:]
    with tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder):
        install(args, version, verified)


def install(args, version, verified):
    if args.channel in ("npm", "npx"):
        launcher = node_launcher(args.channel, version, args.target, verified)
    elif args.channel == "brew":
        [formula] = json.loads(
            output("brew", "info", "--formula", "--json=v2", "tessera")
        )["formulae"]
        if (
            formula["tap"] != "homebrew/core"
            or formula["homepage"].rstrip("/") != f"https://{MODULE}"
            or formula["versions"]["stable"] != version
            or formula["urls"]["stable"]["url"]
            != f"https://{MODULE}/archive/refs/tags/{args.tag}.tar.gz"
        ):
            raise SystemExit(
                "Unexpected Homebrew formula, upstream source or stable version"
            )
        output("brew", "install", "tessera")
        launcher = shutil.which("tessera")
    elif args.channel == "go":
        ref = "refs/tags/" + args.tag
        refs = output(
            "git", "ls-remote", "--tags", f"https://{MODULE}.git", ref, ref + "^{}"
        )
        commits = {
            name: sha for sha, name in (line.split() for line in refs.splitlines())
        }
        if commits.get(ref + "^{}", commits.get(ref)) != args.revision:
            raise SystemExit("Public Go tag differs from release revision")
        bin_dir = Path.cwd() / "bin"
        os.environ.update(GOBIN=str(bin_dir), GOCACHE=str(Path.cwd() / "build"))
        info = json.loads(output("go", "list", "-m", "-json", MODULE + "@latest"))
        if info["Path"] != MODULE or info["Version"] != args.tag:
            raise SystemExit("Unexpected Go module or default version")
        output("go", "install", MODULE + "@latest")
        launcher = bin_dir / ("tessera.exe" if os.name == "nt" else "tessera")
        if not launcher.is_file() or not any(
            line.split()[:3] == ["mod", MODULE, args.tag]
            for line in output("go", "version", "-m", launcher).splitlines()
        ):
            raise SystemExit("Unexpected installed Go executable")
    else:
        name = f"tessera_{version}_{args.target}" + (".exe" if os.name == "nt" else "")
        launcher = Path.cwd() / name
        launcher.write_bytes(verified(name))
        launcher.chmod(0o755)
    if not launcher:
        raise SystemExit("Installed command missing from PATH")
    command = [sys.executable, SMOKE, "--launcher", launcher, "--tag", args.tag]
    if args.channel == "go":
        command.extend(["--go-runtime", "v0.1.0-alpha.2"])
    if args.channel in ("npm", "npx"):
        command.extend(["--node-channel", args.channel])
    subprocess.run(command, check=True)
    if args.channel == "npx" and shutil.which("tessera"):
        raise SystemExit("npx installed a global command")


if __name__ == "__main__":
    main()

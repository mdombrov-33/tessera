"""Exercise public default resolution on an isolated hosted runner."""

import argparse
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TARGETS = (
    "darwin_arm64",
    "darwin_amd64",
    "linux_arm64",
    "linux_amd64",
    "windows_amd64",
)

RUNTIME = "v0.1.0-alpha.2"
MODULE = "github.com/mdombrov-33/tessera"
SMOKE = Path(__file__).with_name("smoke_personal_package.py").resolve()


def output(command, *args):
    return subprocess.check_output(
        [shutil.which(command) or command, *args], text=True
    ).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("revision")
    parser.add_argument("target", choices=TARGETS)
    args = parser.parse_args()
    if not re.fullmatch(re.escape(RUNTIME) + r"\.go\.[1-9][0-9]*", args.tag):
        parser.error("Unexpected release tag")
    if not re.fullmatch(r"[a-f0-9]{40}", args.revision):
        parser.error("Expected a release tag and full source commit")
    if "_".join(output("go", "env", "GOOS", "GOARCH").splitlines()) != args.target:
        parser.error("Unexpected Go target")
    with tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder):
        install(args)


def install(args):
    ref = "refs/tags/" + args.tag
    refs = output(
        "git", "ls-remote", "--tags", f"https://{MODULE}.git", ref, ref + "^{}"
    )
    commits = {name: sha for sha, name in (line.split() for line in refs.splitlines())}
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
    subprocess.run(
        [
            sys.executable,
            SMOKE,
            "--launcher",
            launcher,
            "--tag",
            args.tag,
            "--go-runtime",
            RUNTIME,
        ],
        check=True,
    )


if __name__ == "__main__":
    main()

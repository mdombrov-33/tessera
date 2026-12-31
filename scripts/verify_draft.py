"""Check a private runtime draft on the current native host using gh auth."""

import argparse
import os
import subprocess
import tempfile
from pathlib import Path

from smoke_personal_package import smoke


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", help="runtime release tag, including runtime-v")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    target = "_".join(
        subprocess.check_output(["go", "env", "GOOS", "GOARCH"], text=True).splitlines()
    )
    with tempfile.TemporaryDirectory() as folder:
        assets = Path(folder)
        subprocess.run(
            [
                "gh",
                "release",
                "download",
                args.tag,
                "--repo",
                "mdombrov-33/tessera",
                "--dir",
                folder,
                "--pattern",
                f"*_{target}_standalone*",
                "--pattern",
                "*_checksums.txt",
            ],
            check=True,
        )
        subprocess.run(
            [
                "go",
                "test",
                "-v",
                "-count=1",
                "-run",
                "^TestDraftRuntime$",
                "./internal/launcher",
            ],
            env={**os.environ, "TESSERA_DRAFT_DIR": folder},
            cwd=root,
            check=True,
        )
        [binary] = assets.glob(f"*_{target}_standalone*")
        if not binary.is_file():
            raise SystemExit("Expected a standalone executable")
        version = binary.name.split("_")[1]
        if args.tag != f"runtime-v{version}":
            raise SystemExit("Runtime tag mismatch")
        executable = assets / ("tessera.exe" if os.name == "nt" else "tessera")
        binary.rename(executable)
        executable.chmod(0o700)
        smoke(executable, f"tessera version {version}")


if __name__ == "__main__":
    main()

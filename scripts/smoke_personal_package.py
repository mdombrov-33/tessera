"""Verify the shipped executable with a disposable home and no developer tools."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path


def candidate(assets):
    suffix = ".exe" if os.name == "nt" else ""
    [binary] = assets.glob(f"tessera_*_standalone{suffix}")
    version = binary.name.split("_")[1]
    checksums = assets / f"tessera_{version}_checksums.txt"
    with binary.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    if checksums.read_text().splitlines() != [f"{digest}  {binary.name}"]:
        raise SystemExit("Invalid standalone checksum")
    return binary, f"tessera version {version}"


def smoke(binary, expected, *, launcher=False):
    windows = os.name == "nt"
    with tempfile.TemporaryDirectory(dir=None if windows else "/tmp") as folder:
        home = Path(folder).resolve()
        app = home / "project"
        app.mkdir()
        (app / "bun.lock").touch()
        env = {"HOME": str(home), "PATH": "/usr/bin:/bin"}
        if windows:
            system = os.environ["SystemRoot"]
            env = {
                "USERPROFILE": str(home),
                "LOCALAPPDATA": str(home),
                "SystemRoot": system,
                "PATH": str(Path(system) / "System32"),
                "TEMP": str(home),
                "TMP": str(home),
            }

        if launcher:
            env["PATH"] = str(binary.parent) + os.pathsep + env["PATH"]
            shell = ["cmd.exe", "/d", "/c"] if windows else ["/bin/sh", "-c"]

        def cli(*args, expect_success=True, timeout=90):
            command = [binary, *args]
            if launcher and args in (("--version",), ("--help",)):
                command = [*shell, "tessera " + args[0]]
            result = subprocess.run(
                command,
                cwd=app,
                env=env,
                check=False,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            if (result.returncode == 0) != expect_success:
                log = home / ".tessera-personal/runtime.log"
                if log.exists():
                    print(log.read_text(errors="replace")[-2000:])
                raise RuntimeError(
                    f"Unexpected tessera {args[0]} result: {result.stderr}"
                )
            return result.stdout if expect_success else result.stderr

        # A refused HTTPS proxy blocks release downloads but permits loopback.
        offline = "http://127.0.0.1:1"
        env["HTTPS_PROXY"] = offline
        try:
            if cli("--version").strip() != expected:
                raise RuntimeError(f"Version disagrees with expected {expected!r}")
            if launcher:
                if "tessera init" not in cli("--help"):
                    raise RuntimeError("Missing offline onboarding help")
                error = cli("init", "--yes", expect_success=False)
                if "cannot download" not in error or "retry" not in error:
                    raise RuntimeError("Missing offline recovery instructions")
                del env["HTTPS_PROXY"]
                cli("init", "--yes", timeout=1000)
                env["HTTPS_PROXY"] = offline
            else:
                cli("init", "--yes")
            preload = (app / "bunfig.toml").read_bytes()
            url = cli("open", "--print")
            cli("status")
            cli("init", "--yes")
            if not preload or (app / "bunfig.toml").read_bytes() != preload:
                raise RuntimeError("Missing or changed preload after repeat init")
            if not url.strip() or cli("open", "--print") != url:
                raise RuntimeError("Connection changed after repeat init")
            cli("down")
            cli("status", expect_success=False)
            if cli("open", "--print") != url:
                raise RuntimeError("Connection changed after restart")
            runtime = next((home / ".tessera-personal").glob("runtime-*"))
            second = home / "python-project"
            second.mkdir()
            (second / "main.py").write_text("""from tessera.trace import RequestTrace
trace = RequestTrace()
with trace.step("Delivery", input={"password":"fixture-key"}) as (_, fields):
    fields["output"] = "Friday"
trace.send("When?", "Friday")
""")
            app = second
            cli("init", "--yes", "--capture-content")
            python = runtime / (
                "python/python.exe" if windows else "python/bin/python3.14"
            )

            previous_id = None

            def run_app(expected):
                nonlocal previous_id
                started = time.monotonic()
                result = subprocess.run(
                    [python, "-B", "main.py"],
                    cwd=app,
                    env=env,
                    check=True,
                    timeout=10,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                receipts = list(
                    (home / ".tessera-personal/connections").glob("*.receipt")
                )
                records = [json.loads(path.read_text()) for path in receipts]
                states = [record["state"] for record in records]
                stale = any(record["id"] == previous_id for record in records)
                if states != [expected] or stale:
                    raise RuntimeError(
                        f"Expected fresh {expected}, got {states}, stale={stale}, "
                        f"elapsed={time.monotonic() - started:.2f}s. {result.stderr}"
                    )
                previous_id = records[0]["id"]

            run_app("accepted")
            if "?trace=" not in cli("open", "--print"):
                raise RuntimeError("Missing trace deep link")
            cli("down")
            run_app("dropped")
            cli("up")
            run_app("accepted")
            cli("down")
            (runtime / "unexpected.py").touch()
            cli("up", expect_success=False)
        finally:
            if (home / ".tessera-personal/running.lock").exists():
                cli("down")
    print(
        "PASS: isolated standalone init, repeat, restart, connection and integrity checks"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("assets", nargs="?", type=Path)
    source.add_argument(
        "--launcher", type=Path, help="test against a published runtime"
    )
    parser.add_argument("--tag", help="expected Go launcher tag")
    parser.add_argument("--go-runtime", help="expected Go launcher runtime tag")
    args = parser.parse_args()
    if args.launcher:
        if not args.tag or not args.go_runtime:
            parser.error("--launcher requires --tag and --go-runtime")
        smoke(
            args.launcher.absolute(),
            f"tessera launcher {args.tag} (runtime {args.go_runtime})",
            launcher=True,
        )
    else:
        if args.tag or args.go_runtime:
            parser.error("--tag and --go-runtime require --launcher")
        smoke(*candidate(args.assets.resolve()))

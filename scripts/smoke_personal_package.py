"""Verify the shipped executable with a disposable home and no developer tools."""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path


def install(assets, home, shell):
    # Exercise the public command against the exact release files, without
    # requiring a published tag or network access on the build runner.
    tools = home / "tools"
    tools.mkdir()
    curl = tools / "curl"
    curl.write_text("""#!/bin/sh
set -eu
output=/dev/stdout
while [ "$#" -gt 1 ]; do
    if [ "$1" = --output ]; then
        output=$2
        shift
    fi
    shift
done
case "$1" in
    https://github.com/mdombrov-33/tessera/releases/download/"$VERSION"/*) ;;
    *) exit 1 ;;
esac
file="$ASSETS/${1##*/}"
case "$file" in
    *_standalone|*_standalone.exe)
        if [ -f "$HOME/interrupt" ]; then
            rm "$HOME/interrupt"
            head -c 1024 "$file" > "$output"
            exit 18
        fi
        if [ -f "$output" ]; then
            offset=$(wc -c < "$output")
            tail -c "+$((offset + 1))" "$file" >> "$output"
            exit 0
        fi ;;
esac
cat "$file" > "$output"
""")
    curl.chmod(0o755)
    binary = next(assets.glob("tessera_*_standalone*"))
    version = binary.name.split("_")[1]
    env = {
        "HOME": str(home),
        "PATH": f"{tools}:/usr/bin:/bin",
        "SHELL": shell,
        "VERSION": "v" + version,
        "ASSETS": str(assets),
    }
    if os.name == "nt":
        env.update(
            HOME=home.as_posix(),
            ASSETS=assets.as_posix(),
            LOCALAPPDATA=str(home),
            SystemRoot=os.environ["SystemRoot"],
            SHELL="/bin/bash",
            PATH=os.environ["PATH"],
        )
    url = f"https://github.com/mdombrov-33/tessera/releases/download/v{version}/install.sh"
    command = f'eval "$(curl -fsSL {url})"'

    def run(script):
        return subprocess.run(
            [shell, "-ilc", f'export PATH="$HOME/tools:$PATH"\n{script}'],
            cwd=home,
            env=env,
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )

    installed = home / ".local/share/tessera/bin/tessera"
    if os.name == "nt":
        installed = home / "Tessera/bin/tessera.exe"
    (home / "interrupt").touch()
    if run(command).returncode == 0 or installed.exists():
        raise RuntimeError("Interrupted installation succeeded")
    for script in (command, command, ""):
        result = run(f"{script}\ntessera --version")
        if result.returncode:
            raise RuntimeError(result.stderr)
        if result.stdout.splitlines()[-1] != f"tessera version {version}":
            raise RuntimeError("Tessera is missing from the shell")
    corrupt = home / "corrupt"
    corrupt.mkdir()
    for path in assets.iterdir():
        shutil.copyfile(path, corrupt / path.name)
    (corrupt / binary.name).write_bytes(b"invalid download")
    env["ASSETS"] = str(corrupt)
    if run(command).returncode == 0 or installed.read_bytes() != binary.read_bytes():
        raise RuntimeError("Corrupt download replaced the executable")
    return installed


def install_windows(assets, home):
    env = os.environ | {"LOCALAPPDATA": str(home), "USERPROFILE": str(home)}
    installer = assets / "install.ps1"
    command = f"& '{installer}' -LocalAssets '{assets}'; tessera --version"
    for _ in range(2):
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                command,
            ],
            env=env,
            check=False,
            capture_output=True,
            text=True,
            timeout=90,
        )
        if result.returncode:
            raise RuntimeError(result.stderr)
        if not result.stdout or not result.stdout.splitlines()[-1].startswith(
            "tessera version "
        ):
            raise RuntimeError("PowerShell could not resolve tessera")
    return home / "Tessera/bin/tessera.exe"


def smoke(assets, launcher=None, tag=None, node_channel=None, go_runtime=None):
    windows = os.name == "nt"
    with tempfile.TemporaryDirectory(dir=None if windows else "/tmp") as folder:
        home = Path(folder).resolve()
        if launcher:
            binary = launcher
        elif windows:
            binary = install_windows(assets, home)
            git_home = home / "git-bash"
            git_home.mkdir()
            install(assets, git_home, r"C:\Program Files\Git\bin\bash.exe")
        else:
            bash_home = home / "zsh"
            bash_home.mkdir()
            binary = install(assets, home, "/bin/bash")
            if Path("/bin/zsh").exists():
                install(assets, bash_home, "/bin/zsh")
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

        command = [binary]
        if node_channel:
            env["PATH"] = (
                str(Path(shutil.which("node")).parent) + os.pathsep + env["PATH"]
            )
        if node_channel == "npx":
            command.append("@tessera/cli")
            for key in ("cache", "offline", "ignore_scripts", "yes", "registry"):
                name = "npm_config_" + key
                env[name] = os.environ[name]

        def cli(*args, expect_success=True, timeout=90):
            result = subprocess.run(
                [*command, *args],
                cwd=app,
                env=env,
                check=False,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            if node_channel == "npx" and any(
                (app / entry).exists()
                for entry in ("package.json", "package-lock.json", "node_modules")
            ):
                raise RuntimeError("npx modified app dependencies")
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
        try:
            if launcher:
                env["HTTPS_PROXY"] = offline
                expected = (
                    f"tessera launcher {tag} (runtime {go_runtime})"
                    if go_runtime
                    else f"tessera version {tag[1:]}"
                )
                if cli("--version").strip() != expected:
                    raise RuntimeError(
                        f"Launcher version disagrees with expected {expected!r}"
                    )
                if "tessera init" not in cli("--help"):
                    raise RuntimeError("Missing offline onboarding help")
                error = cli("init", "--yes", expect_success=False)
                if "cannot download" not in error or "retry" not in error:
                    raise RuntimeError("Missing offline recovery instructions")
                del env["HTTPS_PROXY"]
                cli("init", "--yes", timeout=1000)
                env["HTTPS_PROXY"] = offline
            else:
                cli("--version")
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
    parser.add_argument("--tag", help="expected launcher release, e.g. v0.1.0-alpha.2")
    channel = parser.add_mutually_exclusive_group()
    channel.add_argument("--node-channel", choices=["npm", "npx"])
    channel.add_argument("--go-runtime", help="expected Go launcher runtime tag")
    args = parser.parse_args()
    if (args.node_channel or args.go_runtime) and not args.launcher:
        parser.error("channel options require --launcher")
    if args.launcher:
        if not args.tag or not args.tag.startswith("v"):
            parser.error("--launcher requires --tag v<VERSION>")
        smoke(
            None, args.launcher.absolute(), args.tag, args.node_channel, args.go_runtime
        )
    else:
        smoke(args.assets.resolve())

"""Publish one checked dev candidate and its matching Go launcher."""

import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

if __package__:
    from .assemble_release import manifest, runtime_assets
else:
    from assemble_release import manifest, runtime_assets

REPO = "mdombrov-33/tessera"
GATE = "TESSERA_NATIVE_ACCEPTED_TAG"
PINS = Path("internal/launcher/release.go")


def run(*args):
    result = subprocess.run(args, text=True, stdout=subprocess.PIPE, check=False)
    if result.returncode:
        raise SystemExit(
            result.stdout or f"{args[0]} failed with exit {result.returncode}"
        )
    return result.stdout.strip()


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def watch(workflow, tag, revision):
    for _ in range(30):
        runs = json.loads(
            run(
                "gh",
                "run",
                "list",
                "--workflow",
                workflow,
                "--branch",
                tag,
                "--commit",
                revision,
                "--json",
                "databaseId",
            )
        )
        if runs:
            subprocess.run(
                [
                    "gh",
                    "run",
                    "watch",
                    str(runs[0]["databaseId"]),
                    "--exit-status",
                    "--interval",
                    "15",
                ],
                check=True,
            )
            return
        time.sleep(5)
    raise SystemExit(f"No workflow for {tag}. Check Actions before retrying.")


def remote_tag(tag):
    refs = run(
        "git", "ls-remote", "origin", "refs/tags/" + tag, "refs/tags/" + tag + "^{}"
    )
    return refs.splitlines()[-1].split()[0] if refs else ""


def publish_runtime(version, revision):
    tag = "runtime-" + version
    candidate = run("sh", "scripts/release_candidate.sh", revision, version)
    existing = remote_tag(tag)
    require(
        not existing or existing == revision, f"{tag} already points to another commit"
    )
    if not existing:
        require(
            not run("git", "tag", "--list", tag),
            f"Review local tag {tag} before retrying",
        )
        require(
            not run(
                "gh",
                "variable",
                "list",
                "--json",
                "name",
                "--jq",
                f'.[] | select(.name=="{GATE}") | .name',
            ),
            "Another release has reserved native approval",
        )
        run("gh", "variable", "set", GATE, "--body", tag)
        try:
            run("git", "tag", "-a", tag, revision, "-m", f"Tessera {tag}")
            run("git", "push", "origin", "refs/tags/" + tag)
            watch("release.yml", tag, revision)
        finally:
            if run("gh", "variable", "get", GATE) == tag:
                run("gh", "variable", "delete", GATE)
    else:
        watch("release.yml", tag, revision)
    with tempfile.TemporaryDirectory() as folder:
        directory = Path(folder)
        run("gh", "release", "download", tag, "--dir", folder)
        entries = manifest(directory, f"tessera_{version[1:]}_checksums.txt")
        require(
            set(entries) == set(runtime_assets(version)) | {"provenance.json"},
            "Unexpected release assets",
        )
        record = json.loads((directory / "provenance.json").read_text())
        require(
            record
            == {"revision": revision, "version": version, "candidate_run": candidate},
            "Release provenance differs from checked candidate",
        )
        return entries


def update_pins(version, revision, entries):
    source = PINS.read_text()
    old = re.search(r'const runtimeVersion = "(v[^"]+)"', source)[1]
    source = source.replace(
        f'const runtimeVersion = "{old}"', f'const runtimeVersion = "{version}"'
    )
    source = re.sub(
        r'const runtimeRevision = "[a-f0-9]{40}"',
        f'const runtimeRevision = "{revision}"',
        source,
    )
    for name, target in runtime_assets(version).items():
        key = target.removeprefix("tessera-").replace("-", "_")
        source, count = re.subn(
            rf'(digest_{key}\s*= )"[a-f0-9]{{64}}"', rf'\1"{entries[name]}"', source
        )
        require(count == 1, f"Missing pin for {target}")
    PINS.write_text(source)
    for path in (
        "README.md",
        "docs/reference/cli.md",
        "scripts/verify_distribution.py",
        "scripts/test_verify_distribution.py",
        "internal/launcher/launcher_test.go",
    ):
        file = Path(path)
        text = file.read_text().replace(old[1:], version[1:])
        if path.endswith("launcher_test.go"):
            text = re.sub(
                r'const fixtureRevision = "[a-f0-9]{40}"',
                f'const fixtureRevision = "{revision}"',
                text,
            )
        file.write_text(text)
    run("go", "test", "./...")
    run(
        "python3",
        "-m",
        "unittest",
        "scripts.test_distribution_release",
        "scripts.test_verify_distribution",
    )


def publish_launcher(version, revision):
    tag = version + ".go.1"
    existing = remote_tag(tag)
    require(
        not existing or existing == revision, f"{tag} already points to another commit"
    )
    if not existing:
        run("sh", "scripts/verified_dev_run.sh", revision)
        subprocess.run(
            [
                "go",
                "test",
                "-count=1",
                "-run",
                "^TestPublishedRuntime$",
                "./internal/launcher",
            ],
            env={**os.environ, "TESSERA_CHECK_PUBLIC_RUNTIME": "1"},
            check=True,
        )
        run("git", "tag", "-a", tag, revision, "-m", "Tessera " + tag)
        run("git", "push", "origin", "refs/tags/" + tag)
    watch("verify-distribution.yml", tag, revision)


def main():
    require(not run("git", "status", "--porcelain"), "Start with a clean checkout")
    require(
        run("gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner")
        == REPO,
        "Wrong repository",
    )
    run("git", "fetch", "origin", "dev")
    revision = run("git", "rev-parse", "origin/dev")
    require(
        run("git", "rev-parse", "HEAD") == revision, "Run from the current dev revision"
    )
    version = re.search(
        r"^      version: (v\d+\.\d+\.\d+-alpha\.\d+)$",
        Path(".github/workflows/backend.yml").read_text(),
        re.MULTILINE,
    )[1]
    require(
        not os.environ.get("VERSION") or os.environ["VERSION"] == version,
        "VERSION differs from dev build",
    )
    if f'const runtimeVersion = "{version}"' in PINS.read_text():
        existing = remote_tag(version + ".go.1")
        if existing:
            watch("verify-distribution.yml", version + ".go.1", existing)
            return
        publish_launcher(version, revision)
        return
    watch("backend.yml", "dev", revision)
    entries = publish_runtime(version, revision)
    branch = "chore/launcher-" + version.replace(".", "-")
    folder = tempfile.mkdtemp(prefix="tessera-release-")
    if run("git", "branch", "--list", branch):
        require(
            run("git", "rev-parse", branch + "^") == revision,
            "Existing launcher branch has a different base",
        )
        run("git", "worktree", "add", folder, branch)
    else:
        run("git", "worktree", "add", "-b", branch, folder, revision)
    root = Path.cwd()
    try:
        os.chdir(folder)
        update_pins(version, revision, entries)
        run(
            "git",
            "add",
            "internal/launcher",
            "scripts/verify_distribution.py",
            "scripts/test_verify_distribution.py",
            "README.md",
            "docs/reference/cli.md",
        )
        title = f"chore(release): pin Tessera {version} for Go installation"
        if run("git", "status", "--porcelain"):
            run("git", "commit", "-m", title)
        run("git", "push", "origin", branch)
        pr = run(
            "gh",
            "pr",
            "list",
            "--head",
            branch,
            "--base",
            "dev",
            "--json",
            "url",
            "--jq",
            ".[0].url // empty",
        )
        if not pr:
            pr = run(
                "gh",
                "pr",
                "create",
                "--base",
                "dev",
                "--head",
                branch,
                "--title",
                title,
                "--body",
                f"Pin verified runtime-{version} from {revision}. Early alpha publication. Native trust and upgrade acceptance remain open.",
            )
    finally:
        os.chdir(root)
        if not run("git", "-C", folder, "status", "--porcelain"):
            run("git", "worktree", "remove", folder)
    finish_launcher(pr, branch, version)


def finish_launcher(pr, branch, version):
    root = Path.cwd()
    folder = tempfile.mkdtemp(prefix="tessera-launcher-")
    print(pr, flush=True)
    head = run("git", "rev-parse", branch)
    watch("backend.yml", branch, head)
    subprocess.run(
        ["gh", "pr", "checks", pr, "--watch", "--fail-fast", "--interval", "15"],
        check=True,
    )
    run(
        "gh",
        "pr",
        "merge",
        pr,
        "--merge",
        "--match-head-commit",
        head,
    )
    merged = run(
        "gh", "pr", "view", pr, "--json", "mergeCommit", "--jq", ".mergeCommit.oid"
    )
    run("git", "fetch", "origin", "dev")
    require(
        run("git", "rev-parse", "origin/dev") == merged, "dev changed during release"
    )
    watch("backend.yml", "dev", merged)
    run("git", "worktree", "add", "--detach", folder, merged)
    try:
        os.chdir(folder)
        publish_launcher(version, merged)
    finally:
        os.chdir(root)
        run("git", "worktree", "remove", folder)


if __name__ == "__main__":
    main()

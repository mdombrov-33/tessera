"""Build a relocatable personal runtime for the standalone installation tests."""

import argparse
import hashlib
import platform
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POSTGRES = "postgresql-17.12"
VECTOR = "pgvector-0.8.1"
PREFIX = Path("/opt/tessera/postgres")


def fetch(directory, url, digest):
    archive = directory / url.rsplit("/", 1)[-1]
    urllib.request.urlretrieve(url, archive)
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"Unexpected checksum for {archive.name}")
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as source:
            source.extractall(directory)
        return
    with tarfile.open(archive) as source:
        source.extractall(directory, filter="data")


def build_windows_database(work, destination):
    fetch(
        work,
        "https://get.enterprisedb.com/postgresql/postgresql-17.12-1-windows-x64-binaries.zip",
        "a2cd8a774389347b70be7748ac4a37ef43cb6ee539c5fc3e85ae264b15e4a04c",
    )
    pg = work / "pgsql"
    subprocess.run(
        ["nmake", "/F", "Makefile.win", "install", f"PGROOT={pg}"],
        cwd=work / VECTOR,
        check=True,
    )
    postgres = destination / "postgres"
    (postgres / "bin").mkdir(parents=True)
    for name in ("postgres.exe", "initdb.exe", "pg_ctl.exe"):
        shutil.copy2(pg / "bin" / name, postgres / "bin")
    for file in (pg / "bin").glob("*.dll"):
        shutil.copy2(file, postgres / "bin")
    shutil.copytree(pg / "share", postgres / "share")
    shutil.copytree(
        pg / "lib", postgres / "lib", ignore=shutil.ignore_patterns("*.lib", "pgxs")
    )
    shutil.copy2(work / VECTOR / "LICENSE", postgres / "pgvector-LICENSE")


def build_database(work, destination):
    fetch(
        work,
        "https://github.com/pgvector/pgvector/archive/refs/tags/v0.8.1.tar.gz",
        "a9094dfb85ccdde3cbb295f1086d4c71a20db1d26bf1d6c39f07a7d164033eb4",
    )
    if platform.system() == "Windows":
        build_windows_database(work, destination)
        return
    fetch(
        work,
        f"https://ftp.postgresql.org/pub/source/v17.12/{POSTGRES}.tar.bz2",
        "9cf136a703d8ee2f83465c43be4e9e8e7930c82b0bfba13be7e2537be769ac55",
    )
    pg = work / POSTGRES
    subprocess.run(
        [
            "./configure",
            f"--prefix={PREFIX}",
            "--without-icu",
            "--without-readline",
            "--without-zlib",
            "--disable-rpath",
            "CFLAGS=-O2",
        ],
        cwd=pg,
        check=True,
    )
    stage = work / "stage"
    # The install target alone can race generated headers on clean runners.
    subprocess.run(
        ["make", "-C", "src/backend", "generated-headers"], cwd=pg, check=True
    )
    subprocess.run(["make", "-j8"], cwd=pg, check=True)
    subprocess.run(["make", "install", f"DESTDIR={stage}"], cwd=pg, check=True)
    installed = stage / PREFIX.relative_to("/")
    subprocess.run(
        ["make", "-j8", "install", f"PG_CONFIG={installed}/bin/pg_config", "OPTFLAGS="],
        cwd=work / VECTOR,
        check=True,
    )
    # Only the server and its lifecycle tools are needed on the target machine.
    postgres = destination / "postgres"
    (postgres / "bin").mkdir(parents=True)
    for name in ("postgres", "initdb", "pg_ctl"):
        shutil.copy2(installed / "bin" / name, postgres / "bin")
    shutil.copytree(installed / "share", postgres / "share")
    shutil.copytree(
        installed / "lib", postgres / "lib", ignore=shutil.ignore_patterns("*.a")
    )
    shutil.copy2(pg / "COPYRIGHT", postgres)
    shutil.copy2(work / VECTOR / "LICENSE", postgres / "pgvector-LICENSE")
    if platform.system() == "Linux":
        # libpq is linked into initdb. Resolve the bundled copy at runtime.
        return
    initdb = postgres / "bin/initdb"
    subprocess.run(
        [
            "install_name_tool",
            "-change",
            PREFIX / "lib/libpq.5.dylib",
            "@executable_path/../lib/libpq.5.dylib",
            initdb,
        ],
        check=True,
    )
    subprocess.run(["codesign", "--force", "--sign", "-", initdb], check=True)


def build_backend(work, destination):
    backend = ROOT / "backend"
    python = Path(
        subprocess.check_output(
            ["uv", "python", "find", "--managed-python", "--no-project", "3.14.10"],
            text=True,
        ).strip()
    ).resolve()
    windows = platform.system() == "Windows"
    source = python.parent if windows else python.parent.parent
    shutil.copytree(source, destination / "python", symlinks=True)
    executable = "python.exe" if windows else "bin/python3.14"
    requirements = work / "requirements.txt"
    with requirements.open("wb") as output:
        subprocess.run(
            ["uv", "export", "--locked", "--no-dev", "--no-emit-project"],
            cwd=backend,
            stdout=output,
            check=True,
        )
    subprocess.run(
        [
            "uv",
            "pip",
            "install",
            "--require-hashes",
            "--python",
            destination / "python" / executable,
            "--target",
            destination / "packages",
            "-r",
            requirements,
        ],
        check=True,
    )
    shutil.copytree(
        backend / "src/tessera_backend",
        destination / "packages/tessera_backend",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copytree(
        backend / "migrations",
        destination / "migrations",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copy2(backend / "alembic.ini", destination)
    shutil.copy2(ROOT / "scripts/serve_personal.py", destination)
    subprocess.run(["bun", "run", "build"], cwd=ROOT / "frontend", check=True)
    shutil.copytree(ROOT / "frontend/dist", destination / "workbench")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output.resolve()
    if platform.system() not in {"Darwin", "Linux", "Windows"}:
        parser.error("Unsupported standalone builder")
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        parser.error("Choose a new output directory")
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        work = Path(directory)
        runtime = work / "runtime"
        build_backend(work, runtime)
        build_database(work, runtime)
        runtime.rename(output)


if __name__ == "__main__":
    main()

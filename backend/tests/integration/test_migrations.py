import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest
from psycopg import sql


def test_upgrade_initializes_pgvector_and_artifact_metadata() -> None:
    url = os.environ.get("TESSERA_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TESSERA_TEST_DATABASE_URL to a disposable PostgreSQL database")

    backend = Path(__file__).resolve().parents[2]
    database = "tessera_test_" + uuid.uuid4().hex
    parts = urlsplit(url)
    isolated_url = urlunsplit(
        (parts.scheme, parts.netloc, "/" + database, parts.query, parts.fragment)
    )
    env = os.environ | {"TESSERA_DATABASE_URL": isolated_url}
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database)))
        try:
            for action, revision in (
                ("upgrade", "head"),
                ("downgrade", "base"),
                ("upgrade", "head"),
            ):
                subprocess.run(
                    [sys.executable, "-m", "alembic", action, revision],
                    cwd=backend,
                    env=env,
                    check=True,
                )
                with psycopg.connect(isolated_url) as isolated:
                    exists = isolated.execute(
                        "SELECT to_regclass('public.artifacts') IS NOT NULL"
                    ).fetchone()
                    assert exists == (action == "upgrade",)
                    extension = isolated.execute(
                        "SELECT EXISTS (SELECT FROM pg_extension WHERE extname = 'vector')"
                    ).fetchone()
                    assert extension == (True,)
        finally:
            conn.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(database)))


def test_migration_fails_when_database_is_unavailable() -> None:
    backend = Path(__file__).resolve().parents[2]
    env = os.environ | {
        "TESSERA_DATABASE_URL": "postgresql://tessera:tessera_dev@127.0.0.1:1/unavailable"
    }
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=backend,
        env=env,
        capture_output=True,
        check=False,
    )
    assert result.returncode != 0


def test_failed_migration_rolls_back_and_can_be_retried(tmp_path: Path) -> None:
    url = os.environ.get("TESSERA_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TESSERA_TEST_DATABASE_URL to a disposable PostgreSQL database")

    backend = Path(__file__).resolve().parents[2]
    shutil.copy(backend / "alembic.ini", tmp_path / "alembic.ini")
    shutil.copytree(backend / "migrations", tmp_path / "migrations")
    migration = (
        tmp_path / "migrations" / "versions" / "90bdba8edef3_initialize_artifact_metadata_and_.py"
    )
    original = migration.read_text()
    marker = '    op.create_index("ix_artifacts_scope_id", "artifacts", ["scope_id"])'
    assert marker in original
    migration.write_text(original.replace(marker, marker + '\n    op.execute("SELECT 1 / 0")'))

    database = "tessera_test_" + uuid.uuid4().hex
    parts = urlsplit(url)
    isolated_url = urlunsplit(
        (parts.scheme, parts.netloc, "/" + database, parts.query, parts.fragment)
    )
    env = os.environ | {"TESSERA_DATABASE_URL": isolated_url}
    command = [
        sys.executable,
        "-m",
        "alembic",
        "-c",
        str(tmp_path / "alembic.ini"),
        "upgrade",
        "head",
    ]
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database)))
        try:
            failed = subprocess.run(command, cwd=backend, env=env, capture_output=True, check=False)
            assert failed.returncode != 0
            assert b"DivisionByZero" in failed.stderr
            with psycopg.connect(isolated_url) as isolated:
                assert isolated.execute("SELECT to_regclass('public.artifacts')").fetchone() == (
                    None,
                )

            migration.write_text(original)
            subprocess.run(command, cwd=backend, env=env, check=True)
            with psycopg.connect(isolated_url) as isolated:
                assert isolated.execute(
                    "SELECT to_regclass('public.artifacts') IS NOT NULL"
                ).fetchone() == (True,)
        finally:
            conn.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(database)))

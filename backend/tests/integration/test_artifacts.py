import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, delete, event
from sqlalchemy.exc import SQLAlchemyError

from tessera_backend.artifacts.models import Artifact
from tessera_backend.artifacts.store import ArtifactCommitUncertain, ArtifactStore


def test_authorized_artifact_round_trip(tmp_path: Path) -> None:
    url = os.environ.get("TESSERA_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TESSERA_TEST_DATABASE_URL to a migrated test database")
    engine = create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))
    store = ArtifactStore(engine, tmp_path, lambda scope, operation: scope == "project-a")
    artifact = store.put("project-a", b"hello evidence")
    try:
        assert store.get("project-a", artifact) == b"hello evidence"
        with pytest.raises(PermissionError):
            store.get("project-b", artifact)
        other_scope_store = ArtifactStore(engine, tmp_path, lambda scope, operation: True)
        with pytest.raises(FileNotFoundError):
            other_scope_store.get("project-b", artifact)
    finally:
        with engine.begin() as conn:
            conn.execute(delete(Artifact).where(Artifact.id == artifact))


def test_failed_metadata_write_cleans_up_content(tmp_path: Path) -> None:
    engine = create_engine(
        "postgresql+psycopg://tessera:tessera_dev@127.0.0.1:1/unavailable",
        connect_args={"connect_timeout": 1},
    )
    store = ArtifactStore(engine, tmp_path, lambda scope, operation: True)
    with pytest.raises(SQLAlchemyError):
        store.put("project-a", b"evidence")
    assert list(tmp_path.iterdir()) == []


def test_modified_content_is_rejected(tmp_path: Path) -> None:
    url = os.environ.get("TESSERA_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TESSERA_TEST_DATABASE_URL to a migrated test database")
    engine = create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))
    store = ArtifactStore(engine, tmp_path, lambda scope, operation: True)
    artifact = store.put("project-a", b"evidence")
    try:
        (tmp_path / artifact).write_bytes(b"tampered")
        with pytest.raises(OSError, match="integrity"):
            store.get("project-a", artifact)
    finally:
        with engine.begin() as conn:
            conn.execute(delete(Artifact).where(Artifact.id == artifact))


def test_unwritable_storage_rejects_artifact(tmp_path: Path) -> None:
    root = tmp_path / "not-a-directory"
    root.write_text("occupied")
    engine = create_engine("postgresql+psycopg://tessera:tessera_dev@127.0.0.1:1/unavailable")
    store = ArtifactStore(engine, root, lambda scope, operation: True)
    with pytest.raises(OSError):
        store.put("project-a", b"evidence")


def test_reconciliation_reports_missing_and_unreferenced_content(tmp_path: Path) -> None:
    url = os.environ.get("TESSERA_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TESSERA_TEST_DATABASE_URL to a migrated test database")
    engine = create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))
    store = ArtifactStore(engine, tmp_path, lambda scope, operation: True)
    artifact = store.put("project-a", b"evidence")
    try:
        (tmp_path / artifact).unlink()
        orphan = "20fc7d32-4847-4015-83d9-ec36dc1cefb1"
        (tmp_path / orphan).write_bytes(b"orphan")
        report = store.inspect_consistency()
        assert artifact in report.missing_content
        assert orphan in report.unreferenced_content
        assert (tmp_path / orphan).exists()
    finally:
        with engine.begin() as conn:
            conn.execute(delete(Artifact).where(Artifact.id == artifact))


def test_uncertain_commit_retains_content_and_reports_id(tmp_path: Path) -> None:
    url = os.environ.get("TESSERA_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TESSERA_TEST_DATABASE_URL to a migrated test database")
    engine = create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))
    store = ArtifactStore(engine, tmp_path, lambda scope, operation: True)

    def fail_commit(connection: object) -> None:
        raise OSError("simulated commit failure")

    event.listen(engine, "commit", fail_commit)
    try:
        with pytest.raises(ArtifactCommitUncertain) as error:
            store.put("project-a", b"evidence")
    finally:
        event.remove(engine, "commit", fail_commit)
    artifact = error.value.artifact_id
    assert (tmp_path / artifact).read_bytes() == b"evidence"
    assert artifact in store.inspect_consistency().unreferenced_content

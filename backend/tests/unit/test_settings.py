from pathlib import Path

import pytest
from pydantic import ValidationError

from tessera_backend.settings import backend_settings, database_settings, logging_settings


def test_explicit_env_file_and_environment_precedence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "local.env"
    path.write_text(
        "TESSERA_DATABASE_URL=postgresql://file:secret@localhost/db\nTESSERA_LOG_FORMAT=console\n"
    )
    monkeypatch.setenv("TESSERA_ENV_FILE", str(path))
    monkeypatch.setenv("TESSERA_DATABASE_URL", "postgresql://override:secret@localhost/db")
    settings = backend_settings()
    assert settings.database_url is not None
    assert settings.database_url.get_secret_value() == "postgresql://override:secret@localhost/db"
    assert settings.log_format == "console"
    assert database_settings().database_url == settings.database_url
    assert "secret" not in repr(settings)


def test_unselected_env_file_is_not_loaded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".env").write_text("TESSERA_DATABASE_URL=postgresql://example/db\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("TESSERA_ENV_FILE", raising=False)
    monkeypatch.delenv("TESSERA_DATABASE_URL", raising=False)
    assert database_settings().database_url is None


def test_invalid_logging_value_is_rejected_without_echoing_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TESSERA_LOG_LEVEL", "secret-invalid")
    with pytest.raises(ValidationError) as error:
        logging_settings()
    assert "secret-invalid" not in str(error.value)

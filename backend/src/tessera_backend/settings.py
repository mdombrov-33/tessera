import os
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TESSERA_", extra="ignore", hide_input_in_errors=True
    )
    database_url: SecretStr | None = None


class LoggingSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TESSERA_", extra="ignore", hide_input_in_errors=True
    )
    log_level: Literal["DEBUG", "INFO", "ERROR"] = "INFO"
    log_format: Literal["json", "console"] = "json"


class BackendSettings(DatabaseSettings, LoggingSettings):
    mode: Literal["personal", "shared"] = "personal"
    public_origin: str | None = None
    frontend_dist: Path | None = None


def env_file() -> str | None:
    """Only load a file explicitly selected by the operator."""
    return os.environ.get("TESSERA_ENV_FILE") or None


def database_settings() -> DatabaseSettings:
    return DatabaseSettings(_env_file=env_file())  # type: ignore[call-arg]


def logging_settings() -> LoggingSettings:
    return LoggingSettings(_env_file=env_file())  # type: ignore[call-arg]


def backend_settings() -> BackendSettings:
    return BackendSettings(_env_file=env_file())  # type: ignore[call-arg]

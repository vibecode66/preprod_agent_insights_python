"""
Centralised, externalized configuration.
Every secret / tuneable is read from environment variables so that
local.settings.json (dev) and Azure App Settings (prod) are the
single source of truth. No hard-coded credentials anywhere.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Optional


@dataclass(frozen=True)
class AzureOpenAISettings:
    endpoint: str = ""
    api_key: str = ""
    use_managed_identity: bool = False
    managed_identity_client_id: str = ""
    model: str = "gpt-4.1"
    api_version: str = "2024-12-01-preview"
    temperature: float = 0.0
    max_tokens: int = 2048


@dataclass(frozen=True)
class AzureSQLSettings:
    server: str = ""
    database: str = ""
    username: str = ""
    password: str = ""
    port: int = 1433
    driver: str = "ODBC Driver 18 for SQL Server"
    connection_timeout: int = 30
    query_timeout: int = 60

    @property
    def connection_string(self) -> str:
        return (
            f"DRIVER={{{self.driver}}};"
            f"SERVER={self.server},{self.port};"
            f"DATABASE={self.database};"
            f"UID={self.username};"
            f"PWD={self.password};"
            f"Encrypt=yes;TrustServerCertificate=no;"
            f"Connection Timeout={self.connection_timeout};"
        )


@dataclass(frozen=True)
class QuerySettings:
    max_result_rows: int = 50
    max_retry_attempts: int = 3
    min_result_rows: int = 1


@dataclass(frozen=True)
class LoggingSettings:
    level: str = "INFO"
    appinsights_key: Optional[str] = None


@dataclass(frozen=True)
class Settings:
    openai: AzureOpenAISettings = field(default_factory=AzureOpenAISettings)
    sql: AzureSQLSettings = field(default_factory=AzureSQLSettings)
    query: QuerySettings = field(default_factory=QuerySettings)
    logging: LoggingSettings = field(default_factory=LoggingSettings)
    prompts_dir: str = ""


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def _env_int(name: str, default: int = 0) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    prompts_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts")

    return Settings(
        openai=AzureOpenAISettings(
            endpoint=_env("AZURE_OPENAI_ENDPOINT"),
            api_key=_env("AZURE_OPENAI_API_KEY"),
            use_managed_identity=_env_bool("AZURE_OPENAI_USE_MANAGED_IDENTITY", False),
            managed_identity_client_id=(
                _env("AZURE_OPENAI_MANAGED_IDENTITY_CLIENT_ID") or _env("AZURE_CLIENT_ID")
            ),
            model=_env("AZURE_OPENAI_MODEL", "gpt-4.1"),
            api_version=_env("AZURE_OPENAI_API_VERSION", "2024-12-01-preview"),
        ),
        sql=AzureSQLSettings(
            server=_env("AZURE_SQL_SERVER"),
            database=_env("AZURE_SQL_DATABASE"),
            username=_env("AZURE_SQL_USERNAME"),
            password=_env("AZURE_SQL_PASSWORD"),
            port=_env_int("AZURE_SQL_PORT", 1433),
            driver=_env("AZURE_SQL_DRIVER", "ODBC Driver 18 for SQL Server"),
            connection_timeout=_env_int("AZURE_SQL_CONNECTION_TIMEOUT", 30),
            query_timeout=_env_int("AZURE_SQL_QUERY_TIMEOUT", 60),
        ),
        query=QuerySettings(
            max_result_rows=_env_int("SQL_MAX_RESULT_ROWS", 50),
            max_retry_attempts=_env_int("SQL_MAX_RETRY_ATTEMPTS", 3),
        ),
        logging=LoggingSettings(
            level=_env("LOG_LEVEL", "INFO"),
            appinsights_key=_env("APPINSIGHTS_INSTRUMENTATIONKEY") or None,
        ),
        prompts_dir=prompts_dir,
    )

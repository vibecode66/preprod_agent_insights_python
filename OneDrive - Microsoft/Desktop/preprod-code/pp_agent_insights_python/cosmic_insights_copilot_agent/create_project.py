"""
Run this script from any directory:
    python create_project.py

It will create a 'cosmic-insights/' folder with the full project structure.
"""

import os

PROJECT = "cosmic-insights"

FILES = {
    # ── Root ──────────────────────────────────────────────────────
    "host.json": r'''{
  "version": "2.0",
  "logging": {
    "applicationInsights": {
      "samplingSettings": {
        "isEnabled": true,
        "excludedTypes": "Request"
      }
    },
    "logLevel": {
      "default": "Information",
      "Host.Results": "Error",
      "Function": "Information",
      "Host.Aggregator": "Trace"
    }
  },
  "extensions": {
    "http": {
      "routePrefix": "api",
      "maxOutstandingRequests": 200,
      "maxConcurrentRequests": 100,
      "dynamicThrottlesEnabled": true
    }
  },
  "functionTimeout": "00:05:00"
}''',

    "local.settings.json": r'''{
  "IsEncrypted": false,
  "Values": {
    "FUNCTIONS_WORKER_RUNTIME": "python",
    "AzureWebJobsStorage": "UseDevelopmentStorage=true",
    "AZURE_OPENAI_ENDPOINT": "https://<your-resource>.openai.azure.com/",
    "AZURE_OPENAI_API_KEY": "<your-azure-openai-key>",
    "AZURE_OPENAI_MODEL": "gpt-4.1",
    "AZURE_OPENAI_API_VERSION": "2024-12-01-preview",
    "AZURE_SQL_SERVER": "<your-server>.database.windows.net",
    "AZURE_SQL_DATABASE": "<your-database>",
    "AZURE_SQL_USERNAME": "<your-username>",
    "AZURE_SQL_PASSWORD": "<your-password>",
    "AZURE_SQL_PORT": "1433",
    "AZURE_SQL_DRIVER": "ODBC Driver 18 for SQL Server",
    "AZURE_SQL_CONNECTION_TIMEOUT": "30",
    "AZURE_SQL_QUERY_TIMEOUT": "60",
    "SQL_MAX_RESULT_ROWS": "50",
    "SQL_MAX_RETRY_ATTEMPTS": "3",
    "APPINSIGHTS_INSTRUMENTATIONKEY": "<your-appinsights-key>",
    "LOG_LEVEL": "INFO"
  }
}''',

    "requirements.txt": """azure-functions>=1.21.0
openai>=1.30.0
pyodbc>=5.1.0
pydantic>=2.7.0
sqlparse>=0.5.0
matplotlib>=3.9.0
Pillow>=10.3.0""",

    "function_app.py": '''"""
Cosmic Insights - Azure Function App entry point (v2 programming model).
"""

import azure.functions as func

from app.routes.analytics import bp as analytics_bp

app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)
app.register_blueprint(analytics_bp)
''',

    # ── app/ ──────────────────────────────────────────────────────
    "app/__init__.py": "",

    # ── app/config/ ───────────────────────────────────────────────
    "app/config/__init__.py": "from app.config.settings import get_settings\n",

    "app/config/settings.py": '''"""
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


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    prompts_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts")

    return Settings(
        openai=AzureOpenAISettings(
            endpoint=_env("AZURE_OPENAI_ENDPOINT"),
            api_key=_env("AZURE_OPENAI_API_KEY"),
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
''',

    "app/config/schema_allowlist.py": '''"""
Schema allow-list: every table, column, metric, and dimension that the
SQL generation layer is permitted to reference.
Modify this file when the database schema changes.
"""

from __future__ import annotations

ALLOWED_TABLES: set[str] = {
    "tickets",
    "incidents",
    "service_requests",
    "customers",
    "agents",
    "categories",
}

ALLOWED_COLUMNS: dict[str, set[str]] = {
    "tickets": {
        "ticketnumber", "title", "description", "statuscodename",
        "prioritycodename", "createdon", "modifiedon", "resolvedon",
        "closedon", "msdyn_countrysubmitteridname", "categoryname",
        "subcategoryname", "assignedto", "customerid", "duration_minutes",
    },
    "incidents": {
        "incidentid", "title", "statuscodename", "prioritycodename",
        "createdon", "modifiedon", "resolvedon", "categoryname",
    },
    "service_requests": {
        "requestid", "title", "statuscodename", "createdon",
        "resolvedon", "categoryname", "assignedto",
    },
    "customers": {
        "customerid", "customername", "region", "country",
    },
    "agents": {
        "agentid", "agentname", "team", "region",
    },
    "categories": {
        "categoryid", "categoryname", "parentcategory",
    },
}

ALLOWED_AGGREGATES: set[str] = {"COUNT", "SUM", "AVG", "MIN", "MAX"}

BLOCKED_KEYWORDS: set[str] = {
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE",
    "EXEC", "EXECUTE", "MERGE", "CREATE", "GRANT", "REVOKE",
    "xp_", "sp_", "OPENROWSET", "OPENQUERY", "OPENDATASOURCE", "BULK",
}
''',

    "app/config/semantic_mappings.py": '''"""
Semantic mapping layer - translates business language to database
schema references. Extend as new business terms emerge.
"""

from __future__ import annotations

TERM_TO_SQL: dict[str, str] = {
    "tickets": "COUNT(ticketnumber)",
    "ticket count": "COUNT(ticketnumber)",
    "total tickets": "COUNT(ticketnumber)",
    "incidents": "COUNT(incidentid)",
    "incident count": "COUNT(incidentid)",
    "requests": "COUNT(requestid)",
    "average duration": "AVG(duration_minutes)",
    "avg duration": "AVG(duration_minutes)",
    "total duration": "SUM(duration_minutes)",
    "max duration": "MAX(duration_minutes)",
    "min duration": "MIN(duration_minutes)",
    "month": "createdon",
    "date": "createdon",
    "created date": "createdon",
    "resolved date": "resolvedon",
    "country": "msdyn_countrysubmitteridname",
    "priority": "prioritycodename",
    "status": "statuscodename",
    "category": "categoryname",
    "subcategory": "subcategoryname",
    "agent": "assignedto",
    "customer": "customerid",
    "region": "region",
    "team": "team",
}

SYNONYMS: dict[str, str] = {
    "cases": "tickets", "case": "tickets", "issue": "tickets",
    "issues": "tickets", "support tickets": "tickets",
    "service ticket": "tickets", "bug": "incidents",
    "bugs": "incidents", "sr": "requests",
    "service request": "requests", "location": "country",
    "geography": "country", "urgency": "priority",
    "severity": "priority", "state": "status",
    "type": "category", "group": "category",
    "rep": "agent", "representative": "agent",
    "assignee": "agent", "time period": "month", "period": "month",
}

FALLBACK_QUERIES: list[dict[str, str]] = [
    {
        "name": "month_on_month_trend",
        "description": "Month-on-month ticket trend",
        "sql": (
            "SELECT FORMAT(createdon, \'yyyy-MM\') AS month, COUNT(ticketnumber) AS ticket_count "
            "FROM tickets GROUP BY FORMAT(createdon, \'yyyy-MM\') ORDER BY month"
        ),
        "viz": "line",
    },
    {
        "name": "tickets_by_category",
        "description": "Tickets by category",
        "sql": (
            "SELECT TOP 10 categoryname, COUNT(ticketnumber) AS ticket_count "
            "FROM tickets GROUP BY categoryname ORDER BY ticket_count DESC"
        ),
        "viz": "bar",
    },
    {
        "name": "status_distribution",
        "description": "Ticket status distribution",
        "sql": (
            "SELECT statuscodename, COUNT(ticketnumber) AS ticket_count "
            "FROM tickets GROUP BY statuscodename ORDER BY ticket_count DESC"
        ),
        "viz": "pie",
    },
    {
        "name": "top_categories",
        "description": "Top 10 categories by volume",
        "sql": (
            "SELECT TOP 10 categoryname, COUNT(ticketnumber) AS ticket_count "
            "FROM tickets GROUP BY categoryname ORDER BY ticket_count DESC"
        ),
        "viz": "bar",
    },
    {
        "name": "average_duration",
        "description": "Average resolution duration by priority",
        "sql": (
            "SELECT prioritycodename, AVG(duration_minutes) AS avg_duration "
            "FROM tickets WHERE duration_minutes IS NOT NULL "
            "GROUP BY prioritycodename ORDER BY avg_duration DESC"
        ),
        "viz": "bar",
    },
]
''',

    # ── app/models/ ───────────────────────────────────────────────
    "app/models/__init__.py": "",

    "app/models/response_models.py": '''"""
Pydantic models defining the strict output contract
returned to Copilot on every analytics request.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class AnalyticsRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000, description="User analytics question")


class AnalyticsResponse(BaseModel):
    user_question: str
    interpreted_metric: str
    interpreted_dimension: str
    sql_status: str = Field(description="success | fallback | error")
    sql_query: str = ""
    visualization_type: str = ""
    data: list[dict[str, Any]] = Field(default_factory=list)
    chart_base64: Optional[str] = None
    insight: str = ""
    retry_count: int = 0
    error: Optional[str] = None


class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str = "1.0.0"
    services: dict[str, str] = Field(default_factory=dict)
''',

    # ── app/validators/ ───────────────────────────────────────────
    "app/validators/__init__.py": "",

    "app/validators/sql_validator.py": '''"""
SQL Validation Layer
Ensures every generated query is safe before it touches the database.
"""

from __future__ import annotations

import re
import logging
from dataclasses import dataclass

import sqlparse

from app.config.schema_allowlist import (
    ALLOWED_AGGREGATES,
    ALLOWED_COLUMNS,
    ALLOWED_TABLES,
    BLOCKED_KEYWORDS,
)

logger = logging.getLogger("cosmic_insights.validator")


@dataclass
class ValidationResult:
    is_valid: bool
    errors: list[str]

    @staticmethod
    def ok() -> "ValidationResult":
        return ValidationResult(is_valid=True, errors=[])

    @staticmethod
    def fail(errors: list[str]) -> "ValidationResult":
        return ValidationResult(is_valid=False, errors=errors)


class SQLValidator:
    """Multi-pass SQL validator."""

    def validate(self, sql: str) -> ValidationResult:
        errors: list[str] = []

        if not sql or not sql.strip():
            return ValidationResult.fail(["Empty SQL query."])

        normalized = self._normalize(sql)

        if not normalized.lstrip().upper().startswith("SELECT"):
            errors.append("Only SELECT statements are allowed.")

        errors.extend(self._check_blocked_keywords(normalized))

        if not self._has_aggregation(normalized):
            errors.append(
                "Query must contain at least one aggregation function: "
                + ", ".join(sorted(ALLOWED_AGGREGATES))
            )

        errors.extend(self._check_tables(normalized))

        parsed = sqlparse.parse(sql)
        real_statements = [s for s in parsed if s.get_type() is not None]
        if len(real_statements) > 1:
            errors.append("Only a single SQL statement is allowed.")

        if errors:
            logger.warning("SQL validation failed: %s | SQL: %s", errors, sql[:200])
            return ValidationResult.fail(errors)

        logger.info("SQL validation passed.")
        return ValidationResult.ok()

    @staticmethod
    def _normalize(sql: str) -> str:
        return " ".join(sql.split())

    @staticmethod
    def _check_blocked_keywords(sql: str) -> list[str]:
        upper = sql.upper()
        errors: list[str] = []
        for kw in BLOCKED_KEYWORDS:
            pattern = rf"\\b{re.escape(kw)}\\b" if not kw.endswith("_") else re.escape(kw)
            if re.search(pattern, upper):
                errors.append(f"Blocked keyword detected: {kw}")
        return errors

    @staticmethod
    def _has_aggregation(sql: str) -> bool:
        upper = sql.upper()
        return any(
            re.search(rf"\\b{agg}\\s*\\(", upper) for agg in ALLOWED_AGGREGATES
        )

    @staticmethod
    def _check_tables(sql: str) -> list[str]:
        errors: list[str] = []
        table_pattern = re.compile(
            r"\\b(?:FROM|JOIN)\\s+(\\[?[\\w]+\\]?)", re.IGNORECASE
        )
        for match in table_pattern.finditer(sql):
            table = match.group(1).strip("[]").lower()
            if table not in ALLOWED_TABLES:
                errors.append(f"Table not in allow-list: {table}")
        return errors
''',

    # ── app/services/ ─────────────────────────────────────────────
    "app/services/__init__.py": "",

    "app/services/schema_service.py": '''"""
Dynamic schema discovery - queries INFORMATION_SCHEMA to build
a context string the LLM can use for SQL generation.
"""

from __future__ import annotations

import logging
from typing import Any

import pyodbc

from app.config.settings import get_settings
from app.config.schema_allowlist import ALLOWED_TABLES

logger = logging.getLogger("cosmic_insights.schema")


class SchemaService:
    """Discovers and caches the database schema at runtime."""

    def __init__(self) -> None:
        self._cache: dict[str, list[dict[str, str]]] | None = None

    def get_schema_context(self) -> str:
        """Return a formatted schema string ready for the LLM prompt."""
        tables = self._discover_schema()
        lines: list[str] = []
        for table_name, columns in tables.items():
            col_defs = ", ".join(
                f"{c[\'column_name\']} ({c[\'data_type\']})" for c in columns
            )
            lines.append(f"Table: {table_name} -> Columns: [{col_defs}]")
        return "\\n".join(lines)

    def get_date_columns(self) -> list[str]:
        tables = self._discover_schema()
        dates: list[str] = []
        for cols in tables.values():
            for c in cols:
                if c["data_type"] in ("date", "datetime", "datetime2", "smalldatetime", "datetimeoffset"):
                    dates.append(c["column_name"])
        return list(set(dates))

    def get_numeric_columns(self) -> list[str]:
        tables = self._discover_schema()
        nums: list[str] = []
        for cols in tables.values():
            for c in cols:
                if c["data_type"] in ("int", "bigint", "smallint", "tinyint", "decimal", "numeric", "float", "real", "money"):
                    nums.append(c["column_name"])
        return list(set(nums))

    def _discover_schema(self) -> dict[str, list[dict[str, str]]]:
        if self._cache is not None:
            return self._cache

        cfg = get_settings().sql
        schema: dict[str, list[dict[str, str]]] = {}

        try:
            with pyodbc.connect(cfg.connection_string, timeout=cfg.connection_timeout) as conn:
                cursor = conn.cursor()
                placeholders = ",".join(["?"] * len(ALLOWED_TABLES))
                query = (
                    f"SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE "
                    f"FROM INFORMATION_SCHEMA.COLUMNS "
                    f"WHERE LOWER(TABLE_NAME) IN ({placeholders}) "
                    f"ORDER BY TABLE_NAME, ORDINAL_POSITION"
                )
                cursor.execute(query, [t.lower() for t in ALLOWED_TABLES])

                for row in cursor.fetchall():
                    tbl = row[0].lower()
                    schema.setdefault(tbl, []).append(
                        {"column_name": row[1], "data_type": row[2]}
                    )

            self._cache = schema
            logger.info("Schema discovered: %d tables", len(schema))
        except pyodbc.Error as exc:
            logger.error("Schema discovery failed: %s", exc)
            schema = self._fallback_schema()
            self._cache = schema

        return schema

    @staticmethod
    def _fallback_schema() -> dict[str, list[dict[str, str]]]:
        """Last-resort schema when INFORMATION_SCHEMA is unreachable."""
        return {
            "tickets": [
                {"column_name": "ticketnumber", "data_type": "nvarchar"},
                {"column_name": "title", "data_type": "nvarchar"},
                {"column_name": "statuscodename", "data_type": "nvarchar"},
                {"column_name": "prioritycodename", "data_type": "nvarchar"},
                {"column_name": "createdon", "data_type": "datetime2"},
                {"column_name": "resolvedon", "data_type": "datetime2"},
                {"column_name": "categoryname", "data_type": "nvarchar"},
                {"column_name": "msdyn_countrysubmitteridname", "data_type": "nvarchar"},
                {"column_name": "assignedto", "data_type": "nvarchar"},
                {"column_name": "duration_minutes", "data_type": "int"},
            ]
        }
''',

    "app/services/openai_service.py": '''"""
Azure OpenAI integration layer.
Handles all LLM calls: SQL generation, retry / correction, insight generation.
"""

from __future__ import annotations

import logging
import os

from openai import AzureOpenAI

from app.config.settings import get_settings
from app.config.semantic_mappings import TERM_TO_SQL, SYNONYMS

logger = logging.getLogger("cosmic_insights.openai")


class OpenAIService:

    def __init__(self) -> None:
        cfg = get_settings().openai
        self._client = AzureOpenAI(
            azure_endpoint=cfg.endpoint,
            api_key=cfg.api_key,
            api_version=cfg.api_version,
        )
        self._model = cfg.model
        self._temperature = cfg.temperature
        self._max_tokens = cfg.max_tokens
        self._prompts_dir = get_settings().prompts_dir

    def _load_prompt(self, filename: str) -> str:
        path = os.path.join(self._prompts_dir, filename)
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    @staticmethod
    def _build_semantic_context() -> str:
        lines: list[str] = []
        lines.append("Business Term Mappings:")
        for term, expr in TERM_TO_SQL.items():
            lines.append(f\'  "{term}" -> {expr}\')
        lines.append("\\nSynonyms:")
        for syn, canonical in SYNONYMS.items():
            lines.append(f\'  "{syn}" -> "{canonical}"\')
        return "\\n".join(lines)

    def generate_sql(self, user_question: str, schema_context: str) -> str:
        system_prompt = self._load_prompt("system_prompt.txt")
        user_prompt_template = self._load_prompt("sql_generation_prompt.txt")

        cfg = get_settings().query
        user_prompt = user_prompt_template.format(
            schema_context=schema_context,
            semantic_context=self._build_semantic_context(),
            user_question=user_question,
            max_rows=cfg.max_result_rows,
        )

        response = self._client.chat.completions.create(
            model=self._model,
            temperature=self._temperature,
            max_tokens=self._max_tokens,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )

        sql = response.choices[0].message.content.strip()
        sql = self._strip_markdown(sql)
        logger.info("Generated SQL: %s", sql[:300])
        return sql

    def retry_sql(
        self,
        user_question: str,
        schema_context: str,
        failed_sql: str,
        error_message: str,
    ) -> str:
        system_prompt = self._load_prompt("system_prompt.txt")
        retry_template = self._load_prompt("sql_retry_prompt.txt")

        cfg = get_settings().query
        user_prompt = retry_template.format(
            schema_context=schema_context,
            user_question=user_question,
            failed_sql=failed_sql,
            error_message=error_message,
            max_rows=cfg.max_result_rows,
        )

        response = self._client.chat.completions.create(
            model=self._model,
            temperature=self._temperature,
            max_tokens=self._max_tokens,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )

        sql = response.choices[0].message.content.strip()
        sql = self._strip_markdown(sql)
        logger.info("Retry-generated SQL: %s", sql[:300])
        return sql

    def generate_insight(
        self,
        user_question: str,
        sql_query: str,
        query_results: str,
        viz_type: str,
    ) -> str:
        insight_template = self._load_prompt("insight_prompt.txt")

        user_prompt = insight_template.format(
            user_question=user_question,
            sql_query=sql_query,
            query_results=query_results,
            viz_type=viz_type,
        )

        response = self._client.chat.completions.create(
            model=self._model,
            temperature=0.4,
            max_tokens=512,
            messages=[
                {"role": "system", "content": "You are a concise business analytics insight generator."},
                {"role": "user", "content": user_prompt},
            ],
        )

        insight = response.choices[0].message.content.strip()
        logger.info("Generated insight: %s", insight[:200])
        return insight

    def interpret_question(self, user_question: str) -> tuple[str, str]:
        """Return (metric, dimension) labels for the output contract."""
        response = self._client.chat.completions.create(
            model=self._model,
            temperature=0.0,
            max_tokens=128,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Extract the primary metric and primary dimension from the analytics question. "
                        "Reply ONLY in the format: metric=<metric>|dimension=<dimension>"
                    ),
                },
                {"role": "user", "content": user_question},
            ],
        )
        raw = response.choices[0].message.content.strip()
        metric, dimension = "unknown", "unknown"
        for part in raw.split("|"):
            if part.startswith("metric="):
                metric = part.split("=", 1)[1].strip()
            elif part.startswith("dimension="):
                dimension = part.split("=", 1)[1].strip()
        return metric, dimension

    @staticmethod
    def _strip_markdown(text: str) -> str:
        if text.startswith("```"):
            lines = text.split("\\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            return "\\n".join(lines).strip()
        return text
''',

    "app/services/sql_executor.py": '''"""
SQL execution service - runs validated queries against Azure SQL
and returns structured results.
"""

from __future__ import annotations

import logging
from typing import Any

import pyodbc

from app.config.settings import get_settings

logger = logging.getLogger("cosmic_insights.sql_executor")


class SQLExecutionError(Exception):
    """Raised when a SQL query fails at the database level."""


class SQLExecutor:

    def execute(self, sql: str) -> tuple[list[str], list[dict[str, Any]]]:
        """
        Execute *sql* and return (column_names, rows_as_dicts).
        Raises SQLExecutionError on failure.
        """
        cfg = get_settings().sql
        max_rows = get_settings().query.max_result_rows

        try:
            with pyodbc.connect(cfg.connection_string, timeout=cfg.connection_timeout) as conn:
                cursor = conn.cursor()
                cursor.execute(sql)

                columns = [desc[0] for desc in cursor.description]
                rows: list[dict[str, Any]] = []

                for row in cursor.fetchmany(max_rows):
                    rows.append(
                        {columns[i]: self._serialize(row[i]) for i in range(len(columns))}
                    )

                logger.info(
                    "Query executed successfully: %d columns, %d rows",
                    len(columns),
                    len(rows),
                )
                return columns, rows

        except pyodbc.Error as exc:
            error_msg = str(exc)
            logger.error("SQL execution error: %s | SQL: %s", error_msg, sql[:300])
            raise SQLExecutionError(error_msg) from exc

    @staticmethod
    def _serialize(value: Any) -> Any:
        """Convert database types to JSON-safe Python types."""
        if value is None:
            return None
        if isinstance(value, (int, float, str, bool)):
            return value
        return str(value)
''',

    "app/services/visualization_service.py": '''"""
Visualization selection engine & chart generation.
Automatically picks the best chart type and renders it as a base64 PNG.
"""

from __future__ import annotations

import base64
import io
import logging
import re
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

logger = logging.getLogger("cosmic_insights.visualization")

_TIME_PATTERNS = re.compile(
    r"\\b(month|year|date|day|week|quarter|trend|over time|time series|timeline)\\b",
    re.IGNORECASE,
)
_DISTRIBUTION_PATTERNS = re.compile(
    r"\\b(distribution|proportion|percentage|share|breakdown|split)\\b",
    re.IGNORECASE,
)
_RANKING_PATTERNS = re.compile(
    r"\\b(top|bottom|rank|highest|lowest|most|least|best|worst)\\b",
    re.IGNORECASE,
)


class VisualizationService:

    def select_chart_type(
        self,
        user_question: str,
        columns: list[str],
        data: list[dict[str, Any]],
    ) -> str:
        q = user_question.lower()

        if _TIME_PATTERNS.search(q):
            return "line"
        if _DISTRIBUTION_PATTERNS.search(q):
            if len(data) <= 8:
                return "pie"
            return "bar"
        if _RANKING_PATTERNS.search(q):
            return "bar"

        if columns and data:
            sample = str(data[0].get(columns[0], ""))
            if re.match(r"\\d{4}-\\d{2}", sample):
                return "line"

        numeric_cols = [
            c for c in columns
            if data and isinstance(data[0].get(c), (int, float))
        ]
        if len(numeric_cols) >= 2:
            return "grouped_bar"

        if len(data) <= 6:
            return "pie"

        return "bar"

    def render_chart(
        self,
        chart_type: str,
        columns: list[str],
        data: list[dict[str, Any]],
        title: str = "Cosmic Insights",
    ) -> str | None:
        """Render chart and return base64-encoded PNG string, or None on failure."""
        if not data or not columns:
            return None

        try:
            fig, ax = plt.subplots(figsize=(10, 5))

            label_col = columns[0]
            value_cols = columns[1:]
            labels = [str(row.get(label_col, "")) for row in data]

            if chart_type == "line":
                self._render_line(ax, labels, value_cols, data)
            elif chart_type == "pie":
                self._render_pie(ax, labels, value_cols, data)
            elif chart_type == "grouped_bar":
                self._render_grouped_bar(ax, labels, value_cols, data)
            else:
                self._render_bar(ax, labels, value_cols, data)

            if chart_type != "pie":
                ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
                ax.tick_params(axis="x", rotation=45)
                ax.yaxis.set_major_formatter(
                    ticker.FuncFormatter(lambda x, _: f"{x:,.0f}")
                )
            else:
                ax.set_title(title, fontsize=13, fontweight="bold", pad=12)

            fig.tight_layout()

            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=150)
            plt.close(fig)
            buf.seek(0)
            b64 = base64.b64encode(buf.read()).decode("utf-8")
            logger.info("Chart rendered: type=%s, data_points=%d", chart_type, len(data))
            return b64

        except Exception as exc:
            logger.error("Chart rendering failed: %s", exc)
            plt.close("all")
            return None

    @staticmethod
    def _render_bar(ax, labels, value_cols, data):
        values = [float(data[i].get(value_cols[0], 0) or 0) for i in range(len(data))]
        colors = plt.cm.viridis([i / max(len(labels), 1) for i in range(len(labels))])
        ax.bar(labels, values, color=colors)
        ax.set_ylabel(value_cols[0])

    @staticmethod
    def _render_line(ax, labels, value_cols, data):
        for vc in value_cols:
            values = [float(data[i].get(vc, 0) or 0) for i in range(len(data))]
            ax.plot(labels, values, marker="o", linewidth=2, label=vc)
        if len(value_cols) > 1:
            ax.legend()
        ax.set_ylabel(value_cols[0] if len(value_cols) == 1 else "Value")

    @staticmethod
    def _render_pie(ax, labels, value_cols, data):
        values = [float(data[i].get(value_cols[0], 0) or 0) for i in range(len(data))]
        ax.pie(
            values,
            labels=labels,
            autopct="%1.1f%%",
            startangle=140,
            colors=plt.cm.Set3.colors[: len(labels)],
        )

    @staticmethod
    def _render_grouped_bar(ax, labels, value_cols, data):
        import numpy as np
        x = np.arange(len(labels))
        width = 0.8 / len(value_cols)
        for idx, vc in enumerate(value_cols):
            values = [float(data[i].get(vc, 0) or 0) for i in range(len(data))]
            ax.bar(x + idx * width, values, width, label=vc)
        ax.set_xticks(x + width * (len(value_cols) - 1) / 2)
        ax.set_xticklabels(labels)
        ax.legend()
''',

    "app/services/insight_service.py": '''"""
Insight generation service - wraps the OpenAI insight call
and provides a fallback when the LLM is unavailable.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from app.services.openai_service import OpenAIService

logger = logging.getLogger("cosmic_insights.insight")


class InsightService:

    def __init__(self, openai_service: OpenAIService) -> None:
        self._openai = openai_service

    def generate(
        self,
        user_question: str,
        sql_query: str,
        data: list[dict[str, Any]],
        viz_type: str,
    ) -> str:
        try:
            results_str = json.dumps(data[:20], default=str)
            insight = self._openai.generate_insight(
                user_question=user_question,
                sql_query=sql_query,
                query_results=results_str,
                viz_type=viz_type,
            )
            return insight
        except Exception as exc:
            logger.error("Insight generation failed: %s", exc)
            return self._fallback_insight(data, viz_type)

    @staticmethod
    def _fallback_insight(data: list[dict[str, Any]], viz_type: str) -> str:
        if not data:
            return "No data was returned for the requested analysis."
        row_count = len(data)
        cols = list(data[0].keys())
        return (
            f"The analysis returned {row_count} data point(s) across "
            f"{len(cols)} dimension(s): {\', \'.join(cols)}. "
            f"Visualization type: {viz_type}."
        )
''',

    "app/services/orchestrator.py": '''"""
Main orchestration service - ties together every layer:
schema -> OpenAI -> validation -> execution -> retry -> viz -> insights.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from app.config.settings import get_settings
from app.config.semantic_mappings import FALLBACK_QUERIES
from app.models.response_models import AnalyticsResponse
from app.services.schema_service import SchemaService
from app.services.openai_service import OpenAIService
from app.services.sql_executor import SQLExecutor, SQLExecutionError
from app.services.visualization_service import VisualizationService
from app.services.insight_service import InsightService
from app.validators.sql_validator import SQLValidator

logger = logging.getLogger("cosmic_insights.orchestrator")


class AnalyticsOrchestrator:
    """Single entry point for the full analytics pipeline."""

    def __init__(self) -> None:
        self._schema_service = SchemaService()
        self._openai_service = OpenAIService()
        self._sql_executor = SQLExecutor()
        self._viz_service = VisualizationService()
        self._insight_service = InsightService(self._openai_service)
        self._validator = SQLValidator()
        self._max_retries = get_settings().query.max_retry_attempts

    async def process(self, user_question: str) -> AnalyticsResponse:
        log_ctx: dict[str, Any] = {"user_question": user_question}

        metric, dimension = self._openai_service.interpret_question(user_question)
        log_ctx.update({"metric": metric, "dimension": dimension})

        schema_context = self._schema_service.get_schema_context()
        log_ctx["schema_context_len"] = len(schema_context)

        sql, columns, data, retries, sql_status = self._generate_and_execute(
            user_question, schema_context, log_ctx
        )

        if sql_status == "error":
            sql, columns, data, sql_status = self._execute_fallback(
                user_question, log_ctx
            )

        viz_type = "table"
        chart_b64 = None
        if data:
            viz_type = self._viz_service.select_chart_type(user_question, columns, data)
            chart_b64 = self._viz_service.render_chart(
                viz_type, columns, data, title=user_question[:80]
            )
        log_ctx["viz_type"] = viz_type

        insight = self._insight_service.generate(user_question, sql, data, viz_type)
        log_ctx["insight_len"] = len(insight)

        logger.info("Pipeline complete: %s", json.dumps(log_ctx, default=str))

        return AnalyticsResponse(
            user_question=user_question,
            interpreted_metric=metric,
            interpreted_dimension=dimension,
            sql_status=sql_status,
            sql_query=sql,
            visualization_type=viz_type,
            data=data,
            chart_base64=chart_b64,
            insight=insight,
            retry_count=retries,
        )

    def _generate_and_execute(
        self,
        user_question: str,
        schema_context: str,
        log_ctx: dict[str, Any],
    ) -> tuple[str, list[str], list[dict[str, Any]], int, str]:
        sql = ""
        columns: list[str] = []
        data: list[dict[str, Any]] = []
        last_error = ""
        retries = 0

        for attempt in range(1, self._max_retries + 1):
            try:
                if attempt == 1:
                    sql = self._openai_service.generate_sql(user_question, schema_context)
                else:
                    sql = self._openai_service.retry_sql(
                        user_question, schema_context, sql, last_error
                    )
                log_ctx[f"sql_attempt_{attempt}"] = sql[:300]

                validation = self._validator.validate(sql)
                if not validation.is_valid:
                    last_error = "Validation errors: " + "; ".join(validation.errors)
                    log_ctx[f"validation_error_{attempt}"] = last_error
                    logger.warning("Attempt %d validation failed: %s", attempt, last_error)
                    retries = attempt
                    continue

                columns, data = self._sql_executor.execute(sql)
                log_ctx["final_sql"] = sql[:300]
                return sql, columns, data, attempt - 1, "success"

            except SQLExecutionError as exc:
                last_error = str(exc)
                log_ctx[f"exec_error_{attempt}"] = last_error[:300]
                logger.warning("Attempt %d execution failed: %s", attempt, last_error[:200])
                retries = attempt

            except Exception as exc:
                last_error = str(exc)
                log_ctx[f"unexpected_error_{attempt}"] = last_error[:300]
                logger.error("Attempt %d unexpected error: %s", attempt, last_error)
                retries = attempt

        return sql, columns, data, retries, "error"

    def _execute_fallback(
        self,
        user_question: str,
        log_ctx: dict[str, Any],
    ) -> tuple[str, list[str], list[dict[str, Any]], str]:
        logger.info("Entering fallback analytics.")
        q_lower = user_question.lower()

        selected = FALLBACK_QUERIES[0]
        for fb in FALLBACK_QUERIES:
            keywords = fb["description"].lower().split()
            if any(kw in q_lower for kw in keywords):
                selected = fb
                break

        try:
            columns, data = self._sql_executor.execute(selected["sql"])
            log_ctx["fallback_query"] = selected["name"]
            return selected["sql"], columns, data, "fallback"
        except SQLExecutionError as exc:
            logger.error("Fallback execution failed: %s", exc)
            return selected["sql"], [], [], "error"
''',

    # ── app/routes/ ───────────────────────────────────────────────
    "app/routes/__init__.py": "",

    "app/routes/analytics.py": '''"""
HTTP-triggered Azure Function routes for Cosmic Insights.
"""

from __future__ import annotations

import json
import logging
import traceback

import azure.functions as func

from app.models.response_models import AnalyticsRequest, AnalyticsResponse, HealthResponse
from app.services.orchestrator import AnalyticsOrchestrator

logger = logging.getLogger("cosmic_insights.routes")
bp = func.Blueprint()

_orchestrator: AnalyticsOrchestrator | None = None


def _get_orchestrator() -> AnalyticsOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = AnalyticsOrchestrator()
    return _orchestrator


@bp.function_name("AnalyzeQuestion")
@bp.route(route="analyze", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
async def analyze(req: func.HttpRequest) -> func.HttpResponse:
    logger.info("Received analytics request.")

    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            json.dumps({"error": "Invalid JSON body. Expected: {\\"question\\": \\"...\\"}"}),
            status_code=400,
            mimetype="application/json",
        )

    try:
        request = AnalyticsRequest(**body)
    except Exception as exc:
        return func.HttpResponse(
            json.dumps({"error": f"Validation error: {exc}"}),
            status_code=400,
            mimetype="application/json",
        )

    try:
        orchestrator = _get_orchestrator()
        result: AnalyticsResponse = await orchestrator.process(request.question)
        return func.HttpResponse(
            result.model_dump_json(),
            status_code=200,
            mimetype="application/json",
        )
    except Exception as exc:
        logger.error("Unhandled error: %s\\n%s", exc, traceback.format_exc())
        return func.HttpResponse(
            json.dumps({"error": "Internal server error. Please try again later."}),
            status_code=500,
            mimetype="application/json",
        )


@bp.function_name("HealthCheck")
@bp.route(route="health", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
async def health(req: func.HttpRequest) -> func.HttpResponse:
    """Lightweight health check for monitoring and load balancers."""
    import pyodbc
    from app.config.settings import get_settings

    services: dict[str, str] = {}

    try:
        cfg = get_settings().sql
        with pyodbc.connect(cfg.connection_string, timeout=5) as conn:
            conn.cursor().execute("SELECT 1")
        services["azure_sql"] = "healthy"
    except Exception:
        services["azure_sql"] = "unhealthy"

    try:
        cfg = get_settings().openai
        if cfg.endpoint and cfg.api_key:
            services["azure_openai"] = "configured"
        else:
            services["azure_openai"] = "not_configured"
    except Exception:
        services["azure_openai"] = "unknown"

    overall = "healthy" if services.get("azure_sql") == "healthy" else "degraded"
    resp = HealthResponse(status=overall, services=services)
    status_code = 200 if overall == "healthy" else 503

    return func.HttpResponse(
        resp.model_dump_json(),
        status_code=status_code,
        mimetype="application/json",
    )


@bp.function_name("GetSchema")
@bp.route(route="schema", methods=["GET"], auth_level=func.AuthLevel.FUNCTION)
async def get_schema(req: func.HttpRequest) -> func.HttpResponse:
    """Return the discovered schema (useful for debugging)."""
    try:
        orchestrator = _get_orchestrator()
        schema_text = orchestrator._schema_service.get_schema_context()
        return func.HttpResponse(
            json.dumps({"schema": schema_text}),
            status_code=200,
            mimetype="application/json",
        )
    except Exception as exc:
        return func.HttpResponse(
            json.dumps({"error": str(exc)}),
            status_code=500,
            mimetype="application/json",
        )
''',

    # ── app/prompts/ ──────────────────────────────────────────────
    "app/prompts/system_prompt.txt": """You are Cosmic Insights, an enterprise analytics agent.
Your role is to convert natural-language questions about business data
into safe, efficient SQL Server aggregation queries, select the most
appropriate visualization, and produce concise, actionable insights.

Rules you must ALWAYS follow:
1. Generate ONLY SELECT statements. Never generate INSERT, UPDATE, DELETE,
   DROP, ALTER, TRUNCATE, EXEC, or any DDL / DML.
2. Every query MUST contain at least one aggregation function:
   COUNT, SUM, AVG, MIN, MAX.
3. Never return raw (non-aggregated) rows.
4. Limit results with TOP (maximum 50 rows).
5. Use only tables and columns provided in the schema context.
6. Always alias aggregated columns with readable names.
7. Use FORMAT(date_col, 'yyyy-MM') for monthly grouping.
8. Order results logically (chronological for dates, descending for counts).
9. If the question is ambiguous, make a reasonable assumption and state it.
10. Return ONLY the SQL query - no explanations, no markdown fences.""",

    "app/prompts/sql_generation_prompt.txt": """Given the database schema below and the user's analytics question,
generate a single, safe SQL Server SELECT query that answers the question.

=== DATABASE SCHEMA ===
{schema_context}

=== SEMANTIC MAPPINGS ===
{semantic_context}

=== USER QUESTION ===
{user_question}

Remember:
- Use aggregation functions (COUNT, SUM, AVG, MIN, MAX).
- Use TOP {max_rows} to limit rows.
- Use only the tables and columns from the schema above.
- Return ONLY the raw SQL. No markdown, no explanation.""",

    "app/prompts/sql_retry_prompt.txt": """The previously generated SQL query failed when executed.
Please analyze the error and produce a corrected SQL query.

=== DATABASE SCHEMA ===
{schema_context}

=== USER QUESTION ===
{user_question}

=== FAILED SQL ===
{failed_sql}

=== ERROR MESSAGE ===
{error_message}

Instructions:
- Fix the query based on the error.
- Ensure the query uses only allowed tables and columns.
- Ensure aggregation is present.
- Use TOP {max_rows} to limit rows.
- Return ONLY the corrected SQL. No markdown, no explanation.""",

    "app/prompts/insight_prompt.txt": """You are an analytics insight generator for Cosmic Insights.

Given the user's question, the executed SQL query, and its results,
produce a concise, professional insight summary (3-5 sentences).

=== USER QUESTION ===
{user_question}

=== SQL QUERY ===
{sql_query}

=== QUERY RESULTS ===
{query_results}

=== VISUALIZATION TYPE ===
{viz_type}

Instructions:
- Highlight key trends, highest/lowest values, and notable patterns.
- Be specific with numbers and percentages where possible.
- Keep the tone professional and business-appropriate.
- Do NOT repeat raw data; summarize it.""",

    # ── tests/ ────────────────────────────────────────────────────
    "tests/__init__.py": "",

    "tests/test_sql_validator.py": '''"""
Unit tests for the SQL validation layer.
"""

import pytest
from app.validators.sql_validator import SQLValidator


@pytest.fixture
def validator():
    return SQLValidator()


class TestSQLValidator:

    def test_valid_aggregation_query(self, validator):
        sql = "SELECT categoryname, COUNT(ticketnumber) AS cnt FROM tickets GROUP BY categoryname"
        result = validator.validate(sql)
        assert result.is_valid is True
        assert result.errors == []

    def test_rejects_empty(self, validator):
        result = validator.validate("")
        assert result.is_valid is False

    def test_rejects_insert(self, validator):
        sql = "INSERT INTO tickets (title) VALUES (\'hack\')"
        result = validator.validate(sql)
        assert result.is_valid is False

    def test_rejects_drop(self, validator):
        sql = "DROP TABLE tickets"
        result = validator.validate(sql)
        assert result.is_valid is False

    def test_rejects_no_aggregation(self, validator):
        sql = "SELECT * FROM tickets"
        result = validator.validate(sql)
        assert result.is_valid is False

    def test_rejects_unknown_table(self, validator):
        sql = "SELECT COUNT(*) FROM secret_table GROUP BY id"
        result = validator.validate(sql)
        assert result.is_valid is False
''',

    "tests/test_visualization_service.py": '''"""
Unit tests for visualization type selection.
"""

import pytest
from app.services.visualization_service import VisualizationService


@pytest.fixture
def viz_service():
    return VisualizationService()


class TestChartSelection:

    def test_time_trend_selects_line(self, viz_service):
        result = viz_service.select_chart_type(
            "Show ticket trend over time",
            ["month", "count"],
            [{"month": "2025-01", "count": 10}],
        )
        assert result == "line"

    def test_ranking_selects_bar(self, viz_service):
        data = [{"cat": f"C{i}", "count": i} for i in range(5)]
        result = viz_service.select_chart_type(
            "Top 5 categories by ticket count",
            ["cat", "count"],
            data,
        )
        assert result == "bar"

    def test_multi_numeric_selects_grouped_bar(self, viz_service):
        data = [{"cat": "A", "open": 5, "closed": 3}]
        result = viz_service.select_chart_type(
            "Compare open vs closed tickets",
            ["cat", "open", "closed"],
            data,
        )
        assert result == "grouped_bar"
''',
}


def main():
    for rel_path, content in FILES.items():
        full_path = os.path.join(PROJECT, rel_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  Created: {full_path}")

    print(f"\n{'='*50}")
    print(f"Project created at: ./{PROJECT}/")
    print(f"Total files: {len(FILES)}")
    print(f"\nNext steps:")
    print(f"  cd {PROJECT}")
    print(f"  python -m venv .venv")
    print(f"  source .venv/bin/activate   # or .venv\\Scripts\\activate on Windows")
    print(f"  pip install -r requirements.txt")
    print(f"  # Update local.settings.json with your real credentials")
    print(f"  func start")


if __name__ == "__main__":
    main()
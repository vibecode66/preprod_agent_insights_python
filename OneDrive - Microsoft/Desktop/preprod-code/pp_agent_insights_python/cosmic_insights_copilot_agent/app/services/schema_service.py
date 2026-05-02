"""
Dynamic schema discovery – queries INFORMATION_SCHEMA to build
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

    # ── public ────────────────────────────────────────────────────
    def get_schema_context(self) -> str:
        """Return a formatted schema string ready for the LLM prompt."""
        tables = self._discover_schema()
        lines: list[str] = []
        for table_name, columns in tables.items():
            col_defs = ", ".join(
                f"{c['column_name']} ({c['data_type']})" for c in columns
            )
            lines.append(f"Table: {table_name} → Columns: [{col_defs}]")
        return "\n".join(lines)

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

    # ── private ───────────────────────────────────────────────────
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
            # Return a minimal hard-coded fallback so the agent isn't completely blind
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
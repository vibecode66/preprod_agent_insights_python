"""
SQL execution service – runs validated queries against Azure SQL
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

    # ── helpers ─────────────────────────────��─────────────────────
    @staticmethod
    def _serialize(value: Any) -> Any:
        """Convert database types to JSON-safe Python types."""
        if value is None:
            return None
        if isinstance(value, (int, float, str, bool)):
            return value
        # datetime, Decimal, etc.
        return str(value)
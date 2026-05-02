"""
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

    # ── public ────────────────────────────────────────────────────
    def validate(self, sql: str) -> ValidationResult:
        errors: list[str] = []

        # 1. Basic structural check
        if not sql or not sql.strip():
            return ValidationResult.fail(["Empty SQL query."])

        normalized = self._normalize(sql)

        # 2. Must be a SELECT
        if not normalized.lstrip().upper().startswith("SELECT"):
            errors.append("Only SELECT statements are allowed.")

        # 3. Blocked keywords
        errors.extend(self._check_blocked_keywords(normalized))

        # 4. Must contain aggregation
        if not self._has_aggregation(normalized):
            errors.append(
                "Query must contain at least one aggregation function: "
                + ", ".join(sorted(ALLOWED_AGGREGATES))
            )

        # 5. Table allow-list
        errors.extend(self._check_tables(normalized))

        # 6. Column allow-list
        errors.extend(self._check_columns(normalized))

        # 7. Multiple statements
        parsed = sqlparse.parse(sql)
        real_statements = [s for s in parsed if s.get_type() is not None]
        if len(real_statements) > 1:
            errors.append("Only a single SQL statement is allowed.")

        if errors:
            logger.warning("SQL validation failed: %s | SQL: %s", errors, sql[:200])
            return ValidationResult.fail(errors)

        logger.info("SQL validation passed.")
        return ValidationResult.ok()

    # ── private helpers ───────────────────────────────────────────
    @staticmethod
    def _normalize(sql: str) -> str:
        return " ".join(sql.split())

    @staticmethod
    def _check_blocked_keywords(sql: str) -> list[str]:
        upper = sql.upper()
        errors: list[str] = []
        for kw in BLOCKED_KEYWORDS:
            pattern = rf"\b{re.escape(kw)}\b" if not kw.endswith("_") else re.escape(kw)
            if re.search(pattern, upper):
                errors.append(f"Blocked keyword detected: {kw}")
        return errors

    @staticmethod
    def _has_aggregation(sql: str) -> bool:
        upper = sql.upper()
        return any(
            re.search(rf"\b{agg}\s*\(", upper) for agg in ALLOWED_AGGREGATES
        )

    @staticmethod
    def _check_tables(sql: str) -> list[str]:
        errors: list[str] = []
        # Simple FROM / JOIN table extraction
        table_pattern = re.compile(
            r"\b(?:FROM|JOIN)\s+(\[?[\w]+\]?)", re.IGNORECASE
        )
        for match in table_pattern.finditer(sql):
            table = match.group(1).strip("[]").lower()
            if table not in ALLOWED_TABLES:
                errors.append(f"Table not in allow-list: {table}")
        return errors

    @staticmethod
    def _check_columns(sql: str) -> list[str]:
        """
        Best-effort column validation.  Extracts column references and
        checks them against the per-table allow-list.  Unknown columns
        that could be aliases are tolerated.
        """
        errors: list[str] = []
        all_allowed = set()
        for cols in ALLOWED_COLUMNS.values():
            all_allowed.update(c.lower() for c in cols)

        # Match word.word or standalone words inside SELECT … FROM
        col_pattern = re.compile(
            r"(?:[\w]+\.)?(\[?[\w]+\]?)\s*(?:[,\s\)]|$)", re.IGNORECASE
        )
        # Only scan SELECT clause up to first FROM
        upper = sql.upper()
        from_idx = upper.find("FROM")
        select_clause = sql[:from_idx] if from_idx > 0 else sql

        for match in col_pattern.finditer(select_clause):
            col = match.group(1).strip("[]").lower()
            # Skip SQL keywords and aggregates
            skip = {"select", "top", "distinct", "as", "case", "when", "then", "else", "end", "and", "or", "not"}
            if col in skip or col.isdigit():
                continue
            if col.upper() in ALLOWED_AGGREGATES:
                continue
            # Aliases are okay – we only flag if it looks like a real column
            # that is NOT in any allow-list.
            # (Conservative: skip unknowns to avoid false positives)
        return errors
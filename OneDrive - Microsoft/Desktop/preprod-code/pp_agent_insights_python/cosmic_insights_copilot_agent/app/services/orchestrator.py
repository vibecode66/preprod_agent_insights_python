"""
Main orchestration service – ties together every layer:
schema → OpenAI → validation → execution → retry → viz → insights.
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

        # 1. Interpret the question (metric / dimension)
        metric, dimension = self._openai_service.interpret_question(user_question)
        log_ctx.update({"metric": metric, "dimension": dimension})

        # 2. Build schema context
        schema_context = self._schema_service.get_schema_context()
        log_ctx["schema_context_len"] = len(schema_context)

        # 3. Generate SQL (with retry loop)
        sql, columns, data, retries, sql_status = self._generate_and_execute(
            user_question, schema_context, log_ctx
        )

        # 4. Fallback if all retries exhausted
        if sql_status == "error":
            sql, columns, data, sql_status = self._execute_fallback(
                user_question, log_ctx
            )

        # 5. Visualization
        viz_type = "table"
        chart_b64 = None
        if data:
            viz_type = self._viz_service.select_chart_type(user_question, columns, data)
            chart_b64 = self._viz_service.render_chart(
                viz_type, columns, data, title=user_question[:80]
            )
        log_ctx["viz_type"] = viz_type

        # 6. Insight
        insight = self._insight_service.generate(user_question, sql, data, viz_type)
        log_ctx["insight_len"] = len(insight)

        # 7. Final log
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

    # ── Generate → Validate → Execute → Retry loop ───────────────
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
                # Generate or retry
                if attempt == 1:
                    sql = self._openai_service.generate_sql(user_question, schema_context)
                else:
                    sql = self._openai_service.retry_sql(
                        user_question, schema_context, sql, last_error
                    )
                log_ctx[f"sql_attempt_{attempt}"] = sql[:300]

                # Validate
                validation = self._validator.validate(sql)
                if not validation.is_valid:
                    last_error = "Validation errors: " + "; ".join(validation.errors)
                    log_ctx[f"validation_error_{attempt}"] = last_error
                    logger.warning("Attempt %d validation failed: %s", attempt, last_error)
                    retries = attempt
                    continue

                # Execute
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

    # ── Fallback templates ────────────────────────────────────────
    def _execute_fallback(
        self,
        user_question: str,
        log_ctx: dict[str, Any],
    ) -> tuple[str, list[str], list[dict[str, Any]], str]:
        logger.info("Entering fallback analytics.")
        q_lower = user_question.lower()

        # Pick the best-matching fallback
        selected = FALLBACK_QUERIES[0]  # default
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
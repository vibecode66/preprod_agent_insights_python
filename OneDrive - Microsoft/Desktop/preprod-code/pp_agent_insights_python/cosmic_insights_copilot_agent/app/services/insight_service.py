"""
Insight generation service – wraps the OpenAI insight call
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
            f"{len(cols)} dimension(s): {', '.join(cols)}. "
            f"Visualization type: {viz_type}."
        )
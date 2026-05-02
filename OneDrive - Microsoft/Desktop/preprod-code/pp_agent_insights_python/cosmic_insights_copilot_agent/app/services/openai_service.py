"""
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
        if cfg.use_managed_identity:
            try:
                from azure.identity import DefaultAzureCredential, get_bearer_token_provider
            except ImportError as exc:
                raise RuntimeError(
                    "Managed identity auth requested but azure-identity is not installed."
                ) from exc

            credential_kwargs: dict[str, str] = {}
            if cfg.managed_identity_client_id:
                credential_kwargs["managed_identity_client_id"] = cfg.managed_identity_client_id

            credential = DefaultAzureCredential(**credential_kwargs)
            token_provider = get_bearer_token_provider(
                credential, "https://cognitiveservices.azure.com/.default"
            )
            self._client = AzureOpenAI(
                azure_endpoint=cfg.endpoint,
                azure_ad_token_provider=token_provider,
                api_version=cfg.api_version,
            )
        else:
            self._client = AzureOpenAI(
                azure_endpoint=cfg.endpoint,
                api_key=cfg.api_key,
                api_version=cfg.api_version,
            )
        self._model = cfg.model
        self._temperature = cfg.temperature
        self._max_tokens = cfg.max_tokens
        self._prompts_dir = get_settings().prompts_dir

    # ── prompt helpers ────────────────────────────────────────────
    def _load_prompt(self, filename: str) -> str:
        path = os.path.join(self._prompts_dir, filename)
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    @staticmethod
    def _build_semantic_context() -> str:
        lines: list[str] = []
        lines.append("Business Term Mappings:")
        for term, expr in TERM_TO_SQL.items():
            lines.append(f'  "{term}" → {expr}')
        lines.append("\nSynonyms:")
        for syn, canonical in SYNONYMS.items():
            lines.append(f'  "{syn}" → "{canonical}"')
        return "\n".join(lines)

    # ── SQL generation ────────────────────────────────────────────
    def generate_sql(
        self,
        user_question: str,
        schema_context: str,
    ) -> str:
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
        # Strip markdown fences if present
        sql = self._strip_markdown(sql)
        logger.info("Generated SQL: %s", sql[:300])
        return sql

    # ── SQL retry / correction ────────────────────────────────────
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

    # ── Insight generation ────────────────────────────────────────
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
                {
                    "role": "system",
                    "content": "You are a concise business analytics insight generator.",
                },
                {"role": "user", "content": user_prompt},
            ],
        )

        insight = response.choices[0].message.content.strip()
        logger.info("Generated insight: %s", insight[:200])
        return insight

    # ── query interpretation (metric + dimension) ─────────────────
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

    # ── utils ─────────────────────────────────────────────────────
    @staticmethod
    def _strip_markdown(text: str) -> str:
        if text.startswith("```"):
            lines = text.split("\n")
            # Remove first and last lines if they are fences
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            return "\n".join(lines).strip()
        return text

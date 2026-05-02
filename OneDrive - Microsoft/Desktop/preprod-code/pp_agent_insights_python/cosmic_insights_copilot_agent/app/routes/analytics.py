"""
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

# Singleton orchestrator (cold-start optimised)
_orchestrator: AnalyticsOrchestrator | None = None


def _get_orchestrator() -> AnalyticsOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = AnalyticsOrchestrator()
    return _orchestrator


# ── POST /api/analyze ────────────────────────────────────────────
@bp.function_name("AnalyzeQuestion")
@bp.route(route="analyze", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
async def analyze(req: func.HttpRequest) -> func.HttpResponse:
    logger.info("Received analytics request.")

    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            json.dumps({"error": "Invalid JSON body. Expected: {\"question\": \"...\"}"}),
            status_code=400,
            mimetype="application/json",
        )

    # Validate request
    try:
        request = AnalyticsRequest(**body)
    except Exception as exc:
        return func.HttpResponse(
            json.dumps({"error": f"Validation error: {exc}"}),
            status_code=400,
            mimetype="application/json",
        )

    # Process
    try:
        orchestrator = _get_orchestrator()
        result: AnalyticsResponse = await orchestrator.process(request.question)
        return func.HttpResponse(
            result.model_dump_json(),
            status_code=200,
            mimetype="application/json",
        )
    except Exception as exc:
        logger.error("Unhandled error: %s\n%s", exc, traceback.format_exc())
        return func.HttpResponse(
            json.dumps({"error": "Internal server error. Please try again later."}),
            status_code=500,
            mimetype="application/json",
        )


# ── GET /api/health ──────────────────────────────────────────────
@bp.function_name("HealthCheck")
@bp.route(route="health", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
async def health(req: func.HttpRequest) -> func.HttpResponse:
    """Lightweight health check for monitoring and load balancers."""
    import pyodbc
    from app.config.settings import get_settings

    services: dict[str, str] = {}

    # Check DB connectivity
    try:
        cfg = get_settings().sql
        with pyodbc.connect(cfg.connection_string, timeout=5) as conn:
            conn.cursor().execute("SELECT 1")
        services["azure_sql"] = "healthy"
    except Exception:
        services["azure_sql"] = "unhealthy"

    # Check OpenAI reachability
    try:
        cfg = get_settings().openai
        has_auth = cfg.api_key or cfg.use_managed_identity
        if cfg.endpoint and has_auth:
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


# ── GET /api/schema ──────────────────────────────────────────────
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

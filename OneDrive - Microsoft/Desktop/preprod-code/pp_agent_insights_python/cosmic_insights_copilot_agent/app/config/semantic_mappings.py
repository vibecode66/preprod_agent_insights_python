"""
Semantic mapping layer – translates business language to database
schema references.  Extend as new business terms emerge.
"""

from __future__ import annotations

# Business term → SQL expression / column
TERM_TO_SQL: dict[str, str] = {
    # ── Metrics ─────────────────────────────────────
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

    # ── Dimensions ────────────────���─────────────────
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

# Synonyms → canonical business term (for fuzzy matching)
SYNONYMS: dict[str, str] = {
    "cases": "tickets",
    "case": "tickets",
    "issue": "tickets",
    "issues": "tickets",
    "support tickets": "tickets",
    "service ticket": "tickets",
    "bug": "incidents",
    "bugs": "incidents",
    "sr": "requests",
    "service request": "requests",
    "location": "country",
    "geography": "country",
    "urgency": "priority",
    "severity": "priority",
    "state": "status",
    "type": "category",
    "group": "category",
    "rep": "agent",
    "representative": "agent",
    "assignee": "agent",
    "time period": "month",
    "period": "month",
}

# ── Fallback analytics templates ───────────────────────────────────
FALLBACK_QUERIES: list[dict[str, str]] = [
    {
        "name": "month_on_month_trend",
        "description": "Month-on-month ticket trend",
        "sql": (
            "SELECT FORMAT(createdon, 'yyyy-MM') AS month, COUNT(ticketnumber) AS ticket_count "
            "FROM tickets GROUP BY FORMAT(createdon, 'yyyy-MM') ORDER BY month"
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
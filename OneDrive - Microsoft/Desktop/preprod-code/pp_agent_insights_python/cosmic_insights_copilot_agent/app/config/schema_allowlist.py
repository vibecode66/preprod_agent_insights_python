"""
Schema allow-list: every table, column, metric, and dimension that the
SQL generation layer is permitted to reference.

Modify this file when the database schema changes.
"""

from __future__ import annotations

# ── Allowed tables ──────────────────────────────────────────────────
ALLOWED_TABLES: set[str] = {
    "tickets",
    "incidents",
    "service_requests",
    "customers",
    "agents",
    "categories",
}

# ── Allowed columns per table ──────────────────────────────────────
ALLOWED_COLUMNS: dict[str, set[str]] = {
    "tickets": {
        "ticketnumber",
        "title",
        "description",
        "statuscodename",
        "prioritycodename",
        "createdon",
        "modifiedon",
        "resolvedon",
        "closedon",
        "msdyn_countrysubmitteridname",
        "categoryname",
        "subcategoryname",
        "assignedto",
        "customerid",
        "duration_minutes",
    },
    "incidents": {
        "incidentid",
        "title",
        "statuscodename",
        "prioritycodename",
        "createdon",
        "modifiedon",
        "resolvedon",
        "categoryname",
    },
    "service_requests": {
        "requestid",
        "title",
        "statuscodename",
        "createdon",
        "resolvedon",
        "categoryname",
        "assignedto",
    },
    "customers": {
        "customerid",
        "customername",
        "region",
        "country",
    },
    "agents": {
        "agentid",
        "agentname",
        "team",
        "region",
    },
    "categories": {
        "categoryid",
        "categoryname",
        "parentcategory",
    },
}

# ── Allowed aggregate functions ────────────────────────────────────
ALLOWED_AGGREGATES: set[str] = {"COUNT", "SUM", "AVG", "MIN", "MAX"}

# ── Blocked SQL keywords (destructive / unsafe) ───────────────────
BLOCKED_KEYWORDS: set[str] = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "TRUNCATE",
    "EXEC",
    "EXECUTE",
    "MERGE",
    "CREATE",
    "GRANT",
    "REVOKE",
    "xp_",
    "sp_",
    "OPENROWSET",
    "OPENQUERY",
    "OPENDATASOURCE",
    "BULK",
}
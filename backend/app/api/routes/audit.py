"""Audit trail API — GET /api/audit endpoint."""

from fastapi import APIRouter, Query

from app.tools.audit import audit_logger

router = APIRouter()


@router.get("/api/audit")
async def get_audit_trail(
    tier: str | None = Query(None, description="Filter by tier: C, B, A, S"),
    service: str | None = Query(None, description="Filter by service: google, github"),
    limit: int = Query(50, ge=1, le=200, description="Max entries to return"),
):
    """Get the audit trail with optional filters.

    Returns a JSON array of all logged actions with risk classifications
    and redacted PII.
    """
    entries = audit_logger.get_entries(tier=tier, service=service, limit=limit)
    return {"entries": entries, "total": audit_logger.count}


@router.get("/api/audit/stats")
async def get_audit_stats():
    """Get aggregate audit statistics.

    Returns counts by tier, by service, and total.
    """
    return audit_logger.get_stats()

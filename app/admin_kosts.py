"""Read-only admin listing endpoints, always using the caller's JWT/RLS context."""

from __future__ import annotations

import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.admin_auth import get_admin_context
from app.auth import AuthenticatedContext
from app.kosts import PUBLIC_KOST_COLUMNS

logger = logging.getLogger("carikostkita_api.admin_kosts")
router = APIRouter(prefix="/api/v1/admin/kosts", tags=["admin-kosts"])


def _unavailable() -> HTTPException:
    logger.warning("Supabase admin kost query failed")
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"detail": "Admin kost data is temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
    )


@router.get("")
def list_admin_kosts(
    context: AuthenticatedContext = Depends(get_admin_context),
    q: str | None = Query(default=None, max_length=100),
    verification_status: Literal["PENDING", "APPROVED", "REJECTED", "REVISION_REQUIRED"] | None = None,
    status_filter: str | None = Query(default=None, alias="status", max_length=40),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List moderation records visible to the verified admin through Supabase RLS."""

    query = context.database.table("kosts").select(PUBLIC_KOST_COLUMNS)
    if verification_status:
        query = query.eq("verification_status", verification_status)
    if status_filter:
        query = query.eq("status", status_filter.strip())
    if q and q.strip():
        keyword = q.strip().replace("%", "\\%").replace("_", "\\_")
        query = query.ilike("name", f"%{keyword}%")
    start = (page - 1) * page_size
    try:
        rows = query.order("created_at", desc=True).range(start, start + page_size).execute().data or []
    except Exception as exc:
        raise _unavailable() from exc
    has_more = len(rows) > page_size
    return {
        "data": rows[:page_size],
        "pagination": {"page": page, "page_size": page_size, "has_more": has_more},
    }


@router.get("/{kost_id}")
def read_admin_kost(
    kost_id: str,
    context: AuthenticatedContext = Depends(get_admin_context),
) -> dict[str, Any]:
    """Read one moderation record, bounded by both admin role and Supabase RLS."""

    try:
        rows = (
            context.database.table("kosts")
            .select(PUBLIC_KOST_COLUMNS)
            .eq("id", kost_id)
            .limit(1)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc
    if not rows:
        raise HTTPException(status_code=404, detail="Kost not found.")
    return {"data": rows[0]}

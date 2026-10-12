"""Read-only admin advertisement inventory using admin JWT and Supabase RLS."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.admin_auth import get_admin_management_context
from app.auth import AuthenticatedContext

logger = logging.getLogger("carikostkita_api.admin_ads")
router = APIRouter(prefix="/api/v1/admin/ads", tags=["admin-ads"])
ADMIN_AD_COLUMNS = "id,title,image_url,target_url,start_date,end_date,is_active,impressions,clicks,created_at,updated_at"


def _unavailable() -> HTTPException:
    logger.warning("Supabase admin ads query failed")
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"detail": "Advertisement data is temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
    )


@router.get("")
def list_admin_ads(
    context: AuthenticatedContext = Depends(get_admin_management_context),
    q: str | None = Query(default=None, max_length=100),
    is_active: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """Return only verified advertisement columns; authorization and rows obey RLS."""

    query = context.database.table("advertisements").select(ADMIN_AD_COLUMNS)
    if is_active is not None:
        query = query.eq("is_active", is_active)
    if q and q.strip():
        keyword = q.strip().replace("%", "\\%").replace("_", "\\_")
        query = query.ilike("title", f"%{keyword}%")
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

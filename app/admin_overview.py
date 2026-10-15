"""Admin overview counts evaluated with the caller's Supabase JWT and RLS."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.admin_auth import get_admin_management_context
from app.auth import AuthenticatedContext

logger = logging.getLogger("carikostkita_api.admin_overview")
router = APIRouter(prefix="/api/v1/admin/overview", tags=["admin-overview"])

_overview_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def _count(context: AuthenticatedContext, table: str, **filters: Any) -> int:
    query = context.database.table(table).select("id", count="exact", head=True)
    for column, value in filters.items():
        query = query.eq(column, value)
    result = query.execute()
    if result.count is None:
        raise RuntimeError("Exact row count was not returned.")
    return int(result.count)


def _unavailable() -> HTTPException:
    logger.warning("Supabase admin overview count failed")
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"detail": "Admin overview is temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
    )


@router.get("")
async def read_admin_overview(
    context: AuthenticatedContext = Depends(get_admin_management_context),
) -> dict[str, Any]:
    """Return aggregate counts only; rows and authorization remain RLS-scoped."""

    now = time.time()
    cache_key = f"overview_{context.app_user_id or context.user.get('id')}"
    if cache_key in _overview_cache:
        cached_time, cached_data = _overview_cache[cache_key]
        if now - cached_time < 15:
            return {"data": cached_data, "scope": "visible_to_authorized_admin_under_rls"}

    try:
        results = await asyncio.gather(
            asyncio.to_thread(_count, context, "users"),
            asyncio.to_thread(_count, context, "users", is_active=True),
            asyncio.to_thread(_count, context, "users", role="owner", verification_status="PENDING"),
            asyncio.to_thread(_count, context, "kosts"),
            asyncio.to_thread(_count, context, "kosts", verification_status="APPROVED"),
            asyncio.to_thread(_count, context, "kosts", verification_status="PENDING"),
            asyncio.to_thread(_count, context, "reports"),
            asyncio.to_thread(_count, context, "reports", status="BARU"),
        )
        data = {
            "users": {
                "total": results[0],
                "active": results[1],
                "owner_verification_pending": results[2],
            },
            "kosts": {
                "total": results[3],
                "approved": results[4],
                "pending": results[5],
            },
            "reports": {
                "total": results[6],
                "new": results[7],
            },
        }
        _overview_cache[cache_key] = (now, data)
    except Exception as exc:
        raise _unavailable() from exc
    return {"data": data, "scope": "visible_to_authorized_admin_under_rls"}

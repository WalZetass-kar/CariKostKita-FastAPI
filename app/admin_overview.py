"""Admin overview counts evaluated with the caller's Supabase JWT and RLS."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.admin_auth import get_admin_management_context
from app.auth import AuthenticatedContext

logger = logging.getLogger("carikostkita_api.admin_overview")
router = APIRouter(prefix="/api/v1/admin/overview", tags=["admin-overview"])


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
def read_admin_overview(
    context: AuthenticatedContext = Depends(get_admin_management_context),
) -> dict[str, Any]:
    """Return aggregate counts only; rows and authorization remain RLS-scoped."""

    try:
        data = {
            "users": {
                "total": _count(context, "users"),
                "active": _count(context, "users", is_active=True),
                "owner_verification_pending": _count(
                    context, "users", role="owner", verification_status="PENDING"
                ),
            },
            "kosts": {
                "total": _count(context, "kosts"),
                "approved": _count(context, "kosts", verification_status="APPROVED"),
                "pending": _count(context, "kosts", verification_status="PENDING"),
            },
            "reports": {
                "total": _count(context, "reports"),
                "new": _count(context, "reports", status="BARU"),
            },
        }
    except Exception as exc:
        raise _unavailable() from exc
    return {"data": data, "scope": "visible_to_authorized_admin_under_rls"}

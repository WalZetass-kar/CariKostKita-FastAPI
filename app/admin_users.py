"""Read-only admin user directory, bounded by verified role and Supabase RLS."""

from __future__ import annotations

import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.admin_auth import get_admin_context
from app.auth import AuthenticatedContext

logger = logging.getLogger("carikostkita_api.admin_users")
router = APIRouter(prefix="/api/v1/admin/users", tags=["admin-users"])
ADMIN_USER_COLUMNS = "id,email,name,role,no_hp,avatar_url,is_active,verification_status,created_at"


def _unavailable() -> HTTPException:
    logger.warning("Supabase admin users query failed")
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"detail": "Admin user data is temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
    )


@router.get("")
def list_admin_users(
    context: AuthenticatedContext = Depends(get_admin_context),
    q: str | None = Query(default=None, max_length=100),
    role: Literal["user", "owner", "admin", "moderator", "developer"] | None = None,
    verification_status: Literal["PENDING", "APPROVED", "REJECTED", "REVISION_REQUIRED"] | None = None,
    is_active: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List staff-visible users without accepting an identity or role from the client."""

    query = context.database.table("users").select(ADMIN_USER_COLUMNS)
    if role:
        query = query.eq("role", role)
    if verification_status:
        query = query.eq("verification_status", verification_status)
    if is_active is not None:
        query = query.eq("is_active", is_active)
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


@router.get("/{user_id}")
def read_admin_user(
    user_id: str,
    context: AuthenticatedContext = Depends(get_admin_context),
) -> dict[str, Any]:
    """Read one user record via the current staff member's JWT/RLS context."""

    try:
        rows = (
            context.database.table("users")
            .select(ADMIN_USER_COLUMNS)
            .eq("id", user_id)
            .limit(1)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc
    if not rows:
        raise HTTPException(status_code=404, detail="User not found.")
    return {"data": rows[0]}

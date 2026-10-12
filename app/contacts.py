"""Minimal public owner cards and RLS-scoped chat participant profiles."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, status

from app.auth import AuthenticatedContext, get_app_user_id, get_authenticated_context
from app.supabase_client import get_database_client

logger = logging.getLogger("carikostkita_api.contacts")
router = APIRouter(tags=["user-lookup"])
DISPLAY_COLUMNS = "id,name,role,avatar_url,created_at,is_active"


def _user(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(row["id"]),
        "nama": row.get("name"),
        "role": row.get("role"),
        "avatar_url": row.get("avatar_url"),
        "created_at": row.get("created_at"),
        "is_active": row.get("is_active") is not False,
    }


def _unavailable() -> HTTPException:
    logger.warning("Supabase user lookup failed")
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"detail": "User profile is temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
    )


@router.get("/api/v1/public/owners/{owner_id}")
def read_public_owner(owner_id: int = Path(ge=1)) -> dict[str, Any]:
    """Return a non-sensitive owner card only for an active approved listing."""

    try:
        result = get_database_client().rpc(
            "get_public_kost_owner", {"p_owner_id": owner_id}
        ).execute()
        rows = result.data or []
    except Exception as exc:
        raise _unavailable() from exc
    if not rows:
        raise HTTPException(status_code=404, detail="Public owner profile not found.")
    return {"data": _user(rows[0])}


@router.get("/api/v1/me/contacts/{user_id}")
def read_chat_contact(
    user_id: int = Path(ge=1),
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """Read only a participant-visible profile; Supabase RLS enforces chat relation."""

    get_app_user_id(context)
    try:
        rows = (
            context.database.table("users")
            .select(DISPLAY_COLUMNS)
            .eq("id", user_id)
            .limit(1)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc
    if not rows:
        raise HTTPException(status_code=404, detail="Chat contact not found.")
    return {"data": _user(rows[0])}

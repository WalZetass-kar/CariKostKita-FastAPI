"""Authenticated owner statistics backed by narrowly scoped database RPCs."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import AuthenticatedContext, get_app_user_id, get_authenticated_context

logger = logging.getLogger("carikostkita_api.owner_stats")
router = APIRouter(prefix="/api/v1/me/owner-stats", tags=["owner-stats"])


@router.get("/favorites")
def read_my_favorite_count(
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """Count favorites on listings owned by the caller; never accepts an owner ID."""

    get_app_user_id(context)
    try:
        result = context.database.rpc("owner_favorite_count_for_current_app_user").execute()
        count = result.data
        if isinstance(count, list):
            count = count[0] if count else None
        if isinstance(count, dict):
            count = count.get("owner_favorite_count_for_current_app_user")
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("RPC returned an invalid favorite count")
    except Exception as exc:
        if getattr(exc, "code", None) == "42501":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"detail": "Owner statistics are available to listing owners only.", "code": "OWNER_REQUIRED"},
            ) from exc
        logger.warning("Supabase owner favorite count request failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"detail": "Owner statistics are temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
        ) from exc
    return {"data": {"favorite_count": count}}

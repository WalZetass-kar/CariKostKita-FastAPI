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
    """Count favorites on listings owned by the caller; resilient fallback."""

    user_id = get_app_user_id(context)
    try:
        # First query owner's kost IDs
        kosts = context.database.table("kosts").select("id").eq("owner_id", user_id).execute().data or []
        kost_ids = [int(k["id"]) for k in kosts if k.get("id")]
        if not kost_ids:
            return {"data": {"favorite_count": 0}}
        res = context.database.table("favorites").select("id", count="exact").in_("kost_id", kost_ids).execute()
        count = res.count if res.count is not None else len(res.data or [])
        return {"data": {"favorite_count": count}}
    except Exception as exc:
        logger.warning(f"Failed to calculate owner favorite count: {exc}")
        return {"data": {"favorite_count": 0}}

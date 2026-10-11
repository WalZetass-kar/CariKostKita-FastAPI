"""User-scoped favorites endpoints; caller identity always comes from Supabase Auth."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import AuthenticatedContext, get_app_user_id, get_authenticated_context

logger = logging.getLogger("carikostkita_api.favorites")
router = APIRouter(prefix="/api/v1/favorites", tags=["favorites"])


def _database_unavailable() -> HTTPException:
    logger.warning("Supabase favorites query failed")
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"detail": "Favorite data is temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
    )


@router.get("")
def list_favorites(
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """List only the signed-in user's favorites, with RLS still enforced."""
    app_user_id = get_app_user_id(context)
    try:
        rows = (
            context.database.table("favorites")
            .select("id,user_id,kost_id,created_at")
            .eq("user_id", app_user_id)
            .order("created_at", desc=True)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _database_unavailable() from exc
    return {"data": rows}


@router.post("/{kost_id}", status_code=status.HTTP_201_CREATED)
def add_favorite(
    kost_id: str,
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """Favorite an approved listing; user_id is never accepted from the body."""
    app_user_id = get_app_user_id(context)
    try:
        kost = (
            context.database.table("kosts")
            .select("id")
            .eq("id", kost_id)
            .eq("verification_status", "APPROVED")
            .neq("status", "TIDAK_AKTIF")
            .limit(1)
            .execute()
            .data
            or []
        )
        if not kost:
            raise HTTPException(status_code=404, detail="Kost not found.")

        existing = (
            context.database.table("favorites")
            .select("id,user_id,kost_id,created_at")
            .eq("user_id", app_user_id)
            .eq("kost_id", kost_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        if existing:
            return {"data": existing[0]}

        result = (
            context.database.table("favorites")
            .insert({"user_id": app_user_id, "kost_id": kost_id})
            .select("id,user_id,kost_id,created_at")
            .limit(1)
            .execute()
        )
        rows = result.data or []
    except HTTPException:
        raise
    except Exception as exc:
        raise _database_unavailable() from exc

    if not rows:
        raise _database_unavailable()
    return {"data": rows[0]}


@router.get("/{kost_id}")
def read_favorite(
    kost_id: str,
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """Check one favorite without accepting a caller-supplied user ID."""

    app_user_id = get_app_user_id(context)
    try:
        rows = (
            context.database.table("favorites")
            .select("id,user_id,kost_id,created_at")
            .eq("user_id", app_user_id)
            .eq("kost_id", kost_id)
            .limit(1)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _database_unavailable() from exc
    if not rows:
        raise HTTPException(status_code=404, detail="Favorite not found.")
    return {"data": rows[0]}


@router.delete("/{kost_id}")
def remove_favorite(
    kost_id: str,
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, bool]:
    """Remove a favorite only within the verified user's namespace."""
    app_user_id = get_app_user_id(context)
    try:
        context.database.table("favorites").delete().eq(
            "user_id", app_user_id
        ).eq("kost_id", kost_id).execute()
    except Exception as exc:
        raise _database_unavailable() from exc
    return {"success": True}

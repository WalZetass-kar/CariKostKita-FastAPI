"""Owner-scoped read models for the authenticated user's own kost listings."""

from __future__ import annotations

import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict

from app.auth import AuthenticatedContext, get_app_user_id, get_authenticated_context

logger = logging.getLogger("carikostkita_api.owner_kosts")
router = APIRouter(prefix="/api/v1/me/owner-kosts", tags=["owner-kosts"])
OWNER_KOST_COLUMNS = "id,name,status,verification_status,created_at"


class OwnerKostStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["TERSEDIA", "PENUH"]


def _unavailable() -> HTTPException:
    logger.warning("Supabase owner kost notification query failed")
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"detail": "Owner listing data is temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
    )


@router.get("")
def list_my_owner_kosts(
    context: AuthenticatedContext = Depends(get_authenticated_context),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=100),
) -> dict[str, Any]:
    """List a bounded status projection for listings owned by the caller only."""

    owner_id = get_app_user_id(context)
    start = (page - 1) * page_size
    try:
        rows = (
            context.database.table("kosts")
            .select(OWNER_KOST_COLUMNS)
            .eq("owner_id", owner_id)
            .order("created_at", desc=True)
            .range(start, start + page_size)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc

    has_more = len(rows) > page_size
    return {
        "data": rows[:page_size],
        "pagination": {"page": page, "page_size": page_size, "has_more": has_more},
    }


@router.post("/{kost_id}/resubmit")
def resubmit_my_kost(
    kost_id: int,
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, bool]:
    """Move only the caller's rejected/revision-requested kost back to review."""

    get_app_user_id(context)
    try:
        context.database.rpc(
            "resubmit_kost_for_current_app_user", {"p_kost_id": kost_id}
        ).execute()
    except Exception as exc:
        if getattr(exc, "code", None) == "42501":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"detail": "This kost cannot be resubmitted by the current account.", "code": "RESUBMIT_FORBIDDEN"},
            ) from exc
        logger.warning("Supabase owner kost resubmission failed")
        raise _unavailable() from exc
    return {"resubmitted": True}


@router.patch("/{kost_id}/status")
def update_my_kost_status(
    kost_id: int,
    update: OwnerKostStatusUpdate,
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, bool]:
    """Change availability only on a listing owned by the active owner."""

    get_app_user_id(context)
    try:
        context.database.rpc(
            "update_my_kost_status_for_current_app_user",
            {"p_kost_id": kost_id, "p_status": update.status},
        ).execute()
    except Exception as exc:
        if getattr(exc, "code", None) == "42501":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"detail": "This kost status cannot be changed by the current account.", "code": "KOST_STATUS_FORBIDDEN"},
            ) from exc
        logger.warning("Supabase owner kost status update failed")
        raise _unavailable() from exc
    return {"updated": True}



"""Admin kost listing and audited status endpoints using the caller's JWT/RLS context."""

from __future__ import annotations

import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict

from app.admin_auth import get_admin_context, get_admin_management_context
from app.activity_logs import record_activity
from app.auth import AuthenticatedContext, get_app_user_id
from app.kosts import PUBLIC_KOST_COLUMNS, _enrich_kost

logger = logging.getLogger("carikostkita_api.admin_kosts")
router = APIRouter(prefix="/api/v1/admin/kosts", tags=["admin-kosts"])

#: Hard cap for a single destructive batch. A request that asks for more is
#: rejected instead of silently truncating the operation.
MAX_BATCH_SIZE = 500


class AdminKostStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["TERSEDIA", "PENUH"] | None = None
    verification_status: Literal["PENDING", "APPROVED", "REJECTED", "REVISION_REQUIRED"] | None = None
    reason: str | None = None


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
    enriched_rows = [_enrich_kost(r) for r in rows[:page_size]]
    return {
        "data": enriched_rows,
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
    return {"data": _enrich_kost(rows[0])}


@router.patch("/{kost_id}/status")
def update_admin_kost_status(
    kost_id: int,
    update: AdminKostStatusUpdate,
    context: AuthenticatedContext = Depends(get_admin_management_context),
) -> dict[str, bool]:
    """Update listing availability or moderation verification status for active administrators/developers only."""

    if update.status is None and update.verification_status is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one of 'status' or 'verification_status' must be provided.",
        )

    # Resolve the verified actor before mutating anything: an unaudited
    # moderation action is worse than a rejected one.
    actor_id = get_app_user_id(context)

    if update.status:
        try:
            context.database.rpc(
                "admin_update_kost_status",
                {"p_kost_id": kost_id, "p_status": update.status},
            ).execute()
        except Exception as exc:
            if getattr(exc, "code", None) == "42501":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail={"detail": "The current account cannot change this kost status.", "code": "KOST_STATUS_FORBIDDEN"},
                ) from exc
            if getattr(exc, "code", None) == "P0002":
                raise HTTPException(status_code=404, detail="Kost not found.") from exc
            raise _unavailable() from exc

    if update.verification_status:
        try:
            context.database.table("kosts").update(
                {"verification_status": update.verification_status}
            ).eq("id", kost_id).execute()
        except Exception as exc:
            logger.warning("Failed to update verification status for kost %s: %s", kost_id, exc)
            raise _unavailable() from exc

        record_activity(
            context,
            actor_id=actor_id,
            action_type="MODERATE_KOST_VERIFICATION",
            description=(
                f"Status verifikasi kost {kost_id} diubah menjadi {update.verification_status}"
                + (f": {update.reason}" if update.reason else "")
            ),
            target_type="kost",
            target_id=str(kost_id),
        )

    return {"updated": True}


class AdminKostBulkVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kost_ids: list[int] | None = None
    verification_status: Literal["PENDING", "APPROVED", "REJECTED", "REVISION_REQUIRED"] = "APPROVED"
    reason: str | None = None


@router.post("/bulk-verify")
def bulk_verify_admin_kosts(
    request: AdminKostBulkVerifyRequest,
    context: AuthenticatedContext = Depends(get_admin_management_context),
) -> dict[str, Any]:
    """Approve or reject multiple kost listings at once for active administrators/developers."""

    actor_id = get_app_user_id(context)
    target_ids = list(request.kost_ids or [])
    if len(target_ids) > MAX_BATCH_SIZE:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"At most {MAX_BATCH_SIZE} listings can be moderated in one request.",
        )
    if not target_ids:
        # Fetch all pending kosts if no explicit IDs provided
        try:
            pending_res = (
                context.database.table("kosts")
                .select("id")
                .eq("verification_status", "PENDING")
                .limit(MAX_BATCH_SIZE + 1)
                .execute()
            )
            target_ids = [row["id"] for row in (pending_res.data or []) if "id" in row]
        except Exception as exc:
            logger.warning("Failed to query pending kosts for bulk verify: %s", exc)
            raise _unavailable() from exc

    if not target_ids:
        return {"updated": True, "count": 0, "message": "Tidak ada kos berstatus PENDING yang ditemukan."}

    if len(target_ids) > MAX_BATCH_SIZE:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"More than {MAX_BATCH_SIZE} listings are pending. "
                "Moderate them in smaller batches."
            ),
        )

    try:
        context.database.table("kosts").update(
            {"verification_status": request.verification_status}
        ).in_("id", target_ids).execute()
    except Exception as exc:
        logger.warning("Failed to bulk update kost verification: %s", exc)
        raise _unavailable() from exc

    record_activity(
        context,
        actor_id=actor_id,
        action_type="BULK_MODERATE_KOST_VERIFICATION",
        description=(
            f"Verifikasi massal {len(target_ids)} kost menjadi {request.verification_status}"
            + (f": {request.reason}" if request.reason else "")
        ),
        target_type="kost",
        target_id=",".join(str(i) for i in target_ids[:20]),
    )

    return {
        "updated": True,
        "count": len(target_ids),
        "target_ids": target_ids,
        "verification_status": request.verification_status,
    }


class AdminKostBulkDeleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kost_ids: list[int] | None = None
    delete_all: bool = False
    confirm: bool = False
    reason: str | None = None


@router.post("/bulk-delete")
def bulk_delete_admin_kosts(
    request: AdminKostBulkDeleteRequest,
    context: AuthenticatedContext = Depends(get_admin_management_context),
) -> dict[str, Any]:
    """Delete multiple kost listings and their dependent relations."""
    actor_id = get_app_user_id(context)
    target_ids = list(request.kost_ids or [])
    if len(target_ids) > MAX_BATCH_SIZE:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"At most {MAX_BATCH_SIZE} listings can be deleted in one request.",
        )
    if request.delete_all:
        # Removing every listing is irreversible. It requires an explicit
        # confirmation and stays inside the batch cap.
        if not request.confirm:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Deleting every listing requires 'confirm': true.",
            )
        try:
            all_res = (
                context.database.table("kosts")
                .select("id")
                .limit(MAX_BATCH_SIZE + 1)
                .execute()
            )
            target_ids = [row["id"] for row in (all_res.data or []) if "id" in row]
        except Exception as exc:
            logger.warning("Failed to query all kosts for bulk delete: %s", exc)
            raise _unavailable() from exc
        if len(target_ids) > MAX_BATCH_SIZE:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    f"More than {MAX_BATCH_SIZE} listings exist. "
                    "Delete them in smaller batches instead of 'delete_all'."
                ),
            )

    if not target_ids:
        return {"deleted": True, "count": 0, "message": "Tidak ada listing kost yang ditemukan untuk dihapus."}

    # Clean up dependent records safely
    child_tables = ["rooms", "favorites", "reviews", "reports", "survey_requests", "chats"]
    for table_name in child_tables:
        try:
            context.database.table(table_name).delete().in_("kost_id", target_ids).execute()
        except Exception as exc:
            logger.debug("Child cleanup for %s returned: %s", table_name, exc)

    try:
        context.database.table("kosts").delete().in_("id", target_ids).execute()
    except Exception as exc:
        logger.warning("Failed to bulk delete kosts: %s", exc)
        raise _unavailable() from exc

    record_activity(
        context,
        actor_id=actor_id,
        action_type="BULK_DELETE_KOSTS",
        description=(
            f"Hapus {len(target_ids)} listing kost" + (f": {request.reason}" if request.reason else "")
        ),
        target_type="kost",
        target_id=",".join(str(i) for i in target_ids[:20]),
    )

    return {
        "deleted": True,
        "count": len(target_ids),
        "target_ids": target_ids,
        "message": f"Berhasil menghapus {len(target_ids)} listing kost.",
    }


@router.delete("/{kost_id}")
def delete_admin_kost(
    kost_id: int,
    context: AuthenticatedContext = Depends(get_admin_management_context),
) -> dict[str, Any]:
    """Delete a single kost listing and its dependent relations."""
    actor_id = get_app_user_id(context)
    child_tables = ["rooms", "favorites", "reviews", "reports", "survey_requests", "chats"]
    for table_name in child_tables:
        try:
            context.database.table(table_name).delete().eq("kost_id", kost_id).execute()
        except Exception as exc:
            logger.debug("Child cleanup for %s returned: %s", table_name, exc)

    try:
        context.database.table("kosts").delete().eq("id", kost_id).execute()
    except Exception as exc:
        logger.warning("Failed to delete kost %s: %s", kost_id, exc)
        raise _unavailable() from exc

    record_activity(
        context,
        actor_id=actor_id,
        action_type="DELETE_KOST",
        description=f"Hapus listing kost ID {kost_id}",
        target_type="kost",
        target_id=str(kost_id),
    )

    return {"deleted": True, "kost_id": kost_id, "message": "Listing kost berhasil dihapus."}



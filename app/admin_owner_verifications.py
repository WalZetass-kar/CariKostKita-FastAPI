"""Staff-only owner-verification queue and moderation actions."""

from __future__ import annotations

import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel, ConfigDict, Field

from app.admin_auth import get_admin_context
from app.auth import AuthenticatedContext

logger = logging.getLogger("carikostkita_api.admin_owner_verifications")
router = APIRouter(
    prefix="/api/v1/admin/owner-verifications", tags=["admin-owner-verifications"]
)
APPLICATION_COLUMNS = (
    "id,user_id,submission_note,status,review_note,reviewed_by,reviewed_at,created_at,updated_at"
)
OWNER_COLUMNS = (
    "id,email,name,role,avatar_url,is_active,verification_status,catatan_revisi,created_at"
)
ReviewStatus = Literal["APPROVED", "REJECTED", "REVISION_REQUIRED"]


class OwnerVerificationReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ReviewStatus
    review_note: str | None = Field(default=None, max_length=1000)


def _unavailable() -> HTTPException:
    logger.warning("Supabase owner-verification moderation request failed")
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"detail": "Owner-verification data is temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
    )


@router.get("")
def list_owner_verifications(
    context: AuthenticatedContext = Depends(get_admin_context),
    application_status: Literal["PENDING", "APPROVED", "REJECTED", "REVISION_REQUIRED"] | None = Query(
        default="PENDING", alias="status"
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List applications and safe owner identity fields through caller JWT/RLS."""

    query = context.database.table("owner_verification_applications").select(APPLICATION_COLUMNS)
    if application_status:
        query = query.eq("status", application_status)
    start = (page - 1) * page_size
    try:
        applications = (
            query.order("created_at", desc=True)
            .range(start, start + page_size)
            .execute()
            .data
            or []
        )
        user_ids = list({row["user_id"] for row in applications})

        # Backfill sinkronisasi: Tampilkan juga user dengan verification_status='PENDING' dari tabel users
        if application_status in (None, "PENDING"):
            try:
                pending_users = (
                    context.database.table("users")
                    .select(OWNER_COLUMNS + ",pengajuan_catatan")
                    .eq("verification_status", "PENDING")
                    .execute()
                    .data
                    or []
                )
                existing_user_ids = set(user_ids)
                for pu in pending_users:
                    puid = pu["id"]
                    if puid not in existing_user_ids:
                        note_text = pu.get("pengajuan_catatan") or "Pengajuan verifikasi dari aplikasi mobile"
                        # Buat baris permanen di owner_verification_applications jika belum ada
                        try:
                            ins = (
                                context.database.table("owner_verification_applications")
                                .insert({"user_id": puid, "submission_note": note_text, "status": "PENDING"})
                                .select(APPLICATION_COLUMNS)
                                .execute()
                            )
                            if ins.data:
                                applications.insert(0, ins.data[0])
                                user_ids.append(puid)
                                existing_user_ids.add(puid)
                        except Exception:
                            synthetic = {
                                "id": puid,
                                "user_id": puid,
                                "submission_note": note_text,
                                "status": "PENDING",
                                "review_note": None,
                                "reviewed_by": None,
                                "reviewed_at": None,
                                "created_at": pu.get("created_at"),
                                "updated_at": pu.get("created_at"),
                            }
                            applications.insert(0, synthetic)
                            user_ids.append(puid)
                            existing_user_ids.add(puid)
            except Exception as e:
                logger.warning("Sinkronisasi antrean pending users gagal: %s", e)

        users = (
            context.database.table("users")
            .select(OWNER_COLUMNS)
            .in_("id", user_ids)
            .execute()
            .data
            or []
            if user_ids
            else []
        )
    except Exception as exc:
        raise _unavailable() from exc

    users_by_id = {row["id"]: row for row in users}
    has_more = len(applications) > page_size
    return {
        "data": [
            {**application, "owner": users_by_id.get(application["user_id"])}
            for application in applications[:page_size]
        ],
        "pagination": {"page": page, "page_size": page_size, "has_more": has_more},
    }


@router.patch("/{application_id}")
def review_owner_verification(
    request: OwnerVerificationReview,
    application_id: int = Path(ge=1),
    context: AuthenticatedContext = Depends(get_admin_context),
) -> dict[str, bool]:
    """Review one active application; user ID/role changes remain server-side."""

    note = request.review_note.strip() if request.review_note else None
    if request.status in {"REJECTED", "REVISION_REQUIRED"} and not note:
        raise HTTPException(status_code=422, detail="A review note is required for this decision.")
    try:
        context.database.rpc(
            "review_owner_verification_application",
            {
                "p_application_id": application_id,
                "p_status": request.status,
                "p_review_note": note,
            },
        ).execute()
    except Exception as exc:
        code = getattr(exc, "code", None)
        if code == "P0002" or "not found" in str(exc).lower():
            # Cek apakah application_id adalah ID user langsung di tabel users
            try:
                target_user = context.database.table("users").select("id").eq("id", application_id).execute().data
                if target_user:
                    new_role = "owner" if request.status == "APPROVED" else "user"
                    context.database.table("users").update({
                        "verification_status": request.status,
                        "role": new_role,
                        "catatan_revisi": note or ""
                    }).eq("id", application_id).execute()
                    return {"reviewed": True}
            except Exception:
                pass
            raise HTTPException(status_code=404, detail="Owner-verification application not found.") from exc
        if code == "23505":
            raise HTTPException(
                status_code=409,
                detail={"detail": "This application has already been reviewed.", "code": "APPLICATION_REVIEWED"},
            ) from exc
        if code in {"42501", "55000"}:
            raise HTTPException(status_code=403, detail="This account cannot review the application.") from exc
        if code == "22023":
            raise HTTPException(status_code=422, detail="Invalid review decision or note.") from exc
        raise _unavailable() from exc
    return {"reviewed": True}

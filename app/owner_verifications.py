"""Self-service owner verification applications with identity derived from Auth."""

from __future__ import annotations

from datetime import datetime, timezone
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from app.auth import AuthenticatedContext, get_app_user_id, get_authenticated_context

logger = logging.getLogger("carikostkita_api.owner_verifications")
router = APIRouter(prefix="/api/v1/me/owner-verification", tags=["owner-verification"])


class OwnerVerificationSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    submission_note: str = Field(min_length=1, max_length=4000)


def _persist_owner_submission_on_user_row(
    context: AuthenticatedContext,
    app_user_id: int,
    note: str,
) -> bool:
    """Persist pending owner application onto the caller's users row when RPC hits legacy 'unverified' default."""
    if not hasattr(context.database, "table"):
        return False

    rows = (
        context.database.table("users")
        .select("id,role,verification_status,status,pengajuan_at,ktp_path")
        .eq("id", app_user_id)
        .limit(1)
        .execute()
        .data
        or []
    )
    if not rows:
        return False

    user_row = rows[0]
    role = str(user_row.get("role") or "user").strip().lower()
    raw_verif = str(user_row.get("verification_status") or "").strip()
    raw_status = str(user_row.get("status") or "").strip()

    if role in {"admin", "moderator", "developer"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "detail": "This account cannot submit an owner application.",
                "code": "APPLICATION_FORBIDDEN",
            },
        )

    if raw_verif in {"PENDING", "APPROVED"} or raw_status == "pending_owner" or role == "owner":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "An owner-verification application is already active.",
                "code": "APPLICATION_ACTIVE",
            },
        )

    now_iso = datetime.now(timezone.utc).isoformat()
    updated = (
        context.database.table("users")
        .update(
            {
                "status": "pending_owner",
                "pengajuan_at": now_iso,
                "ktp_path": note,
                "catatan_revisi": None,
            }
        )
        .eq("id", app_user_id)
        .select("id,status,pengajuan_at,ktp_path")
        .execute()
        .data
        or []
    )
    if not updated:
        return False
    saved = updated[0]
    return saved.get("status") == "pending_owner" and saved.get("ktp_path") == note


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_owner_verification(
    request: OwnerVerificationSubmission,
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, bool]:
    """Submit an owner application without accepting a user ID, role, or status."""

    try:
        app_user_id = get_app_user_id(context)
    except HTTPException as exc:
        if exc.status_code != status.HTTP_409_CONFLICT:
            raise
        user_name = (
            context.user.get("user_metadata", {}).get("name")
            or context.user.get("user_metadata", {}).get("full_name")
            or (context.user.get("email") or "").split("@")[0]
            or "Pengguna"
        )
        app_user_id = get_app_user_id(context, provision_name=user_name)

    note = request.submission_note.strip()
    if not note:
        raise HTTPException(status_code=422, detail="Application details cannot be blank.")
    try:
        context.database.rpc(
            "submit_owner_verification_application",
            {"p_submission_note": note},
        ).execute()
        if hasattr(context.database, "table"):
            try:
                now_iso = datetime.now(timezone.utc).isoformat()
                context.database.table("users").update(
                    {
                        "status": "pending_owner",
                        "pengajuan_at": now_iso,
                        "ktp_path": note,
                        "catatan_revisi": None,
                    }
                ).eq("id", app_user_id).execute()
            except Exception:
                pass
    except HTTPException:
        raise
    except Exception as exc:
        code = getattr(exc, "code", None)
        if code == "23505":
            try:
                if _persist_owner_submission_on_user_row(context, app_user_id, note):
                    return {"submitted": True}
            except HTTPException:
                raise
            except Exception as fallback_exc:
                logger.warning("Owner-verification user-row persistence failed: %s", fallback_exc)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "detail": "An owner-verification application is already active.",
                    "code": "APPLICATION_ACTIVE",
                },
            ) from exc
        if code == "22023":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Application details must contain 1–4000 characters.",
            ) from exc
        if code in {"42501", "55000"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "detail": "This account cannot submit an owner application.",
                    "code": "APPLICATION_FORBIDDEN",
                },
            ) from exc

        logger.warning("Owner-verification application submission failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "detail": "Owner-verification submission is temporarily unavailable.",
                "code": "DATA_UNAVAILABLE",
            },
        ) from exc
    return {"submitted": True}

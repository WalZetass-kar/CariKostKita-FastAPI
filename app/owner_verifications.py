"""Self-service owner verification applications with identity derived from Auth."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from app.auth import AuthenticatedContext, get_app_user_id, get_authenticated_context

logger = logging.getLogger("carikostkita_api.owner_verifications")
router = APIRouter(prefix="/api/v1/me/owner-verification", tags=["owner-verification"])


class OwnerVerificationSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    submission_note: str = Field(min_length=1, max_length=4000)


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_owner_verification(
    request: OwnerVerificationSubmission,
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, bool]:
    """Submit an owner application without accepting a user ID, role, or status."""

    get_app_user_id(context)  # fail closed until the operator-verified identity link exists
    note = request.submission_note.strip()
    if not note:
        raise HTTPException(status_code=422, detail="Application details cannot be blank.")
    try:
        context.database.rpc(
            "submit_owner_verification_application",
            {"p_submission_note": note},
        ).execute()
    except Exception as exc:
        code = getattr(exc, "code", None)
        if code == "23505":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"detail": "An owner-verification application is already active.", "code": "APPLICATION_ACTIVE"},
            ) from exc
        if code == "22023":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Application details must contain 1–4000 characters.",
            ) from exc
        if code in {"42501", "55000"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"detail": "This account cannot submit an owner application.", "code": "APPLICATION_FORBIDDEN"},
            ) from exc
        logger.warning("Owner-verification application submission failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"detail": "Owner-verification submission is temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
        ) from exc
    return {"submitted": True}

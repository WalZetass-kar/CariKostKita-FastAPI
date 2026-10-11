"""Authenticated self-profile endpoints backed by Supabase RLS."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from app.auth import AuthenticatedContext, get_authenticated_context

logger = logging.getLogger("carikostkita_api.profiles")
router = APIRouter(prefix="/api/v1/me/profile", tags=["profile"])

PROFILE_COLUMNS = (
    "id,email,name,role,no_hp,phone,avatar_url,bio,is_active,"
    "verification_status,auth_provider,created_at"
)


class ProfileUpdate(BaseModel):
    """Editable self-profile fields; identity, role, and account status are immutable here."""

    model_config = ConfigDict(extra="forbid")

    nama: str | None = Field(default=None, min_length=1, max_length=100)
    no_hp: str | None = Field(default=None, max_length=32)
    bio: str | None = Field(default=None, max_length=1000)
    avatar_url: str | None = Field(default=None, max_length=2048)


def _profile(row: dict[str, Any]) -> dict[str, Any]:
    """Map verified database columns to the Android-facing stable profile shape."""

    return {
        "id": str(row["id"]),
        "email": row.get("email"),
        "nama": row.get("name"),
        "role": row.get("role"),
        "no_hp": row.get("no_hp") or row.get("phone"),
        "avatar_url": row.get("avatar_url"),
        "bio": row.get("bio"),
        "is_active": row.get("is_active"),
        "verification_status": row.get("verification_status"),
        "auth_provider": row.get("auth_provider"),
        "created_at": row.get("created_at"),
    }


def _unavailable() -> HTTPException:
    logger.warning("Supabase self-profile request failed")
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"detail": "Profile data is temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
    )


@router.get("")
def read_my_profile(
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """Read only the caller's profile; Supabase RLS remains active."""

    try:
        rows = (
            context.database.table("users")
            .select(PROFILE_COLUMNS)
            .eq("id", context.user["id"])
            .limit(1)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc
    if not rows:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return {"data": _profile(rows[0])}


@router.put("")
def provision_my_profile(
    profile: ProfileUpdate,
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """Idempotently provision a missing profile without accepting identity or role claims."""

    try:
        existing = (
            context.database.table("users")
            .select(PROFILE_COLUMNS)
            .eq("id", context.user["id"])
            .limit(1)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc
    if existing:
        return {"data": _profile(existing[0])}

    changes = profile.model_dump(exclude_unset=True)
    email = context.user.get("email")
    app_metadata = context.user.get("app_metadata") or {}
    provider = str(app_metadata.get("provider", "email")).lower()
    row: dict[str, Any] = {
        "id": context.user["id"],
        "email": email,
        "name": (changes.pop("nama", None) or (email.split("@", 1)[0] if email else "Pengguna"))[:100],
        # Never take role/status from request data; this account starts with least privilege.
        "role": "user",
        "is_active": True,
        "auth_provider": "GOOGLE" if provider == "google" else "EMAIL",
    }
    row.update({key: value for key, value in changes.items()})
    try:
        created = (
            context.database.table("users")
            .insert(row)
            .select(PROFILE_COLUMNS)
            .limit(1)
            .execute()
            .data
            or []
        )
    except Exception:
        # A concurrent login may have inserted the same profile; return it only
        # after an RLS-scoped read using this exact authenticated identity.
        try:
            created = (
                context.database.table("users")
                .select(PROFILE_COLUMNS)
                .eq("id", context.user["id"])
                .limit(1)
                .execute()
                .data
                or []
            )
        except Exception as exc:
            raise _unavailable() from exc
        if not created:
            raise _unavailable()
    if not created:
        raise _unavailable()
    return {"data": _profile(created[0])}


@router.patch("")
def update_my_profile(
    update: ProfileUpdate,
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """Update a strict allowlist on the caller's own profile only."""

    changes = update.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="At least one profile field is required.")
    database_changes = {
        {"nama": "name"}.get(key, key): value for key, value in changes.items()
    }
    try:
        rows = (
            context.database.table("users")
            .update(database_changes)
            .eq("id", context.user["id"])
            .select(PROFILE_COLUMNS)
            .limit(1)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc
    if not rows:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return {"data": _profile(rows[0])}

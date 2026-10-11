"""Admin sign-in adapter using Supabase Auth and the trusted users table role."""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse, Response

from app.auth import AuthenticatedContext, get_app_user_id, get_authenticated_context, verify_access_token
from app.auth_routes import Credentials, _provider_request

logger = logging.getLogger("carikostkita_api.admin_auth")
router = APIRouter(prefix="/api/v1/admin/auth", tags=["admin-auth"])

ROLE_TO_ADMIN = {
    "developer": "super_admin",
    "admin": "admin",
    "moderator": "moderator",
}


def _admin_profile(context: AuthenticatedContext) -> dict[str, Any]:
    app_user_id = get_app_user_id(context)
    try:
        rows = (
            context.database.table("users")
            .select("id,email,name,role,is_active")
            .eq("id", app_user_id)
            .limit(1)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        logger.warning("Admin profile lookup failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"detail": "Admin identity is temporarily unavailable.", "code": "ADMIN_IDENTITY_UNAVAILABLE"},
        ) from exc

    if not rows:
        raise HTTPException(status_code=403, detail="Admin access is not enabled for this account.")
    row = rows[0]
    mapped_role = ROLE_TO_ADMIN.get(str(row.get("role", "")).lower())
    if not mapped_role or row.get("is_active") is not True:
        raise HTTPException(status_code=403, detail="Admin access is not enabled for this account.")
    return {
        "id": str(row["id"]),
        "email": row.get("email") or context.user.get("email"),
        "name": row.get("name") or "Admin",
        "role": mapped_role,
    }


def get_admin_context(
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> AuthenticatedContext:
    """Require a trusted, active admin profile before any admin data operation."""

    _admin_profile(context)
    return context


@router.post("/login")
async def admin_login(credentials: Credentials) -> Response:
    result = await _provider_request(
        "POST",
        "token",
        params={"grant_type": "password"},
        body=credentials.model_dump(),
    )
    if result.status_code >= 400:
        return result
    try:
        session = json.loads(result.body)
        access_token = session.get("access_token")
        if not access_token:
            raise ValueError("Auth did not issue a session")
        context = verify_access_token(access_token)
        profile = _admin_profile(context)
    except HTTPException as exc:
        if result.status_code < 400 and "access_token" in locals().get("session", {}):
            await _provider_request("POST", "logout", access_token=session["access_token"])
        if exc.status_code in {401, 403}:
            return JSONResponse(
                status_code=403,
                content={"detail": "Admin access is not enabled for this account.", "code": "ADMIN_FORBIDDEN"},
            )
        raise
    except Exception:
        logger.warning("Admin login response could not be validated")
        return JSONResponse(
            status_code=503,
            content={"detail": "Admin sign-in is temporarily unavailable.", "code": "ADMIN_AUTH_UNAVAILABLE"},
        )

    return JSONResponse(
        status_code=200,
        content={
            "access_token": session["access_token"],
            "token": session["access_token"],
            "refresh_token": session.get("refresh_token"),
            "expires_in": session.get("expires_in"),
            "user": profile,
        },
    )


@router.get("/user")
async def read_admin_user(
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    return {"data": _admin_profile(context)}


@router.post("/logout", status_code=204)
async def admin_logout(
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> Response:
    return await _provider_request("POST", "logout", access_token=context.access_token)

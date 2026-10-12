"""Explicit Supabase Auth adapter; no generic auth-provider proxy routes."""

from __future__ import annotations

import logging
from urllib.parse import urlencode
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, Field

from app.auth import AuthenticatedContext, get_authenticated_context
from app.config import get_settings

logger = logging.getLogger("carikostkita_api.auth_routes")
router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


class SignupCredentials(Credentials):
    data: dict[str, str] = Field(default_factory=dict)


class RefreshCredentials(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=4096)


class GoogleToken(BaseModel):
    provider: str = "google"
    id_token: str = Field(min_length=1, max_length=8192)


class RecoveryRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


def _provider_error(status_code: int) -> JSONResponse:
    if status_code == 429:
        return JSONResponse(
            status_code=429,
            content={"detail": "Too many authentication attempts. Try again later.", "code": "RATE_LIMITED"},
        )
    if status_code in {400, 401, 422}:
        return JSONResponse(
            status_code=status_code,
            content={"detail": "Authentication request was rejected.", "code": "AUTH_REJECTED"},
        )
    return JSONResponse(
        status_code=503,
        content={"detail": "Authentication service is temporarily unavailable.", "code": "AUTH_UNAVAILABLE"},
    )


async def _provider_request(
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    params: dict[str, str] | None = None,
    access_token: str | None = None,
) -> Response:
    """Call only fixed GoTrue endpoints using the public project key."""
    try:
        url, anon_key = get_settings().require_database_auth()
        headers = {"apikey": anon_key, "Accept": "application/json"}
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=5.0)) as client:
            upstream = await client.request(
                method,
                f"{url.rstrip('/')}/auth/v1/{path.lstrip('/')}",
                headers=headers,
                params=params,
                json=body,
            )
    except Exception:
        logger.warning("Supabase Auth provider request failed")
        return _provider_error(503)

    if upstream.status_code >= 400:
        return _provider_error(upstream.status_code)
    if upstream.status_code == 204:
        return Response(status_code=204)
    try:
        payload = upstream.json()
    except ValueError:
        logger.warning("Supabase Auth returned an invalid response")
        return _provider_error(503)
    return JSONResponse(status_code=upstream.status_code, content=payload)


@router.post("/login")
async def login(credentials: Credentials) -> Response:
    return await _provider_request(
        "POST", "token", params={"grant_type": "password"}, body=credentials.model_dump()
    )


@router.post("/signup")
async def signup(credentials: SignupCredentials) -> Response:
    # Only the display name is accepted as public user metadata. In particular,
    # client-supplied role/is_active claims are never forwarded to Auth.
    display_name = credentials.data.get("nama", "")[:100]
    return await _provider_request(
        "POST",
        "signup",
        body={
            "email": credentials.email,
            "password": credentials.password,
            "data": {"nama": display_name},
        },
    )


@router.post("/refresh")
async def refresh(credentials: RefreshCredentials) -> Response:
    return await _provider_request(
        "POST", "token", params={"grant_type": "refresh_token"}, body=credentials.model_dump()
    )


@router.post("/google")
async def google_token(credentials: GoogleToken) -> Response:
    if credentials.provider != "google":
        raise HTTPException(status_code=422, detail="Unsupported identity provider.")
    return await _provider_request(
        "POST", "token", params={"grant_type": "id_token"}, body=credentials.model_dump()
    )


@router.get("/authorize")
async def authorize_google(
    provider: str = Query(default="google", max_length=32),
    redirect_to: str = Query(default="carikostkita://login-callback", max_length=256),
) -> RedirectResponse:
    if provider != "google" or redirect_to != "carikostkita://login-callback":
        raise HTTPException(status_code=422, detail="Unsupported OAuth redirect.")
    url, _ = get_settings().require_database_auth()
    target = f"{url.rstrip('/')}/auth/v1/authorize?{urlencode({'provider': provider, 'redirect_to': redirect_to})}"
    return RedirectResponse(url=target, status_code=307)


@router.post("/recover")
async def recover_password(
    request: RecoveryRequest,
    redirect_to: str | None = Query(default=None, max_length=2048),
) -> Response:
    if redirect_to not in (None, "carikostkita://reset-callback"):
        raise HTTPException(status_code=422, detail="Unsupported recovery redirect.")
    params = {"redirect_to": redirect_to} if redirect_to else None
    return await _provider_request("POST", "recover", body=request.model_dump(), params=params)


@router.get("/user")
async def get_auth_user(
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> Response:
    return await _provider_request("GET", "user", access_token=context.access_token)


@router.put("/password")
async def update_password(
    request: dict[str, str],
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> Response:
    password = request.get("password", "")
    if not password or len(password) > 1024:
        raise HTTPException(status_code=422, detail="A valid password is required.")
    return await _provider_request(
        "PUT", "user", body={"password": password}, access_token=context.access_token
    )


@router.post("/logout", status_code=204)
async def logout(
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> Response:
    # Keep other devices signed in; global is Supabase's default when omitted.
    return await _provider_request(
        "POST", "logout", params={"scope": "local"}, access_token=context.access_token
    )

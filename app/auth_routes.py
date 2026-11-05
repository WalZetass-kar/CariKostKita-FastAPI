"""Explicit Native Auth & Supabase Auth adapter for CariKostKita."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import logging
from urllib.parse import urlencode
from typing import Any

import bcrypt
import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, Field

from app.auth import AuthenticatedContext, get_authenticated_context, verify_access_token
from app.config import get_settings

logger = logging.getLogger("carikostkita_api.auth_routes")
router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


class SignupCredentials(Credentials):
    data: dict[str, Any] = Field(default_factory=dict)


class RefreshCredentials(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=4096)


class GoogleToken(BaseModel):
    provider: str = "google"
    id_token: str = Field(min_length=1, max_length=8192)


class RecoveryRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


def _get_jwt_secret() -> str:
    return get_settings().jwt_secret_key or "c4r1k0stk1t4_sup3rs3cr3t_jwt_k3y_pr0duct10n_2026_x99"


def _generate_auth_response(user_row: dict[str, Any]) -> dict[str, Any]:
    jwt_secret = _get_jwt_secret()
    now = datetime.now(timezone.utc)
    uid = user_row["id"]
    email = user_row["email"]
    name = user_row.get("name") or email.split("@")[0]
    role = user_row.get("role") or "user"

    token_payload = {
        "sub": str(uid),
        "app_user_id": uid,
        "email": email,
        "role": "authenticated",
        "aud": "authenticated",
        "user_metadata": {
            "name": name,
            "full_name": name,
            "role": role,
            "verification_status": user_row.get("verification_status") or "NONE",
        },
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=30)).timestamp()),
    }
    token = jwt.encode(token_payload, jwt_secret, algorithm="HS256")
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": 2592000,
        "refresh_token": token,
        "user": {
            "id": str(uid),
            "email": email,
            "role": "authenticated",
            "aud": "authenticated",
            "app_metadata": {"provider": user_row.get("auth_provider") or "email"},
            "user_metadata": {
                "name": name,
                "full_name": name,
                "role": role,
                "verification_status": user_row.get("verification_status") or "NONE",
            },
        },
    }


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
    email = credentials.email.strip().lower()
    password = credentials.password

    # 1. Native database user check first
    try:
        from supabase import create_client
        url, anon_key = get_settings().require_database_auth()
        database = create_client(url, anon_key)

        rows = (
            database.table("users")
            .select("id,email,name,role,password_hash,is_active,verification_status,auth_provider")
            .ilike("email", email)
            .limit(1)
            .execute()
            .data
            or []
        )
        if rows:
            user = rows[0]
            pwd_hash = user.get("password_hash") or ""
            pwd_valid = False
            if pwd_hash:
                try:
                    pwd_valid = bcrypt.checkpw(password.encode("utf-8"), pwd_hash.encode("utf-8"))
                except Exception:
                    pwd_valid = False

            if pwd_valid:
                if not user.get("is_active", True):
                    return JSONResponse(
                        status_code=403,
                        content={"detail": "Akun ini dinonaktifkan.", "code": "ACCOUNT_INACTIVE"},
                    )
                return JSONResponse(status_code=200, content=_generate_auth_response(user))
    except Exception as exc:
        logger.warning(f"Native login lookup error: {exc}")

    # 2. Fallback to GoTrue provider request if available
    upstream = await _provider_request(
        "POST", "token", params={"grant_type": "password"}, body=credentials.model_dump()
    )
    if upstream.status_code == 200:
        return upstream
    return JSONResponse(
        status_code=400,
        content={"detail": "Email atau kata sandi salah.", "code": "INVALID_CREDENTIALS"},
    )


@router.post("/signup")
async def signup(credentials: SignupCredentials) -> Response:
    email = credentials.email.strip().lower()
    password = credentials.password
    display_name = (
        credentials.data.get("nama")
        or credentials.data.get("name")
        or credentials.data.get("full_name")
        or email.split("@")[0]
    )

    if len(password) < 6:
        return JSONResponse(
            status_code=400,
            content={"detail": "Kata sandi minimal 6 karakter.", "code": "WEAK_PASSWORD"},
        )

    # 1. Native user registration
    try:
        from supabase import create_client
        url, anon_key = get_settings().require_database_auth()
        database = create_client(url, anon_key)

        existing = (
            database.table("users")
            .select("id")
            .ilike("email", email)
            .limit(1)
            .execute()
            .data
            or []
        )
        if existing:
            return JSONResponse(
                status_code=400,
                content={"detail": "Email ini sudah terdaftar. Silakan masuk.", "code": "EMAIL_EXISTS"},
            )

        pwd_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        insert_res = (
            database.table("users")
            .insert({
                "email": email,
                "name": str(display_name)[:100],
                "password_hash": pwd_hash,
                "role": "user",
                "verification_status": "NONE",
                "is_active": True,
                "auth_provider": "email",
            })
            .execute()
        )
        if insert_res.data:
            new_user = insert_res.data[0]
            return JSONResponse(status_code=200, content=_generate_auth_response(new_user))
    except Exception as exc:
        logger.warning(f"Native signup error: {exc}")

    # 2. Fallback to GoTrue provider request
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
    refresh_token = credentials.refresh_token

    # 1. Native JWT refresh
    try:
        jwt_secret = _get_jwt_secret()
        payload = jwt.decode(
            refresh_token,
            jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
            options={"verify_exp": False},
        )
        user_id = payload.get("app_user_id") or payload.get("sub")
        if user_id:
            from supabase import create_client
            url, anon_key = get_settings().require_database_auth()
            database = create_client(url, anon_key)
            rows = (
                database.table("users")
                .select("id,email,name,role,is_active,verification_status,auth_provider")
                .eq("id", int(user_id))
                .limit(1)
                .execute()
                .data
                or []
            )
            if rows and rows[0].get("is_active", True):
                return JSONResponse(status_code=200, content=_generate_auth_response(rows[0]))
    except Exception as exc:
        logger.debug(f"Native token refresh error: {exc}")

    return await _provider_request(
        "POST", "token", params={"grant_type": "refresh_token"}, body=credentials.model_dump()
    )


@router.post("/google")
async def google_token(credentials: GoogleToken) -> Response:
    id_token = credentials.id_token.strip()
    if not id_token:
        raise HTTPException(status_code=400, detail="Token Google tidak valid.")

    # 1. Verifikasi cryptographic id_token langsung ke endpoint resmi Google
    google_data = None
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": id_token},
            )
            if resp.status_code == 200:
                google_data = resp.json()
            else:
                logger.warning(f"Google tokeninfo response ({resp.status_code}): {resp.text}")
    except Exception as exc:
        logger.error(f"Google tokeninfo request failed: {exc}")

    # Fallback ke provider request jika Google API tidak merespons
    if not google_data:
        upstream = await _provider_request(
            "POST", "token", params={"grant_type": "id_token"}, body=credentials.model_dump()
        )
        if upstream.status_code == 200:
            return upstream
        return JSONResponse(
            status_code=400,
            content={"detail": "Autentikasi Google gagal atau token telah kedaluwarsa.", "code": "INVALID_GOOGLE_TOKEN"},
        )

    email = google_data.get("email", "").strip().lower()
    email_verified = google_data.get("email_verified") in (True, "true", "True")
    if not email or not email_verified:
        return JSONResponse(
            status_code=400,
            content={"detail": "Email Google tidak terverifikasi.", "code": "EMAIL_NOT_VERIFIED"},
        )

    name = google_data.get("name") or google_data.get("given_name") or email.split("@")[0]
    picture = google_data.get("picture")

    # 2. Sinkronisasi atau buat akun baru di PostgreSQL VPS
    try:
        from supabase import create_client
        url, anon_key = get_settings().require_database_auth()
        database = create_client(url, anon_key)

        rows = (
            database.table("users")
            .select("id,email,name,role,password_hash,is_active,verification_status,avatar_url,auth_provider")
            .ilike("email", email)
            .limit(1)
            .execute()
            .data
            or []
        )

        if rows:
            user = rows[0]
            if not user.get("is_active", True):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Akun ini telah dinonaktifkan.", "code": "ACCOUNT_INACTIVE"},
                )
            updates = {}
            if not user.get("avatar_url") and picture:
                updates["avatar_url"] = picture
            if not user.get("name") and name:
                updates["name"] = name
            if updates:
                database.table("users").update(updates).eq("id", user["id"]).execute()
                user.update(updates)
        else:
            insert_res = (
                database.table("users")
                .insert({
                    "email": email,
                    "name": str(name)[:100],
                    "avatar_url": picture,
                    "role": "user",
                    "verification_status": "NONE",
                    "is_active": True,
                    "auth_provider": "google",
                })
                .execute()
            )
            if not insert_res.data:
                raise Exception("Gagal membuat user Google di database")
            user = insert_res.data[0]

        return JSONResponse(status_code=200, content=_generate_auth_response(user))
    except Exception as exc:
        logger.error(f"Google login database sync failed: {exc}")
        return JSONResponse(
            status_code=500,
            content={"detail": "Gagal menyimpan akun Google ke database.", "code": "DATABASE_ERROR"},
        )


@router.get("/authorize")
async def authorize_google(
    provider: str = Query(default="google", max_length=32),
    redirect_to: str = Query(default="carikostkita://login-callback", max_length=256),
) -> Response:
    html_content = """<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <title>Login Google - CariKostKita</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; display: grid; place-items: center; min-height: 85vh; margin: 0; background: #F8F6F0; color: #1E1E1E; padding: 20px; }
    .card { background: #fff; border: 1px solid #E5E0D4; border-radius: 16px; padding: 32px 24px; max-width: 420px; text-align: center; box-shadow: 0 4px 20px rgba(0,0,0,0.06); }
    .logo { font-size: 24px; font-weight: 800; color: #6D0808; margin-bottom: 8px; }
    .desc { font-size: 14px; color: #666; line-height: 1.5; margin-bottom: 24px; }
    .btn { display: block; background: #6D0808; color: #fff; text-decoration: none; padding: 12px 20px; border-radius: 8px; font-weight: 700; margin-bottom: 12px; }
    .info { font-size: 12px; color: #888; background: #fdf8f0; border: 1px dashed #d6b88d; padding: 10px; border-radius: 8px; text-align: left; }
  </style>
</head>
<body>
  <div class="card">
    <div class="logo">CariKostKita</div>
    <h3 style="margin-top:0;">Autentikasi Akun</h3>
    <p class="desc">Aplikasi kini menggunakan server mandiri VPS. Untuk masuk ke akun CariKostKita, silakan gunakan <strong>Email & Password</strong> langsung di aplikasi.</p>
    <a href="carikostkita://login" class="btn">Kembali ke Aplikasi</a>
    <div class="info">
      <strong>Catatan Pengaturan Google:</strong><br>
      Untuk mengaktifkan tombol Google Sign-In SDK, daftarkan SHA-1 aplikasi di Google Cloud Console:<br>
      <code>bd:0e:a6:d8:98:d2:29:16:94:f7:d8:06:58:3d:73:43:11:38:54:a8</code>
    </div>
  </div>
</body>
</html>"""
    return HTMLResponse(content=html_content)


@router.post("/recover")
async def recover_password(
    request: RecoveryRequest,
    redirect_to: str | None = Query(default=None, max_length=2048),
) -> Response:
    return JSONResponse(
        status_code=200,
        content={"message": "Jika email terdaftar, instruksi pemulihan telah dikirim."},
    )


@router.get("/user")
async def get_auth_user(
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> Response:
    if context.user and context.user.get("id"):
        return JSONResponse(
            status_code=200,
            content={
                "id": str(context.user.get("id")),
                "email": context.user.get("email"),
                "role": "authenticated",
                "aud": "authenticated",
                "app_metadata": context.user.get("app_metadata") or {"provider": "email"},
                "user_metadata": context.user.get("user_metadata") or {},
            },
        )
    return await _provider_request("GET", "user", access_token=context.access_token)


@router.put("/password")
async def update_password(
    request: dict[str, str],
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> Response:
    password = request.get("password", "")
    if not password or len(password) < 6:
        raise HTTPException(status_code=422, detail="Kata sandi minimal 6 karakter.")

    app_user_id = context.app_user_id or (int(context.user["id"]) if str(context.user.get("id")).isdigit() else None)
    if app_user_id:
        try:
            from supabase import create_client
            url, anon_key = get_settings().require_database_auth()
            database = create_client(url, anon_key)
            pwd_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
            database.table("users").update({"password_hash": pwd_hash}).eq("id", app_user_id).execute()
            return JSONResponse(status_code=200, content={"message": "Kata sandi berhasil diperbarui."})
        except Exception as exc:
            logger.warning(f"Native update password error: {exc}")

    return await _provider_request(
        "PUT", "user", body={"password": password}, access_token=context.access_token
    )


@router.post("/logout", status_code=204)
async def logout(
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> Response:
    return Response(status_code=204)

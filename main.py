"""CariKostKita FastAPI entry point.

Business endpoints deliberately remain absent until the production Supabase
schema, authentication method, and RLS policies are verified.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from app.auth import get_current_user
from app.auth_routes import router as auth_router
from app.admin_auth import router as admin_auth_router
from app.admin_kosts import router as admin_kosts_router
from app.admin_users import router as admin_users_router
from app.chats import router as chats_router
from app.config import get_settings
from app.favorites import router as favorites_router
from app.kosts import router as kost_router
from app.portal import PORTAL_HTML
from app.profiles import router as profile_router

logger = logging.getLogger("carikostkita_api")

app = FastAPI(
    title="CariKostKita API",
    version="0.3.0",
    description=(
        "FastAPI backend CariKostKita. Menyediakan Supabase Auth adapter, "
        "konfigurasi publik landing, katalog kost, favorit, dan validasi access token. "
        "Fitur domain lain belum tersedia sampai tercantum di OpenAPI."
    ),
    openapi_tags=[
        {"name": "health", "description": "Pemeriksaan ketersediaan layanan."},
        {"name": "public", "description": "Konfigurasi publik untuk Landing Page."},
        {"name": "auth", "description": "Adapter autentikasi Supabase yang dibatasi ke operasi eksplisit."},
        {"name": "kost", "description": "Katalog listing publik yang disetujui."},
        {"name": "favorites", "description": "Favorit pengguna terikat token dan RLS."},
        {"name": "chats", "description": "Kontrak baca chat; dinonaktifkan sampai Auth UUID terpetakan aman ke ID numerik aplikasi."},
        {"name": "admin-auth", "description": "Login/session admin dengan role dari public.users."},
        {"name": "admin-kosts", "description": "Pembacaan data moderasi dengan role admin dan RLS Supabase."},
        {"name": "admin-users", "description": "Daftar pengguna admin baca-saja dengan role dan RLS Supabase."},
        {"name": "profile", "description": "Identitas pengguna dengan token Supabase tervalidasi."},
    ],
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)
app.include_router(kost_router)
app.include_router(favorites_router)
app.include_router(chats_router)
app.include_router(auth_router)
app.include_router(admin_auth_router)
app.include_router(admin_kosts_router)
app.include_router(admin_users_router)
app.include_router(profile_router)


def error_response(status_code: int, detail: str, code: str) -> JSONResponse:
    """Return an intentionally small, non-sensitive API error."""
    return JSONResponse(status_code=status_code, content={"detail": detail, "code": code})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _request: Request, _exc: RequestValidationError
) -> JSONResponse:
    return error_response(422, "Request validation failed.", "VALIDATION_ERROR")


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    if isinstance(exc.detail, dict) and {"detail", "code"}.issubset(exc.detail):
        content = exc.detail
    else:
        content = {"detail": exc.detail}
    return JSONResponse(status_code=exc.status_code, content=content, headers=exc.headers)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    # Keep exception details out of responses. Do not log headers or environment values.
    logger.exception("Unhandled request error")
    return error_response(500, "An unexpected error occurred.", "INTERNAL_ERROR")


@app.middleware("http")
async def public_landing_cors(request: Request, call_next: Any) -> Response:
    """Allow browser reads of public config without opening authenticated APIs to CORS."""
    if request.url.path not in {"/settings", "/latest-release"}:
        return await call_next(request)

    if request.method == "OPTIONS":
        response = Response(status_code=204)
    else:
        response = await call_next(request)
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Accept, Content-Type"
    response.headers["Access-Control-Max-Age"] = "600"
    return response


@app.get("/health", tags=["health"])
async def health() -> dict[str, Any]:
    """Public liveness probe without database, storage, or configuration detail."""
    return {"status": "ok", "service": "carikostkita-api"}


@app.get("/settings", tags=["public"])
async def public_settings() -> dict[str, Any]:
    """Public, non-sensitive settings consumed by the landing page."""
    return {
        "success": True,
        "data": {"contact_whatsapp": get_settings().public_contact_whatsapp},
    }


@app.get("/latest-release", tags=["public"])
async def latest_release() -> dict[str, Any]:
    """Public APK download location consumed by the landing page."""
    return {
        "success": True,
        "data": {"apk_url": get_settings().public_apk_url},
    }


@app.get("/favicon.ico", include_in_schema=False)
async def favicon() -> RedirectResponse:
    """Serve the static brand icon without requiring a favicon binary."""
    return RedirectResponse(url="/favicon.svg", status_code=307)


async def _legacy_home_markup() -> str:
    """Previous portal markup kept temporarily for straightforward diff review."""
    return """<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#101a16">
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <title>CariKostKita API</title>
  <style>
    :root{color-scheme:dark;--bg:#101a16;--panel:#17231e;--line:#304239;--text:#f2f7f3;--muted:#aab9af;--green:#b8ef72;--blue:#9bc8ff}
    *{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 75% 0%,#30472c 0,transparent 36%),var(--bg);color:var(--text);font:16px/1.6 "Segoe UI",system-ui,sans-serif}
    main{width:min(1040px,calc(100% - 40px));margin:auto;padding:64px 0 48px}.eyebrow{color:var(--green);font:600 12px/1.4 ui-monospace,monospace;letter-spacing:.14em;text-transform:uppercase}
    h1{font-size:clamp(38px,7vw,72px);line-height:1.03;letter-spacing:-.055em;max-width:760px;margin:18px 0}p{color:var(--muted);max-width:650px}.actions{display:flex;gap:12px;flex-wrap:wrap;margin:30px 0 44px}
    a{color:inherit;text-decoration:none}.button{display:inline-flex;align-items:center;min-height:48px;padding:0 18px;border-radius:9px;background:var(--green);color:#172114;font-weight:700;transition:transform .2s,filter .2s}.button:hover{transform:translateY(-2px);filter:brightness(1.06)}.button.secondary{background:transparent;color:var(--text);border:1px solid var(--line)}
    h2{font-size:20px;letter-spacing:-.02em;margin:0 0 14px}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}.card{border:1px solid var(--line);border-radius:12px;background:linear-gradient(145deg,#1c2a23,var(--panel));padding:20px}.method{font:700 11px ui-monospace,monospace;color:var(--green);letter-spacing:.08em}.card h3{font-size:17px;margin:10px 0 4px}.card p{font-size:14px;margin:0}.foot{border-top:1px solid var(--line);margin-top:40px;padding-top:18px;font:12px ui-monospace,monospace;color:var(--muted)}
    code{color:var(--blue)}:focus-visible{outline:3px solid var(--blue);outline-offset:3px}@media(max-width:700px){main{padding-top:42px}.grid{grid-template-columns:1fr}.actions a{flex:1;justify-content:center}}@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;transition:none!important}}
  </style>
</head>
<body><main>
  <div class="eyebrow">CariKostKita · Developer API</div>
  <h1>API layanan CariKostKita.</h1>
  <p>Backend REST untuk aplikasi CariKostKita. Jelajahi kontrak endpoint interaktif, cek status layanan, dan mulai integrasi dari dokumentasi berikut.</p>
  <div class="actions"><a class="button" href="/docs">Buka dokumentasi API <span aria-hidden="true">&nbsp;↗</span></a><a class="button secondary" href="/health">Cek status API</a></div>
  <h2>Endpoint tersedia</h2>
  <section class="grid" aria-label="Daftar endpoint">
    <article class="card"><div class="method">GET</div><h3><a href="/health"><code>/health</code></a></h3><p>Pemeriksaan status layanan tanpa kredensial.</p></article>
    <article class="card"><div class="method">GET</div><h3><a href="/docs"><code>/docs</code></a></h3><p>Dokumentasi OpenAPI interaktif untuk melihat dan mencoba endpoint.</p></article>
    <article class="card"><div class="method">GET · AUTH</div><h3><code>/api/v1/me</code></h3><p>Identitas pengguna dari access token Supabase yang tervalidasi.</p></article>
  </section>
  <section class="card" style="margin-top:14px" aria-labelledby="status-title">
    <h2 id="status-title">Status integrasi</h2>
    <p><strong style="color:var(--green)">Aktif:</strong> health check dan validasi identitas.</p>
    <p><strong>Belum tersedia:</strong> data kost, dashboard admin, akun, chat, laporan, konfigurasi landing page, dan rilis APK. Jangan arahkan aplikasi produksi ke endpoint tersebut sebelum kontraknya muncul di dokumentasi.</p>
    <p>Gunakan <a href="/openapi.json"><code>/openapi.json</code></a> untuk melihat kontrak mesin yang sama dengan Swagger UI.</p>
  </section>
  <div class="foot">CariKostKita API · HTTPS · OpenAPI</div>
</main></body></html>"""


@app.get("/", include_in_schema=False, response_class=HTMLResponse)
async def home() -> HTMLResponse:
    """Render the developer portal with live routes and client migration scope."""
    return HTMLResponse(PORTAL_HTML)


@app.get("/api/v1/me", tags=["profile"])
def read_current_user(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """Return the identity verified by Supabase Auth Project A."""
    return {"data": current_user}

"""CariKostKita FastAPI entry point.

Business endpoints deliberately remain absent until the production Supabase
schema, authentication method, and RLS policies are verified.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.auth import get_current_user

logger = logging.getLogger("carikostkita_api")

app = FastAPI(
    title="CariKostKita API",
    version="0.1.0",
    description="API backend CariKostKita. Business endpoints are enabled only after schema audit.",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)


def error_response(status_code: int, detail: str, code: str) -> JSONResponse:
    """Return an intentionally small, non-sensitive API error."""
    return JSONResponse(status_code=status_code, content={"detail": detail, "code": code})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _request: Request, _exc: RequestValidationError
) -> JSONResponse:
    return error_response(422, "Request validation failed.", "VALIDATION_ERROR")


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    # Keep exception details out of responses. Do not log headers or environment values.
    logger.exception("Unhandled request error")
    return error_response(500, "An unexpected error occurred.", "INTERNAL_ERROR")


@app.get("/health", tags=["health"])
async def health() -> dict[str, Any]:
    """Public liveness probe without database, storage, or configuration detail."""
    return {"status": "ok", "service": "carikostkita-api"}


@app.get("/api/v1/me", tags=["profile"])
def read_current_user(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """Return the identity verified by Supabase Auth Project A."""
    return {"data": current_user}

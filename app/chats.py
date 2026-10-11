"""Chat routes fail closed until the Auth UUID-to-numeric user mapping exists."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from app.auth import AuthenticatedContext, get_authenticated_context

router = APIRouter(prefix="/api/v1/chats", tags=["chats"])

def _identity_mapping_required() -> HTTPException:
    """Numeric application IDs cannot be inferred safely from an Auth UUID."""
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={
            "detail": "Chat access requires a verified Auth-to-user ID mapping.",
            "code": "IDENTITY_MAPPING_REQUIRED",
        },
    )

@router.get("")
def list_chats(
    _context: AuthenticatedContext = Depends(get_authenticated_context),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List chats once a trusted Auth-to-app-user ID mapping is installed."""
    raise _identity_mapping_required()


@router.get("/{chat_id}")
def read_chat(
    chat_id: int = Path(ge=1),
    _context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """Read a conversation after a trusted numeric identity mapping is installed."""
    raise _identity_mapping_required()


@router.get("/{chat_id}/messages")
def list_chat_messages(
    chat_id: int = Path(ge=1),
    _context: AuthenticatedContext = Depends(get_authenticated_context),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, Any]:
    """Read messages after a trusted numeric identity mapping is installed."""
    raise _identity_mapping_required()

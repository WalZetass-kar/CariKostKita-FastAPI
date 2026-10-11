"""Participant-scoped read endpoints for the verified numeric chat schema."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from app.auth import AuthenticatedContext, get_app_user_id, get_authenticated_context

logger = logging.getLogger("carikostkita_api.chats")
router = APIRouter(prefix="/api/v1/chats", tags=["chats"])
CHAT_COLUMNS = "id,kost_id,user_id,owner_id,last_message,last_message_at,created_at"
MESSAGE_COLUMNS = "id,chat_id,sender_id,message,is_read,created_at"


def _unavailable() -> HTTPException:
    logger.warning("Supabase chat query failed")
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"detail": "Chat data is temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
    )


@router.get("")
def list_chats(
    context: AuthenticatedContext = Depends(get_authenticated_context),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List only conversations visible to the caller under database RLS."""
    get_app_user_id(context)  # Fail explicitly if the Auth UUID has no trusted bridge.
    start = (page - 1) * page_size
    try:
        rows = (
            context.database.table("chats")
            .select(CHAT_COLUMNS)
            .order("last_message_at", desc=True, nullsfirst=False)
            .order("created_at", desc=True)
            .range(start, start + page_size)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc
    has_more = len(rows) > page_size
    return {
        "data": rows[:page_size],
        "pagination": {"page": page, "page_size": page_size, "has_more": has_more},
    }


@router.get("/{chat_id}")
def read_chat(
    chat_id: int = Path(ge=1),
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """Read a conversation; RLS decides participation, never a client user ID."""
    get_app_user_id(context)
    try:
        rows = (
            context.database.table("chats")
            .select(CHAT_COLUMNS)
            .eq("id", chat_id)
            .limit(1)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc
    if not rows:
        raise HTTPException(status_code=404, detail="Chat not found.")
    return {"data": rows[0]}


@router.get("/{chat_id}/messages")
def list_chat_messages(
    chat_id: int = Path(ge=1),
    context: AuthenticatedContext = Depends(get_authenticated_context),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, Any]:
    """Page messages in chronological order, bounded by participant RLS."""
    get_app_user_id(context)
    start = (page - 1) * page_size
    try:
        rows = (
            context.database.table("messages")
            .select(MESSAGE_COLUMNS)
            .eq("chat_id", chat_id)
            .order("created_at", desc=False)
            .range(start, start + page_size)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc
    has_more = len(rows) > page_size
    return {
        "data": rows[:page_size],
        "pagination": {"page": page, "page_size": page_size, "has_more": has_more},
    }

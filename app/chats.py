"""Participant-scoped read endpoints for chats and messages."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import AuthenticatedContext, get_authenticated_context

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


def _legacy_chat_shape(row: dict[str, Any]) -> dict[str, Any]:
    """Adapt production's `user_id` field to the older Android DTO name."""
    return {**row, "pencari_id": row.get("user_id")}


def _participant_chat(
    context: AuthenticatedContext, chat_id: UUID
) -> dict[str, Any] | None:
    user_id = context.user["id"]
    try:
        rows = (
            context.database.table("chats")
            .select(CHAT_COLUMNS)
            .eq("id", str(chat_id))
            .or_(f"user_id.eq.{user_id},owner_id.eq.{user_id}")
            .limit(1)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc
    return rows[0] if rows else None


@router.get("")
def list_chats(
    context: AuthenticatedContext = Depends(get_authenticated_context),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List conversations for the authenticated participant, with RLS preserved."""
    user_id = context.user["id"]
    start = (page - 1) * page_size
    try:
        rows = (
            context.database.table("chats")
            .select(CHAT_COLUMNS)
            .or_(f"user_id.eq.{user_id},owner_id.eq.{user_id}")
            .order("last_message_at", desc=True, nullsfirst=False)
            .range(start, start + page_size)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc
    has_more = len(rows) > page_size
    return {
        "data": [_legacy_chat_shape(row) for row in rows[:page_size]],
        "pagination": {"page": page, "page_size": page_size, "has_more": has_more},
    }


@router.get("/{chat_id}")
def read_chat(
    chat_id: UUID,
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """Read one conversation only when the caller is one of its participants."""
    row = _participant_chat(context, chat_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Chat not found.")
    return {"data": _legacy_chat_shape(row)}


@router.get("/{chat_id}/messages")
def list_chat_messages(
    chat_id: UUID,
    context: AuthenticatedContext = Depends(get_authenticated_context),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, Any]:
    """Read messages after verifying chat membership; database RLS also applies."""
    if _participant_chat(context, chat_id) is None:
        raise HTTPException(status_code=404, detail="Chat not found.")

    start = (page - 1) * page_size
    try:
        rows = (
            context.database.table("messages")
            .select(MESSAGE_COLUMNS)
            .eq("chat_id", str(chat_id))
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

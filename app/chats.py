"""Participant-scoped read endpoints for the verified numeric chat schema."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel, ConfigDict, Field

from app.auth import AuthenticatedContext, get_app_user_id, get_authenticated_context

logger = logging.getLogger("carikostkita_api.chats")
router = APIRouter(prefix="/api/v1/chats", tags=["chats"])
CHAT_COLUMNS = "id,kost_id,user_id,owner_id,last_message,last_message_at,created_at"
MESSAGE_COLUMNS = "id,chat_id,sender_id,message,is_read,created_at"


class CreateChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kost_id: int = Field(gt=0)


class SendMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=4000)


def _unavailable() -> HTTPException:
    logger.warning("Supabase chat query failed")
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"detail": "Chat data is temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
    )


def _enrich_chats(context: AuthenticatedContext, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Add optional display fields using the same participant-scoped JWT/RLS client."""
    if not rows:
        return rows
    try:
        user_ids = sorted({int(value) for row in rows for value in (row.get("user_id"), row.get("owner_id")) if value is not None})
        kost_ids = sorted({int(row["kost_id"]) for row in rows if row.get("kost_id") is not None})
        users = context.database.table("users").select("id,name,role,avatar_url").in_("id", user_ids).execute().data or []
        kosts = context.database.table("kosts").select("id,name,thumbnail_url").in_("id", kost_ids).execute().data or []
        user_by_id = {int(row["id"]): row for row in users}
        kost_by_id = {int(row["id"]): row for row in kosts}
        for row in rows:
            seeker = user_by_id.get(int(row["user_id"]))
            owner = user_by_id.get(int(row["owner_id"]))
            kost = kost_by_id.get(int(row["kost_id"]))
            row["pencari_name"] = seeker.get("name") if seeker else None
            row["owner_name"] = owner.get("name") if owner else None
            row["pencari_avatar_url"] = seeker.get("avatar_url") if seeker else None
            row["owner_avatar_url"] = owner.get("avatar_url") if owner else None
            row["owner_role"] = owner.get("role") if owner else None
            row["nama_kost"] = kost.get("name") if kost else None
            row["thumbnail_url"] = kost.get("thumbnail_url") if kost else None
    except Exception:
        # These fields are presentation-only; the core RLS-scoped chat result remains valid.
        logger.info("Optional chat display enrichment was unavailable")
    return rows


@router.get("")
def list_chats(
    context: AuthenticatedContext = Depends(get_authenticated_context),
    kost_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List only conversations visible to the caller under database RLS."""
    get_app_user_id(context)  # Fail explicitly if the Auth UUID has no trusted bridge.
    start = (page - 1) * page_size
    try:
        query = context.database.table("chats").select(CHAT_COLUMNS)
        if kost_id is not None:
            query = query.eq("kost_id", kost_id)
        rows = (
            query.order("last_message_at", desc=True, nullsfirst=False)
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
        "data": _enrich_chats(context, rows[:page_size]),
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
    return {"data": _enrich_chats(context, rows)[0]}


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


@router.post("", status_code=status.HTTP_201_CREATED)
def create_chat(
    request: CreateChatRequest,
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """Start or reuse a conversation as a seeker; owner identity comes from the kost row."""
    app_user_id = get_app_user_id(context)
    try:
        kost_rows = (
            context.database.table("kosts")
            .select("id,owner_id,verification_status,status")
            .eq("id", request.kost_id)
            .eq("verification_status", "APPROVED")
            .neq("status", "TIDAK_AKTIF")
            .limit(1)
            .execute()
            .data
            or []
        )
        if not kost_rows:
            raise HTTPException(status_code=404, detail="Kost not found.")
        owner_id = int(kost_rows[0]["owner_id"])
        if owner_id == app_user_id:
            raise HTTPException(status_code=403, detail="You cannot start a chat with your own kost.")
        existing = (
            context.database.table("chats")
            .select(CHAT_COLUMNS)
            .eq("kost_id", request.kost_id)
            .eq("user_id", app_user_id)
            .eq("owner_id", owner_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        if existing:
            return {"data": _enrich_chats(context, existing)[0], "created": False}
        rows = (
            context.database.table("chats")
            .insert({"kost_id": request.kost_id, "user_id": app_user_id, "owner_id": owner_id})
            .select(CHAT_COLUMNS)
            .limit(1)
            .execute()
            .data
            or []
        )
        if rows:
            return {"data": _enrich_chats(context, rows)[0], "created": True}
        # Tolerate a concurrent create without weakening participant RLS.
        existing = (
            context.database.table("chats")
            .select(CHAT_COLUMNS)
            .eq("kost_id", request.kost_id)
            .eq("user_id", app_user_id)
            .eq("owner_id", owner_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        if existing:
            return {"data": _enrich_chats(context, existing)[0], "created": False}
    except HTTPException:
        raise
    except Exception as exc:
        raise _unavailable() from exc
    raise _unavailable()


@router.post("/{chat_id}/messages", status_code=status.HTTP_201_CREATED)
def send_chat_message(
    request: SendMessageRequest,
    chat_id: int = Path(ge=1),
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """Send a message as the authenticated participant; sender_id is server-derived."""
    app_user_id = get_app_user_id(context)
    message = request.message.strip()
    if not message:
        raise HTTPException(status_code=422, detail="Message cannot be blank.")
    try:
        chat = (
            context.database.table("chats")
            .select("id")
            .eq("id", chat_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        if not chat:
            raise HTTPException(status_code=404, detail="Chat not found.")
        rows = (
            context.database.table("messages")
            .insert({"chat_id": chat_id, "sender_id": app_user_id, "message": message})
            .select(MESSAGE_COLUMNS)
            .limit(1)
            .execute()
            .data
            or []
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise _unavailable() from exc
    if not rows:
        raise _unavailable()
    return {"data": rows[0]}


@router.patch("/{chat_id}/read")
def mark_chat_read(
    chat_id: int = Path(ge=1),
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, bool]:
    """Mark only the other participant's messages as read; never accepts a user ID."""
    app_user_id = get_app_user_id(context)
    try:
        chat = (
            context.database.table("chats")
            .select("id")
            .eq("id", chat_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        if not chat:
            raise HTTPException(status_code=404, detail="Chat not found.")
        context.database.table("messages").update({"is_read": True}).eq(
            "chat_id", chat_id
        ).neq("sender_id", app_user_id).eq("is_read", False).execute()
    except HTTPException:
        raise
    except Exception as exc:
        raise _unavailable() from exc
    return {"success": True}

"""Public catalog endpoints backed by Supabase RLS-protected tables."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from app.supabase_client import get_database_client

logger = logging.getLogger("carikostkita_api.kosts")
router = APIRouter(prefix="/api/v1/kost", tags=["kost"])

# Explicit allowlist based on the configured production table's verified columns.
# The Android DTO/migrations use a different schema (e.g. `nama_kost` / `alamat`
# and `harga` do not exist here), so this endpoint intentionally returns the
# actual API model until a reviewed schema migration maps the legacy fields.
PUBLIC_KOST_COLUMNS = (
    "id,owner_id,name,address,description,no_whatsapp,latitude,longitude,status,"
    "verification_status,province,city,district,village,total_kamar,kamar_tersedia,"
    "thumbnail_url,image_urls,facilities,created_at,updated_at,rating_avg,rating_count"
)


ROOM_COLUMNS = "id,kost_id,name,room_type,price,status,created_at"


def _enrich_kost(row: dict[str, Any]) -> dict[str, Any]:
    """Add backward-compatible aliases for Android client if standard columns exist."""
    enriched = dict(row)
    if "name" in row and "nama_kost" not in enriched:
        enriched["nama_kost"] = row["name"]
    if "address" in row and "alamat" not in enriched:
        enriched["alamat"] = row["address"]
    if "province" in row and "provinsi" not in enriched:
        enriched["provinsi"] = row["province"]
    if "city" in row and "kota" not in enriched:
        enriched["kota"] = row["city"]
    if "district" in row and "kecamatan" not in enriched:
        enriched["kecamatan"] = row["district"]
    if "village" in row and "kelurahan" not in enriched:
        enriched["kelurahan"] = row["village"]
    if "description" in row and "deskripsi" not in enriched:
        enriched["deskripsi"] = row["description"]
    if "gender_type" in row and "tipe_kost" not in enriched:
        enriched["tipe_kost"] = row["gender_type"]
    if "facilities" in row and "fasilitas" not in enriched:
        enriched["fasilitas"] = row["facilities"]
    return enriched


def _public_query() -> Any:
    return (
        get_database_client()
        .table("kosts")
        .select(PUBLIC_KOST_COLUMNS)
        .eq("verification_status", "APPROVED")
        .neq("status", "TIDAK_AKTIF")
    )


def _unavailable() -> HTTPException:
    logger.warning("Supabase public kost query failed")
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"detail": "Kost data is temporarily unavailable.", "code": "DATA_UNAVAILABLE"},
    )


@router.get("")
def list_public_kost(
    q: str | None = Query(default=None, max_length=100),
    provinsi: str | None = Query(default=None, max_length=100),
    kota: str | None = Query(default=None, max_length=100),
    kecamatan: str | None = Query(default=None, max_length=100),
    tipe_kost: str | None = Query(default=None, max_length=50),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """Return approved, active listings with bounded pagination and filters."""
    query = _public_query()
    if q and q.strip():
        keyword = q.strip().replace("%", "\\%").replace("_", "\\_")
        query = query.ilike("name", f"%{keyword}%")
    for column, value in (
        ("province", provinsi),
        ("city", kota),
        ("district", kecamatan),
    ):
        if value and value.strip():
            query = query.ilike(column, value.strip())

    start = (page - 1) * page_size
    try:
        rows = query.order("created_at", desc=True).range(start, start + page_size).execute().data or []
    except Exception as exc:
        raise _unavailable() from exc

    has_more = len(rows) > page_size
    data = [_enrich_kost(r) for r in rows[:page_size]]
    return {
        "data": data,
        "pagination": {"page": page, "page_size": page_size, "has_more": has_more},
    }


@router.get("/{kost_id}")
def read_public_kost(kost_id: str) -> dict[str, Any]:
    """Return one approved listing; pending/rejected listings remain private."""
    try:
        rows = (
            _public_query()
            .eq("id", kost_id)
            .limit(1)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc

    if not rows:
        raise HTTPException(status_code=404, detail="Kost not found.")
    return {"data": _enrich_kost(rows[0])}


@router.get("/{kost_id}/rooms")
def list_public_kost_rooms(kost_id: str) -> dict[str, Any]:
    """Return room inventory for one approved listing."""
    try:
        rows = (
            get_database_client()
            .table("rooms")
            .select(ROOM_COLUMNS)
            .eq("kost_id", kost_id)
            .neq("status", "TIDAK_AKTIF")
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise _unavailable() from exc
    return {"data": rows}


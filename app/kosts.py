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
    "thumbnail_url,image_urls,facilities,gender_type,created_at,updated_at,rating_avg,rating_count,"
    "price_min,price_max"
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

    # Compute starting and range prices
    p_min = row.get("price_min")
    p_max = row.get("price_max")
    if p_min is not None and float(p_min) > 0:
        min_f = float(p_min)
        max_f = float(p_max) if p_max is not None and float(p_max) > 0 else min_f
        enriched["price"] = min_f
        enriched["harga"] = min_f
        enriched["price_min"] = min_f
        enriched["price_max"] = max_f
    else:
        rooms_data = row.get("rooms")
        if isinstance(rooms_data, list) and rooms_data:
            valid_prices = [
                float(rm["price"])
                for rm in rooms_data
                if isinstance(rm, dict) and rm.get("price") is not None and float(rm["price"]) > 0
            ]
            if valid_prices:
                min_f = min(valid_prices)
                max_f = max(valid_prices)
                enriched["price"] = min_f
                enriched["harga"] = min_f
                enriched["price_min"] = min_f
                enriched["price_max"] = max_f
        elif "price" in row and row["price"] is not None and float(row["price"]) > 0:
            val = float(row["price"])
            enriched["harga"] = val
            enriched["price"] = val
            enriched["price_min"] = val
            enriched["price_max"] = val
        elif "harga" in row and row["harga"] is not None and float(row["harga"]) > 0:
            val = float(row["harga"])
            enriched["price"] = val
            enriched["harga"] = val
            enriched["price_min"] = val
            enriched["price_max"] = val
        elif "price_min" in row:
            enriched["price_min"] = float(p_min or 0)
            enriched["price_max"] = float(p_max or 0)

    # Extract up to 3 prominent top facilities
    raw_fac = row.get("facilities") or row.get("fasilitas")
    fac_names: list[str] = []
    if isinstance(raw_fac, list):
        for item in raw_fac:
            if isinstance(item, str) and item.strip():
                fac_names.append(item.strip())
            elif isinstance(item, dict):
                n = item.get("name") or item.get("nama_fasilitas")
                if n and str(n).strip():
                    fac_names.append(str(n).strip())
    elif isinstance(raw_fac, str) and raw_fac.strip():
        fac_names = [x.strip() for x in raw_fac.split(",") if x.strip()]

    if fac_names:
        priority_order = [
            "kamar mandi dalam", "ac", "wifi", "air panas", "kasur", "lemari",
            "kloset duduk", "parkir mobil", "parkir motor", "dapur"
        ]
        sorted_facs = sorted(
            fac_names,
            key=lambda fn: next((i for i, p in enumerate(priority_order) if p in fn.lower()), 999)
        )
        enriched["top_facilities"] = sorted_facs[:3]

    return enriched



def _public_query() -> Any:
    return (
        get_database_client()
        .table("kosts")
        .select(PUBLIC_KOST_COLUMNS + ",rooms(price,room_type,status)", count="exact")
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
    harga_min: float | None = Query(default=None, ge=0),
    harga_max: float | None = Query(default=None, ge=0),
    fasilitas: str | None = Query(default=None, max_length=255),
    hanya_tersedia: bool | None = Query(default=None),
    sort: str | None = Query(default="TERBARU", max_length=20),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=1000),
) -> dict[str, Any]:
    """Return approved, active listings with bounded pagination and advanced filters."""
    query = _public_query()

    if q and q.strip():
        keyword = q.strip().replace("%", "\\%").replace("_", "\\_").replace(",", " ")
        query = query.or_(
            f"name.ilike.%{keyword}%,address.ilike.%{keyword}%,district.ilike.%{keyword}%,village.ilike.%{keyword}%"
        )

    for column, value in (
        ("province", provinsi),
        ("city", kota),
        ("district", kecamatan),
    ):
        if value and value.strip():
            query = query.ilike(column, value.strip())

    if tipe_kost and tipe_kost.strip() and tipe_kost.upper() != "ALL":
        query = query.eq("gender_type", tipe_kost.strip().upper())

    if hanya_tersedia:
        query = query.or_("kamar_tersedia.gt.0,kamar_tersedia.is.null").neq("status", "PENUH")

    sort_upper = (sort or "TERBARU").strip().upper()
    if sort_upper == "RATING":
        query = query.order("rating_avg", desc=True).order("created_at", desc=True)
    else:
        query = query.order("created_at", desc=True)

    needs_client_filtering = (
        (harga_min is not None and harga_min > 0)
        or (harga_max is not None and harga_max > 0)
        or bool(fasilitas and fasilitas.strip())
        or sort_upper in ("TERMURAH", "TERMAHAL")
    )

    start = 0 if needs_client_filtering else (page - 1) * page_size
    fetch_limit = 1000 if needs_client_filtering else page_size
    try:
        res = query.range(start, start + fetch_limit).execute()
        rows = res.data or []
        total_count = getattr(res, "count", None)
    except Exception as exc:
        raise _unavailable() from exc

    enriched_rows = [_enrich_kost(r) for r in rows]

    # Filter price range
    if harga_min is not None and harga_min > 0:
        enriched_rows = [r for r in enriched_rows if (r.get("harga") or 0) >= harga_min]
    if harga_max is not None and harga_max > 0:
        enriched_rows = [r for r in enriched_rows if (r.get("harga") or 0) <= harga_max]

    # Filter facilities checklist
    if fasilitas and fasilitas.strip():
        req_facilities = [f.strip().lower() for f in fasilitas.split(",") if f.strip()]
        if req_facilities:
            def _has_all_facilities(row_facilities: Any) -> bool:
                if not row_facilities:
                    return False
                items: list[str] = []
                if isinstance(row_facilities, list):
                    for item in row_facilities:
                        if isinstance(item, str):
                            items.append(item.lower())
                        elif isinstance(item, dict) and "name" in item:
                            items.append(str(item["name"]).lower())
                        elif isinstance(item, dict) and "nama_fasilitas" in item:
                            items.append(str(item["nama_fasilitas"]).lower())
                elif isinstance(row_facilities, str):
                    items = [x.strip().lower() for x in row_facilities.split(",")]
                return all(any(rf in item for item in items) for rf in req_facilities)

            enriched_rows = [r for r in enriched_rows if _has_all_facilities(r.get("facilities") or r.get("fasilitas"))]

    # Sort results
    if sort_upper == "TERMURAH":
        enriched_rows.sort(key=lambda r: float(r.get("harga") or 0))
    elif sort_upper == "TERMAHAL":
        enriched_rows.sort(key=lambda r: float(r.get("harga") or 0), reverse=True)
    elif sort_upper == "RATING":
        enriched_rows.sort(key=lambda r: float(r.get("rating_avg") or 0), reverse=True)

    paginated_start = (page - 1) * page_size if needs_client_filtering else 0
    final_data = enriched_rows[paginated_start : paginated_start + page_size]
    if needs_client_filtering:
        has_more = len(enriched_rows) > (paginated_start + page_size)
    elif total_count is not None:
        has_more = (start + len(final_data)) < total_count
    else:
        has_more = len(rows) > page_size

    return {
        "data": final_data,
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


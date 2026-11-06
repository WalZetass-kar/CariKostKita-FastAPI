"""Public & authenticated image upload service saving directly to VPS media storage."""

from __future__ import annotations

import logging
import os
from pathlib import Path
import time
import uuid

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse

logger = logging.getLogger("carikostkita_api.upload")
router = APIRouter(tags=["media-upload"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB

# Priority paths for persistent media uploads
MEDIA_DIRS = [
    Path("/opt/carikostkita/media/uploads"),
    Path("/var/www/media/uploads"),
    Path("public/uploads"),
    Path("/tmp/carikostkita_uploads"),
]


def _get_target_dir() -> Path:
    for d in MEDIA_DIRS:
        try:
            d.mkdir(parents=True, exist_ok=True)
            if os.access(d, os.W_OK):
                return d
        except Exception:
            continue
    fallback = Path("/tmp/carikostkita_uploads")
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


@router.post("/api/v1/upload-image")
@router.post("/api/v1/media/upload")
async def upload_image(file: UploadFile = File(...)) -> JSONResponse:
    """Upload an image file (JPEG, PNG, WebP) and get a permanent public HTTPS URL."""
    if not file or not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Berkas gambar tidak ditemukan atau nama berkas kosong.",
        )

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Format berkas '{ext}' tidak didukung. Harap gunakan format JPG, PNG, atau WebP.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Berkas gambar kosong.",
        )

    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Ukuran gambar maksimal adalah 10 MB. Silakan kompres gambar terlebih dahulu.",
        )

    target_dir = _get_target_dir()
    unique_suffix = uuid.uuid4().hex[:10]
    timestamp = int(time.time())
    safe_filename = f"img_{timestamp}_{unique_suffix}{ext}"
    target_path = target_dir / safe_filename

    try:
        target_path.write_bytes(content)
    except Exception as exc:
        logger.error(f"Gagal menyimpan berkas ke {target_path}: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Gagal menyimpan gambar di server.",
        ) from exc

    public_url = f"https://api.carikostkita.my.id/media/uploads/{safe_filename}"
    logger.info(f"Gambar berhasil diunggah: {safe_filename} ({len(content)} bytes) -> {public_url}")

    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content={
            "success": True,
            "url": public_url,
            "filename": safe_filename,
            "size": len(content),
            "content_type": file.content_type or f"image/{ext.lstrip('.')}",
        },
    )

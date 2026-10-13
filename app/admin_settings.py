"""Admin platform settings and public release configuration."""

from __future__ import annotations

import json
import logging
from typing import Any
from pydantic import BaseModel, ConfigDict, Field
from fastapi import APIRouter, Depends, HTTPException, status

from app.admin_auth import get_admin_context, get_admin_management_context
from app.auth import AuthenticatedContext
from app.config import get_settings

logger = logging.getLogger("carikostkita_api.admin_settings")
router = APIRouter(prefix="/api/v1/admin/settings", tags=["admin-settings"])
public_settings_router = APIRouter(prefix="/api/v1/public/settings", tags=["public"])


class PlatformSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="ignore")

    app_name: str | None = Field(default=None, max_length=120)
    appName: str | None = Field(default=None, max_length=120)
    tagline: str | None = Field(default=None, max_length=255)
    contact_whatsapp: str | None = Field(default=None, max_length=40)
    whatsapp: str | None = Field(default=None, max_length=40)
    apk_url: str | None = Field(default=None, max_length=1024)
    apkUrl: str | None = Field(default=None, max_length=1024)
    version_name: str | None = Field(default=None, max_length=50)
    versionName: str | None = Field(default=None, max_length=50)
    version_code: int | None = Field(default=None, ge=1)
    release_notes: str | None = Field(default=None, max_length=2000)
    releaseNotes: str | None = Field(default=None, max_length=2000)
    support_email: str | None = Field(default=None, max_length=120)
    supportEmail: str | None = Field(default=None, max_length=120)
    contact_phone: str | None = Field(default=None, max_length=40)
    contactPhone: str | None = Field(default=None, max_length=40)
    office_address: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=255)
    instagram: str | None = Field(default=None, max_length=255)
    facebook: str | None = Field(default=None, max_length=255)
    tiktok: str | None = Field(default=None, max_length=255)
    site_title: str | None = Field(default=None, max_length=150)
    siteTitle: str | None = Field(default=None, max_length=150)
    site_description: str | None = Field(default=None, max_length=500)
    siteDescription: str | None = Field(default=None, max_length=500)
    target_city: str | None = Field(default=None, max_length=120)
    targetCity: str | None = Field(default=None, max_length=120)
    apk_size: str | None = Field(default=None, max_length=50)
    apkSize: str | None = Field(default=None, max_length=50)
    min_android: str | None = Field(default=None, max_length=50)
    minAndroid: str | None = Field(default=None, max_length=50)
    hero_badge_1: str | None = Field(default=None, max_length=120)
    heroBadge1: str | None = Field(default=None, max_length=120)
    hero_badge_2: str | None = Field(default=None, max_length=120)
    heroBadge2: str | None = Field(default=None, max_length=120)
    banner_active: bool | None = None
    bannerActive: bool | None = None
    banner_text: str | None = Field(default=None, max_length=500)
    bannerText: str | None = Field(default=None, max_length=500)
    banner_link: str | None = Field(default=None, max_length=500)
    bannerLink: str | None = Field(default=None, max_length=500)
    banner_type: str | None = Field(default=None, max_length=50)
    bannerType: str | None = Field(default=None, max_length=50)
    hero_image_url: str | None = Field(default=None, max_length=1024)
    heroImageUrl: str | None = Field(default=None, max_length=1024)
    logo_url: str | None = Field(default=None, max_length=1024)
    logoUrl: str | None = Field(default=None, max_length=1024)
    github_url: str | None = Field(default=None, max_length=500)
    githubUrl: str | None = Field(default=None, max_length=500)


_in_memory_settings: dict[str, Any] = {}


def _get_base_defaults() -> dict[str, Any]:
    cfg = get_settings()
    return {
        "app_name": "CariKostKita",
        "tagline": "Temukan kost impianmu dengan mudah di Pekanbaru",
        "contact_whatsapp": cfg.public_contact_whatsapp,
        "apk_url": cfg.public_apk_url,
        "version_name": "v1.0.0-beta",
        "version_code": 1,
        "release_notes": "Rilis beta publik CariKostKita untuk mahasiswa dan warga Pekanbaru.",
        "support_email": "support@carikostkita.id",
        "contact_phone": "0761-555-0123",
        "office_address": "Jl. Soekarno Hatta No. 1, Pekanbaru, Riau",
        "instagram": "https://instagram.com/carikostkita",
        "facebook": "https://facebook.com/carikostkita",
        "tiktok": "https://tiktok.com/@carikostkita",
        "site_title": "CariKostKita - Cari Kost Terpercaya di Pekanbaru",
        "site_description": "Platform pencarian kost terverifikasi dengan info harga, lokasi, dan fasilitas akurat.",
        "target_city": "Pekanbaru",
        "apk_size": "6.9 MB",
        "min_android": "Android 8.0+",
        "hero_badge_1": "Lokasi dekat kampus & area strategis",
        "hero_badge_2": "Detail kost & foto kamar lengkap",
        "banner_active": False,
        "banner_text": "🎉 Promo Rilis Beta: Listing Kost Gratis untuk Pemilik Kost di Pekanbaru!",
        "banner_link": "#pemilik",
        "banner_type": "promo",
        "hero_image_url": "",
        "logo_url": "",
        "github_url": "https://github.com/g-423/KosKita",
    }


def load_settings_from_database(context: AuthenticatedContext | None = None) -> dict[str, Any]:
    """Explicitly load settings from Supabase RPC get_platform_settings or users.bio."""
    global _in_memory_settings
    defaults = _get_base_defaults()

    client = None
    if context is not None:
        client = context.database
    else:
        try:
            from supabase import create_client
            cfg = get_settings()
            if (
                cfg.supabase_db_url
                and cfg.supabase_db_key
                and not cfg.supabase_db_url.endswith(".test")
            ):
                client = create_client(cfg.supabase_db_url, cfg.supabase_db_key)
        except Exception as exc:
            logger.debug("Failed creating anon client for system settings: %s", exc)

    if client is not None:
        # 1. Try RPC get_platform_settings
        try:
            if hasattr(client, "rpc"):
                rpc_res = client.rpc("get_platform_settings").execute()
                if rpc_res.data and isinstance(rpc_res.data, dict) and rpc_res.data:
                    _in_memory_settings = {**defaults, **rpc_res.data}
                    return {**defaults, **_in_memory_settings}
        except Exception as exc:
            logger.debug("RPC get_platform_settings failed: %s", exc)

        # 2. Fallback to direct select from users.bio if authenticated context
        if context is not None:
            try:
                res = (
                    client.table("users")
                    .select("bio")
                    .eq("role", "developer")
                    .order("id", desc=False)
                    .limit(1)
                    .execute()
                )
                if res.data and res.data[0].get("bio"):
                    raw_bio = res.data[0]["bio"]
                    if raw_bio.strip().startswith("{") and "system_settings" in raw_bio:
                        parsed = json.loads(raw_bio)
                        if isinstance(parsed.get("system_settings"), dict):
                            _in_memory_settings = {**defaults, **parsed["system_settings"]}
            except Exception as exc:
                logger.debug("Failed reading system settings from users table: %s", exc)

    return {**defaults, **_in_memory_settings}


def get_current_settings(context: AuthenticatedContext | None = None) -> dict[str, Any]:
    """Retrieve current platform settings."""
    if _in_memory_settings:
        defaults = _get_base_defaults()
        return {**defaults, **_in_memory_settings}
    return load_settings_from_database(context)


def get_public_settings_payload() -> dict[str, Any]:
    """Get dynamic public settings overrides."""
    global _in_memory_settings
    cfg = get_settings()
    if cfg.supabase_db_url and cfg.supabase_db_url.endswith(".test"):
        return {}
    if not _in_memory_settings:
        load_settings_from_database(None)
    return _in_memory_settings


def get_latest_release_payload() -> dict[str, Any]:
    """Get dynamic latest release overrides."""
    global _in_memory_settings
    cfg = get_settings()
    if cfg.supabase_db_url and cfg.supabase_db_url.endswith(".test"):
        return {}
    if not _in_memory_settings:
        load_settings_from_database(None)
    return _in_memory_settings


@public_settings_router.get("")
def read_full_public_settings() -> dict[str, Any]:
    """Public platform configuration consumed dynamically by the landing page."""
    settings = get_current_settings(None)
    return {
        "success": True,
        "data": {
            **settings,
            "appName": settings.get("app_name"),
            "whatsapp": settings.get("contact_whatsapp"),
            "apkUrl": settings.get("apk_url"),
            "versionName": settings.get("version_name"),
            "releaseNotes": settings.get("release_notes"),
            "supportEmail": settings.get("support_email"),
            "contactPhone": settings.get("contact_phone"),
            "address": settings.get("office_address"),
            "siteTitle": settings.get("site_title"),
            "siteDescription": settings.get("site_description"),
            "targetCity": settings.get("target_city") or "Pekanbaru",
            "apkSize": settings.get("apk_size") or "6.9 MB",
            "minAndroid": settings.get("min_android") or "Android 8.0+",
            "heroBadge1": settings.get("hero_badge_1") or "Lokasi dekat kampus & area strategis",
            "heroBadge2": settings.get("hero_badge_2") or "Detail kost & foto kamar lengkap",
            "bannerActive": bool(settings.get("banner_active")),
            "bannerText": settings.get("banner_text") or "",
            "bannerLink": settings.get("banner_link") or "",
            "bannerType": settings.get("banner_type") or "promo",
            "heroImageUrl": settings.get("hero_image_url") or "",
            "logoUrl": settings.get("logo_url") or "",
            "githubUrl": settings.get("github_url") or "https://github.com/g-423/KosKita",
        },
    }


@public_settings_router.get("/ads")
def read_public_ads() -> dict[str, Any]:
    """Public advertisements / banners for website promotion."""
    try:
        from supabase import create_client
        cfg = get_settings()
        if cfg.supabase_db_url and cfg.supabase_db_key and not cfg.supabase_db_url.endswith(".test"):
            client = create_client(cfg.supabase_db_url, cfg.supabase_db_key)
            res = (
                client.table("advertisements")
                .select("id,title,image_url,target_url,start_date,end_date")
                .eq("is_active", True)
                .limit(5)
                .execute()
            )
            if res.data:
                return {"success": True, "data": res.data}
    except Exception as exc:
        logger.debug("Public ads fetch from Supabase failed: %s", exc)
    return {"success": True, "data": []}


@router.get("")
def read_system_settings(
    context: AuthenticatedContext = Depends(get_admin_context),
) -> dict[str, Any]:
    """Read platform configuration and release details."""
    settings = get_current_settings(context)
    # Also provide camelCase aliases for Admin-Gue UI compatibility
    return {
        "data": {
            **settings,
            "appName": settings.get("app_name"),
            "whatsapp": settings.get("contact_whatsapp"),
            "apkUrl": settings.get("apk_url"),
            "versionName": settings.get("version_name"),
            "releaseNotes": settings.get("release_notes"),
            "supportEmail": settings.get("support_email"),
            "contactPhone": settings.get("contact_phone"),
            "address": settings.get("office_address"),
            "siteTitle": settings.get("site_title"),
            "siteDescription": settings.get("site_description"),
            "targetCity": settings.get("target_city") or "Pekanbaru",
            "apkSize": settings.get("apk_size") or "6.9 MB",
            "minAndroid": settings.get("min_android") or "Android 8.0+",
            "heroBadge1": settings.get("hero_badge_1") or "Lokasi dekat kampus & area strategis",
            "heroBadge2": settings.get("hero_badge_2") or "Detail kost & foto kamar lengkap",
            "bannerActive": bool(settings.get("banner_active")),
            "bannerText": settings.get("banner_text") or "",
            "bannerLink": settings.get("banner_link") or "",
            "bannerType": settings.get("banner_type") or "promo",
            "heroImageUrl": settings.get("hero_image_url") or "",
            "logoUrl": settings.get("logo_url") or "",
            "githubUrl": settings.get("github_url") or "https://github.com/g-423/KosKita",
        }
    }


@router.patch("")
def update_system_settings(
    update: PlatformSettingsUpdate,
    context: AuthenticatedContext = Depends(get_admin_management_context),
) -> dict[str, Any]:
    """Update platform configuration and latest release (Super Admin only)."""
    global _in_memory_settings
    current = get_current_settings(context)

    # Normalize fields (support both camelCase from Admin-Gue and snake_case)
    app_name = update.app_name or update.appName or current.get("app_name")
    tagline = update.tagline if update.tagline is not None else current.get("tagline")
    whatsapp = update.contact_whatsapp or update.whatsapp or current.get("contact_whatsapp")
    apk_url = update.apk_url or update.apkUrl or current.get("apk_url")
    version_name = update.version_name or update.versionName or current.get("version_name")
    version_code = update.version_code or current.get("version_code")
    release_notes = update.release_notes or update.releaseNotes or current.get("release_notes")
    support_email = update.support_email or update.supportEmail or current.get("support_email")
    contact_phone = update.contact_phone or update.contactPhone or current.get("contact_phone")
    office_address = update.office_address or update.address or current.get("office_address")
    instagram = update.instagram if update.instagram is not None else current.get("instagram")
    facebook = update.facebook if update.facebook is not None else current.get("facebook")
    tiktok = update.tiktok if update.tiktok is not None else current.get("tiktok")
    site_title = update.site_title or update.siteTitle or current.get("site_title")
    site_description = update.site_description or update.siteDescription or current.get("site_description")
    target_city = update.target_city or update.targetCity or current.get("target_city") or "Pekanbaru"
    apk_size = update.apk_size or update.apkSize or current.get("apk_size") or "6.9 MB"
    min_android = update.min_android or update.minAndroid or current.get("min_android") or "Android 8.0+"
    hero_badge_1 = update.hero_badge_1 or update.heroBadge1 or current.get("hero_badge_1") or "Lokasi dekat kampus & area strategis"
    hero_badge_2 = update.hero_badge_2 or update.heroBadge2 or current.get("hero_badge_2") or "Detail kost & foto kamar lengkap"
    banner_active = (
        update.banner_active
        if update.banner_active is not None
        else update.bannerActive
        if update.bannerActive is not None
        else current.get("banner_active", False)
    )
    banner_text = update.banner_text if update.banner_text is not None else (update.bannerText if update.bannerText is not None else current.get("banner_text"))
    banner_link = update.banner_link if update.banner_link is not None else (update.bannerLink if update.bannerLink is not None else current.get("banner_link"))
    banner_type = update.banner_type or update.bannerType or current.get("banner_type") or "promo"
    hero_image_url = update.hero_image_url if update.hero_image_url is not None else (update.heroImageUrl if update.heroImageUrl is not None else current.get("hero_image_url"))
    logo_url = update.logo_url if update.logo_url is not None else (update.logoUrl if update.logoUrl is not None else current.get("logo_url"))
    github_url = update.github_url if update.github_url is not None else (update.githubUrl if update.githubUrl is not None else current.get("github_url"))

    new_settings = {
        "app_name": app_name,
        "tagline": tagline,
        "contact_whatsapp": whatsapp,
        "apk_url": apk_url,
        "version_name": version_name,
        "version_code": version_code,
        "release_notes": release_notes,
        "support_email": support_email,
        "contact_phone": contact_phone,
        "office_address": office_address,
        "instagram": instagram,
        "facebook": facebook,
        "tiktok": tiktok,
        "site_title": site_title,
        "site_description": site_description,
        "target_city": target_city,
        "apk_size": apk_size,
        "min_android": min_android,
        "hero_badge_1": hero_badge_1,
        "hero_badge_2": hero_badge_2,
        "banner_active": bool(banner_active),
        "banner_text": banner_text or "",
        "banner_link": banner_link or "",
        "banner_type": banner_type or "promo",
        "hero_image_url": hero_image_url or "",
        "logo_url": logo_url or "",
        "github_url": github_url or "https://github.com/g-423/KosKita",
    }

    _in_memory_settings = new_settings

    # Persist via RPC set_platform_settings and fallback to users.bio
    try:
        context.database.rpc("set_platform_settings", {"p_settings": new_settings}).execute()
    except Exception as exc:
        logger.warning("Could not set platform settings via RPC: %s", exc)
        try:
            raw_bio = json.dumps({"system_settings": new_settings})
            context.database.table("users").update({"bio": raw_bio}).eq("role", "developer").execute()
        except Exception as inner_exc:
            logger.warning("Could not persist system settings to database bio: %s", inner_exc)

    return {
        "success": True,
        "data": {
            **new_settings,
            "appName": app_name,
            "whatsapp": whatsapp,
            "apkUrl": apk_url,
            "versionName": version_name,
            "releaseNotes": release_notes,
            "supportEmail": support_email,
            "contactPhone": contact_phone,
            "address": office_address,
            "siteTitle": site_title,
            "siteDescription": site_description,
            "targetCity": target_city,
            "apkSize": apk_size,
            "minAndroid": min_android,
            "heroBadge1": hero_badge_1,
            "heroBadge2": hero_badge_2,
            "bannerActive": bool(banner_active),
            "bannerText": banner_text or "",
            "bannerLink": banner_link or "",
            "bannerType": banner_type or "promo",
            "heroImageUrl": hero_image_url or "",
            "logoUrl": logo_url or "",
            "githubUrl": github_url or "https://github.com/g-423/KosKita",
        },
    }

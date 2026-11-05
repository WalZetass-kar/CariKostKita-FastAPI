from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Server configuration. Values are loaded only from environment/.env."""

    supabase_db_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("SUPABASE_DB_URL", "SUPABASE_URL"),
    )
    supabase_db_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("SUPABASE_DB_KEY", "SUPABASE_KEY"),
    )
    supabase_storage_url: str | None = Field(default=None, validation_alias="SUPABASE_STORAGE_URL")
    supabase_storage_key: str | None = Field(default=None, validation_alias="SUPABASE_STORAGE_KEY")
    public_contact_whatsapp: str = Field(
        default="6281270008899", validation_alias="PUBLIC_CONTACT_WHATSAPP"
    )
    public_apk_url: str = Field(
        default=(
            "https://github.com/WalZetass-kar/CariKostKita/releases/download/v1.3.0/"
            "CariKostKita-v1.3.0-release.apk"
        ),
        validation_alias="PUBLIC_APK_URL",
    )
    app_url: str = Field(
        default="https://carikostkitafastapi.vercel.app",
        validation_alias="APP_URL",
    )
    jwt_secret_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("JWT_SECRET_KEY", "JWT_SECRET", "PGRST_JWT_SECRET"),
    )

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", populate_by_name=True
    )

    def require_database_auth(self) -> tuple[str, str]:
        if not self.supabase_db_url or not self.supabase_db_key:
            raise RuntimeError("Supabase database authentication is not configured.")
        return self.supabase_db_url, self.supabase_db_key


@lru_cache
def get_settings() -> Settings:
    return Settings()

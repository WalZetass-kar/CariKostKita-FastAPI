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

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    def require_database_auth(self) -> tuple[str, str]:
        if not self.supabase_db_url or not self.supabase_db_key:
            raise RuntimeError("Supabase database authentication is not configured.")
        return self.supabase_db_url, self.supabase_db_key


@lru_cache
def get_settings() -> Settings:
    return Settings()

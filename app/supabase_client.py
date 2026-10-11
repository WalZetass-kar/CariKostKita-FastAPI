from functools import lru_cache

from supabase import Client, create_client

from app.config import get_settings


@lru_cache
def get_database_client() -> Client:
    """Create a server-side client for Project A without exposing configuration."""
    url, key = get_settings().require_database_auth()
    return create_client(url, key)

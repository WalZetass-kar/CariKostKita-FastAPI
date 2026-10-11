import logging
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings

logger = logging.getLogger("carikostkita_api.auth")
bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedContext:
    """Verified identity plus an isolated database client carrying that user's JWT."""

    user: dict[str, Any]
    database: Any
    access_token: str = ""


def get_authenticated_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedContext:
    """Verify a Supabase access token against Supabase Auth.

    `get_user(token)` performs server-side verification. No request body claim
    is trusted, and no decoded JWT is used as an authorization decision.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    return verify_access_token(credentials.credentials)


def verify_access_token(access_token: str) -> AuthenticatedContext:
    """Verify a Supabase JWT and create a request-isolated RLS client."""

    try:
        # A fresh client per request is deliberate: auth headers must never be
        # shared between concurrent users. The configured DB key is the anon key;
        # all row access uses the verified user's bearer token and Supabase RLS.
        from supabase import create_client

        url, anon_key = get_settings().require_database_auth()
        database = create_client(url, anon_key)
        response = database.auth.get_user(access_token)
        user = response.user
        if user is not None:
            database.postgrest.auth(access_token)
    except Exception:  # Provider errors and invalid tokens are intentionally indistinguishable to clients.
        logger.warning("Supabase token verification failed")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token.") from None

    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token.")

    identity = {
        "id": str(user.id),
        "email": user.email,
        "email_confirmed_at": user.email_confirmed_at,
        "app_metadata": getattr(user, "app_metadata", {}) or {},
        "user_metadata": getattr(user, "user_metadata", {}) or {},
    }
    return AuthenticatedContext(
        user=identity, database=database, access_token=access_token
    )


def get_current_user(
    context: AuthenticatedContext = Depends(get_authenticated_context),
) -> dict[str, Any]:
    """Public identity payload; never return the internal client or access token."""
    return context.user

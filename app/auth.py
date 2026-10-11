import logging
from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.supabase_client import get_database_client

logger = logging.getLogger("carikostkita_api.auth")
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    """Verify a Supabase access token against Supabase Auth.

    `get_user(token)` performs server-side verification. No request body claim
    is trusted, and no decoded JWT is used as an authorization decision.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    try:
        response = get_database_client().auth.get_user(credentials.credentials)
        user = response.user
    except Exception:  # Provider errors and invalid tokens are intentionally indistinguishable to clients.
        logger.warning("Supabase token verification failed")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token.") from None

    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token.")

    return {
        "id": str(user.id),
        "email": user.email,
        "email_confirmed_at": user.email_confirmed_at,
    }

from fastapi import Depends, HTTPException
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)

from .database.database import get_db


bearer_scheme = HTTPBearer(auto_error=False)


def require_user(
    credentials: HTTPAuthorizationCredentials | None
    = Depends(bearer_scheme)
) -> str:

    if credentials is None:

        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials

    if token.count(".") != 2:

        raise HTTPException(
            status_code=401,
            detail="Invalid access token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:

        db = get_db()
        response = db.auth.get_user(token)

    except Exception as exc:

        status = str(getattr(exc, "status", ""))

        if status in ("400", "401", "403"):

            raise HTTPException(
                status_code=401,
                detail="Invalid or expired access token",
                headers={"WWW-Authenticate": "Bearer"},
            ) from None

        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable",
        ) from None

    if not response or not response.user:

        raise HTTPException(
            status_code=401,
            detail="Invalid user",
        )

    return str(response.user.id)
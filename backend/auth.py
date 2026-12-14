import logging
from time import perf_counter

from fastapi import Depends, HTTPException
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)

from .api_clients import get_auth_client as get_db


logger = logging.getLogger("uvicorn.error")

bearer_scheme = HTTPBearer(auto_error=False)


def require_user(
    credentials: HTTPAuthorizationCredentials | None
    = Depends(bearer_scheme)
) -> str:

    started = perf_counter()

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

        client_ready = perf_counter()

        response = db.auth.get_user(token)

        verified = perf_counter()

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

    logger.info(
        "[PERF AUTH] Client: %.1f ms | Verify: %.1f ms | Total: %.1f ms",
        (client_ready - started) * 1000,
        (verified - client_ready) * 1000,
        (perf_counter() - started) * 1000,
    )

    return str(response.user.id)

"""Environment configuration for SafeNews deployment."""

import os
from urllib.parse import urlsplit


def get_allowed_origins():

    raw = os.getenv("SAFENEWS_ALLOWED_ORIGINS")

    if raw is None:

        return [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]

    origins = []

    for value in raw.split(","):

        origin = value.strip()

        try:
            parts = urlsplit(origin)
            _ = parts.port

        except ValueError:
            raise RuntimeError(
                "Invalid SAFENEWS_ALLOWED_ORIGINS"
            ) from None

        if (
            not parts.hostname
            or parts.username is not None
            or parts.password is not None
            or parts.path not in ("", "/")
            or parts.query
            or parts.fragment
            or "*" in origin
            or any(c.isspace() for c in origin)
            or not (
                parts.scheme == "https"
                or (
                    parts.scheme == "http"
                    and parts.hostname in (
                        "localhost",
                        "127.0.0.1",
                        "::1",
                    )
                )
            )
        ):

            raise RuntimeError(
                "Invalid SAFENEWS_ALLOWED_ORIGINS"
            )

        origins.append(origin.rstrip("/"))

    return list(dict.fromkeys(origins))
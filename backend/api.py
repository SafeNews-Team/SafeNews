"""SafeNews integration API."""

import logging

from time import perf_counter

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware

from pydantic import BaseModel, ConfigDict, Field

from .auth import require_user

from .user_routes import (
    create_user_router,
    get_user_service,
)

from .user_binding import configured_service

from .deployment_config import get_allowed_origins

from .algorithm.demo import (
    load_demo,
    demo_rewrite,
)

from .algorithm.personalization import personalize_article


logger = logging.getLogger("uvicorn.error")


app = FastAPI(
    title="SafeNews API",
    version="0.1.0"
)


# Connect authenticated user routes.

app.include_router(
    create_user_router(require_user)
)

app.dependency_overrides[
    get_user_service
] = configured_service


# Allow requests from approved frontend origins.

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=[
        "Content-Type",
        "Authorization",
    ],
)


class Preferences(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    war_security: int = Field(ge=0, le=10)

    sexual_harm_violence: int = Field(
        ge=0,
        le=10
    )

    body_image: int = Field(ge=0, le=10)


def db_client():

    from .api_clients import get_read_client

    return get_read_client()


@app.get("/")
def root():

    return {
        "message": "SafeNews API is running"
    }


@app.get("/api/health")
def health():

    try:

        db = db_client()

        for table in (
            "users",
            "articles",
            "personalized_feed",
        ):

            db.table(table).select(
                "id"
            ).limit(1).execute()

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        ) from None

    return {
        "api": "ok",
        "database": "connected"
    }


@app.get("/api/auth/me")
def authenticated_user(
    user_id: str = Depends(require_user)
):

    return {
        "authenticated": True,
        "user_id": user_id,
    }


@app.post("/api/dev/preview")
def preview(
    preferences: Preferences,
    user_id: str = Depends(require_user)
):

    started = perf_counter()

    fixture = load_demo()

    fixture_ready = perf_counter()

    try:

        db = db_client()

        client_ready = perf_counter()

        rows = (
            db.table("articles")
            .select(
                "id,title,original_text,"
                "content_type,processing_allowed"
            )
            .eq("content_type", "demo")
            .eq("processing_allowed", True)
            .eq("title", fixture["title"])
            .limit(10)
            .execute()
            .data
        )

        query_finished = perf_counter()

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        ) from None

    row = next(
        (
            item for item in rows
            if item["original_text"]
            == fixture["original_text"]
        ),
        None
    )

    if row is None:

        raise HTTPException(
            status_code=404,
            detail="Matching approved demo article not found"
        )

    article = {
        **row,
        "analysis": fixture["analysis"]
    }

    algorithm_started = perf_counter()

    result = personalize_article(
        article,
        preferences.model_dump(),
        rewrite_sentence=demo_rewrite
    )

    if not result["verification"].get(
        "structural_checks_passed"
    ):

        raise HTTPException(
            status_code=422,
            detail="Demo adaptation failed"
        )

    finished = perf_counter()

    logger.info(
        "[PERF PREVIEW] Fixture: %.1f ms | "
        "Client: %.1f ms | "
        "DB Query: %.1f ms | "
        "Matching: %.1f ms | "
        "Algorithm: %.1f ms | "
        "Total: %.1f ms",
        (fixture_ready - started) * 1000,
        (client_ready - fixture_ready) * 1000,
        (query_finished - client_ready) * 1000,
        (algorithm_started - query_finished) * 1000,
        (finished - algorithm_started) * 1000,
        (finished - started) * 1000,
    )

    return {
        "preview_only": True,
        "content_type": "demo",
        "article_id": row["id"],
        "source_name": "SafeNews – תוכן בדיוני להדגמה",
        **result
    }
"""SafeNews local integration API."""

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from .auth import require_user

from .algorithm.demo import load_demo, demo_rewrite
from .algorithm.personalization import personalize_article


app = FastAPI(title="SafeNews API", version="0.1.0")


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)


class Preferences(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    war_security: int = Field(ge=0, le=10)
    sexual_harm_violence: int = Field(ge=0, le=10)
    body_image: int = Field(ge=0, le=10)


def db_client():

    from .database.database import get_db

    return get_db()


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
            "personalized_feed"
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
    fixture = load_demo()

    try:

        rows = (
            db_client().table("articles")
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

    return {
        "preview_only": True,
        "content_type": "demo",
        "article_id": row["id"],
        "source_name": "SafeNews – תוכן בדיוני להדגמה",
        **result
    }
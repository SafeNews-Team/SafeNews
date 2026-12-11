"""Offline pre-computation of candidate sentence rewrites for SafeNews.

Generates and caches single-sentence rewrites in `article_rewrites` during
background worker runs so live user requests do not wait on OpenAI calls.
"""

from datetime import datetime, timezone
import logging
from typing import Any, Callable

from backend.algorithm.decision import CATEGORY_MAPPING, decide_action

logger = logging.getLogger(__name__)

REWRITE_VERSION = "v1"
MAX_SENSITIVITY_PREFS = {key: 10 for key in CATEGORY_MAPPING}


def needs_precomputed_rewrite(sentence: dict[str, Any]) -> bool:
    """Return True if a sentence can trigger 'rewrite' at maximum user sensitivity (10)."""
    try:
        return decide_action(sentence, MAX_SENSITIVITY_PREFS) == "rewrite"
    except ValueError:
        return False


def precompute_article_rewrites(
    db: Any,
    article: dict[str, Any],
    rewrite_fn: Callable[[dict[str, Any], dict[str, int]], str],
    analysis_version: str = "v2",
    rewrite_version: str = REWRITE_VERSION,
) -> dict[str, Any]:
    """Generate and store precomputed rewrites for all eligible sentences in one article."""
    article_id = article.get("id")
    if article.get("processing_allowed") is not True:
        return {"article_id": article_id, "rewritten": 0, "failed": 0, "skipped": "not_allowed"}

    analysis = article.get("analysis") or {}
    sentences = analysis.get("sentences") or []
    if not sentences:
        return {"article_id": article_id, "rewritten": 0, "failed": 0, "skipped": "no_analysis"}

    content_hash = article.get("content_hash") or ""

    # Check existing cached rewrites for this article & versions to avoid duplicate work
    existing_ids: set[str] = set()
    try:
        existing_res = (
            db.table("article_rewrites")
            .select("sentence_id")
            .eq("article_id", article_id)
            .eq("analysis_version", analysis_version)
            .eq("rewrite_version", rewrite_version)
            .execute()
        )
        existing_ids = {row["sentence_id"] for row in (existing_res.data or [])}
    except Exception as exc:
        logger.warning("Could not query existing article_rewrites (table may not exist yet): %s", exc)

    rewritten_count = 0
    failed_count = 0

    for sentence in sentences:
        sid = sentence.get("sentence_id")
        if not sid or sid in existing_ids:
            continue
        if not needs_precomputed_rewrite(sentence):
            continue

        try:
            rewritten_text = rewrite_fn(sentence, dict(MAX_SENSITIVITY_PREFS))
            if not isinstance(rewritten_text, str) or not rewritten_text.strip():
                raise ValueError("Empty rewrite returned")

            row = {
                "article_id": article_id,
                "sentence_id": sid,
                "rewritten_text": rewritten_text.strip(),
                "content_hash": content_hash,
                "analysis_version": analysis_version,
                "rewrite_version": rewrite_version,
                "verification_status": "sentence_generated",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            db.table("article_rewrites").upsert(
                row,
                on_conflict="article_id,sentence_id,analysis_version,rewrite_version",
            ).execute()
            rewritten_count += 1
        except Exception as exc:
            logger.warning("Failed precomputing rewrite for %s/%s: %s", article_id, sid, exc)
            failed_count += 1

    return {
        "article_id": article_id,
        "rewritten": rewritten_count,
        "failed": failed_count,
    }
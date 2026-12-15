"""Offline pre-computation & verification of candidate sentence rewrites for SafeNews.

Contract aligned with `article_rewrites` schema:
  article_id, sentence_id, rewritten_text, content_hash,
  analysis_version, rewrite_version, verification, verification_status, created_at
"""

from datetime import datetime, timezone
import logging
from typing import Any, Callable

from backend.algorithm.decision import CATEGORY_MAPPING, decide_action
from backend.algorithm.verification import (
    SEMANTIC_FIELDS,
    contains_entity,
    digit_tokens,
    nonempty_text,
    normalize_whitespace,
    semantic_passed,
)

logger = logging.getLogger(__name__)

REWRITE_VERSION = "v1"
MAX_SENSITIVITY_PREFS = {key: 10 for key in CATEGORY_MAPPING}

# Allowed verification_status values aligned with personalized_feed & article_rewrites contract
VALID_VERIFICATION_STATUSES = {"pending", "passed", "failed"}


def needs_precomputed_rewrite(sentence: dict[str, Any]) -> bool:
    """Return True if a sentence can trigger 'rewrite' at maximum user sensitivity (10)."""
    try:
        return decide_action(sentence, MAX_SENSITIVITY_PREFS) == "rewrite"
    except ValueError:
        return False


def verify_sentence_rewrite_structure(sentence: dict[str, Any], rewritten_text: str) -> dict[str, Any]:
    """Conservative structural fidelity checks for a single rewritten sentence."""
    errors: list[str] = []
    changed_entities: list[dict[str, str]] = []
    original = sentence.get("text", "")

    if sentence.get("public_safety") is True:
        errors.append("public_safety_sentence_must_not_be_rewritten")

    if not nonempty_text(rewritten_text):
        errors.append("missing_output")
    else:
        if normalize_whitespace(rewritten_text) == normalize_whitespace(original):
            errors.append("rewrite_unchanged")

        if digit_tokens(rewritten_text) != digit_tokens(original):
            errors.append("digit_tokens_changed")

        for entity in sentence.get("hard_entities") or []:
            if not contains_entity(original, entity["value"]):
                errors.append("hard_entity_not_in_source")
            if not contains_entity(rewritten_text, entity["value"]):
                changed_entities.append({"type": entity["type"], "value": entity["value"]})
                errors.append("hard_entity_not_found")

    return {
        "structural_checks_passed": not errors,
        "errors": errors,
        "changed_entities": changed_entities,
        "semantic_check": "not_run",
    }


def get_valid_cached_rewrites(
    db: Any,
    article_id: str,
    content_hash: str,
    analysis_version: str = "v2",
    rewrite_version: str = REWRITE_VERSION,
) -> dict[str, dict[str, Any]]:
    """Fetch only verified ('passed') cached rewrites matching exact content_hash and versions."""
    if not article_id or not content_hash:
        return {}

    try:
        res = (
            db.table("article_rewrites")
            .select(
                "sentence_id,rewritten_text,content_hash,analysis_version,"
                "rewrite_version,verification,verification_status"
            )
            .eq("article_id", article_id)
            .eq("content_hash", content_hash)
            .eq("analysis_version", analysis_version)
            .eq("rewrite_version", rewrite_version)
            .eq("verification_status", "passed")
            .execute()
        )
    except Exception as exc:
        logger.warning("Could not query article_rewrites cache: %s", exc)
        return {}

    valid_map: dict[str, dict[str, Any]] = {}
    for row in res.data or []:
        if (
            row.get("content_hash") == content_hash
            and row.get("analysis_version") == analysis_version
            and row.get("rewrite_version") == rewrite_version
            and row.get("verification_status") == "passed"
            and nonempty_text(row.get("rewritten_text"))
        ):
            valid_map[row["sentence_id"]] = row
    return valid_map


def precompute_article_rewrites(
    db: Any,
    article: dict[str, Any],
    rewrite_fn: Callable[[dict[str, Any], dict[str, int]], str],
    verify_semantic_fn: Callable[[dict[str, Any], str, dict[str, int]], dict[str, bool]] | None = None,
    analysis_version: str = "v2",
    rewrite_version: str = REWRITE_VERSION,
) -> dict[str, Any]:
    """Generate, structurally verify, and optionally semantically verify rewrites for one article.

    Never marks a rewrite as 'passed' unless both structural and semantic checks pass.
    """
    article_id = article.get("id")
    if article.get("processing_allowed") is not True:
        return {"article_id": article_id, "rewritten": 0, "passed": 0, "pending": 0, "failed": 0, "skipped": "not_allowed"}

    analysis = article.get("analysis") or {}
    sentences = analysis.get("sentences") or []
    if not sentences:
        return {"article_id": article_id, "rewritten": 0, "passed": 0, "pending": 0, "failed": 0, "skipped": "no_analysis"}

    content_hash = article.get("content_hash") or ""
    if not content_hash:
        return {"article_id": article_id, "rewritten": 0, "passed": 0, "pending": 0, "failed": 0, "skipped": "missing_content_hash"}

    cached = get_valid_cached_rewrites(
        db,
        article_id=article_id,
        content_hash=content_hash,
        analysis_version=analysis_version,
        rewrite_version=rewrite_version,
    )

    rewritten_count = 0
    passed_count = 0
    pending_count = 0
    failed_count = 0

    for sentence in sentences:
        sid = sentence.get("sentence_id")
        if not sid or sid in cached:
            continue
        if not needs_precomputed_rewrite(sentence):
            continue

        try:
            rewritten_text = rewrite_fn(sentence, dict(MAX_SENSITIVITY_PREFS))
            verification = verify_sentence_rewrite_structure(sentence, rewritten_text)

            if not verification["structural_checks_passed"]:
                status = "failed"
            elif verify_semantic_fn is None:
                # Structural checks passed, but semantic check has not run yet -> must remain 'pending'
                status = "pending"
                verification["notes"] = ["Semantic verification required before marking passed"]
            else:
                try:
                    report = verify_semantic_fn(sentence, rewritten_text, dict(MAX_SENSITIVITY_PREFS))
                    verification["semantic_checks"] = {
                        field: (report.get(field) is True if isinstance(report, dict) else False)
                        for field in SEMANTIC_FIELDS
                    }
                    if semantic_passed(report):
                        verification["semantic_check"] = "passed"
                        status = "passed"
                    else:
                        verification["semantic_check"] = "failed"
                        verification["errors"].append("semantic_checks_not_all_passed")
                        status = "failed"
                except Exception as sem_exc:
                    verification["semantic_check"] = "error"
                    verification["errors"].append(f"semantic_verifier_failed:{type(sem_exc).__name__}")
                    status = "failed"

            row = {
                "article_id": article_id,
                "sentence_id": sid,
                "rewritten_text": (rewritten_text or "").strip(),
                "content_hash": content_hash,
                "analysis_version": analysis_version,
                "rewrite_version": rewrite_version,
                "verification": verification,
                "verification_status": status,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            db.table("article_rewrites").upsert(
                row,
                on_conflict="article_id,sentence_id,content_hash,analysis_version,rewrite_version",
            ).execute()

            rewritten_count += 1
            if status == "passed":
                passed_count += 1
            elif status == "pending":
                pending_count += 1
            else:
                failed_count += 1

        except Exception as exc:
            logger.warning("Failed precomputing rewrite for %s/%s: %s", article_id, sid, exc)
            failed_count += 1

    return {
        "article_id": article_id,
        "rewritten": rewritten_count,
        "passed": passed_count,
        "pending": pending_count,
        "failed": failed_count,
    }
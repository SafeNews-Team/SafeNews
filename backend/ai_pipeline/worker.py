"""Background worker for SafeNews (scheduled twice daily: 08:00 & 20:00 Asia/Jerusalem).

Supports distributed DB-backed locking (`worker_locks`) for multi-instance cloud
schedulers, falling back to a local file lock only in offline/dev environments.
"""

import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import logging
import os
from pathlib import Path
import socket
import time
from typing import Any, Callable, Iterator
import uuid

from dotenv import load_dotenv

from backend.ai_pipeline.analyzer import ANALYSIS_VERSION, analyze_article
from backend.ai_pipeline.precompute import (
    REWRITE_VERSION,
    get_valid_cached_rewrites,
    needs_precomputed_rewrite,
    precompute_article_rewrites,
)
from backend.ai_pipeline.sources import NewsSource, ingest_all_sources
from backend.algorithm.ai_adapter import OpenAIAdapter
from backend.database.database import get_db

logger = logging.getLogger(__name__)

DEFAULT_LOCK_PATH = Path(__file__).resolve().parent / ".worker.lock"
STALE_LOCK_SECONDS = 2 * 60 * 60  # 2 hours
WORKER_LOCK_NAME = "safenews_ai_pipeline_worker"


class WorkerAlreadyRunningError(RuntimeError):
    """Raised when another background worker instance holds the active lock."""


class _TokenUsageTracker:
    """Tracks OpenAI call count and token usage without modifying adapter code."""

    def __init__(self) -> None:
        self.calls = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.total_tokens = 0
        self._depth = 0

    def wrap_callable(self, fn: Callable[..., Any]) -> Callable[..., Any]:
        if getattr(fn, "_sn_usage_wrapped", False):
            return fn

        def _wrapped(*args: Any, **kwargs: Any) -> Any:
            self._depth += 1
            try:
                response = fn(*args, **kwargs)
                if self._depth == 1:
                    self.record(response)
                return response
            finally:
                self._depth -= 1

        _wrapped._sn_usage_wrapped = True  # type: ignore[attr-defined]
        return _wrapped

    def record(self, response: Any) -> None:
        self.calls += 1
        usage = getattr(response, "usage", None)
        if usage is None:
            return
        prompt = getattr(usage, "prompt_tokens", None)
        completion = getattr(usage, "completion_tokens", None)
        total = getattr(usage, "total_tokens", None)
        if isinstance(prompt, int):
            self.prompt_tokens += prompt
        if isinstance(completion, int):
            self.completion_tokens += completion
        if isinstance(total, int):
            self.total_tokens += total
        elif isinstance(prompt, int) or isinstance(completion, int):
            self.total_tokens += (prompt or 0) + (completion or 0)

    def attach(self, client: Any) -> None:
        if client is None:
            return
        for path in (("chat", "completions"), ("beta", "chat", "completions")):
            obj = client
            for attr in path:
                obj = getattr(obj, attr, None)
                if obj is None:
                    break
            if obj is None:
                continue
            for method_name in ("create", "parse"):
                fn = getattr(obj, method_name, None)
                if callable(fn):
                    try:
                        setattr(obj, method_name, self.wrap_callable(fn))
                    except (AttributeError, TypeError):
                        pass

    def to_dict(self) -> dict[str, int]:
        return {
            "calls": self.calls,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
        }


def build_sentence_semantic_verifier(
    adapter: OpenAIAdapter,
) -> Callable[[dict[str, Any], str, dict[str, int]], dict[str, bool]]:
    """Adapt article-level `adapter.verify_semantics` to verify a single sentence rewrite."""

    def _verify(sentence: dict[str, Any], rewritten_text: str, preferences: dict[str, int]) -> dict[str, bool]:
        original_text = sentence.get("text", "")
        synthetic_article = {
            "processing_allowed": True,
            "title": original_text,
            "original_text": original_text,
            "analysis": {"sentences": [sentence]},
        }
        synthetic_candidate = {
            "adapted_title": rewritten_text,
            "adapted_text": rewritten_text,
        }
        return adapter.verify_semantics(synthetic_article, synthetic_candidate, preferences)

    return _verify


def _try_acquire_db_lock(db: Any, lock_name: str, owner_id: str, ttl_seconds: int) -> bool | None:
    """Attempt to acquire a distributed lease in `worker_locks` (via RPC when available).

    Returns:
      True  -> distributed lock acquired
      False -> another active cloud worker holds the lock
      None  -> `worker_locks` table not available yet (fallback to local lock)
    """
    if db is None:
        return None

    # Prefer atomic Postgres RPC from migration_004 if available
    if hasattr(db, "rpc"):
        try:
            rpc_res = db.rpc(
                "sn_acquire_worker_lock",
                {
                    "p_lock_name": lock_name,
                    "p_owner_id": owner_id,
                    "p_ttl_seconds": ttl_seconds,
                },
            ).execute()
            if isinstance(rpc_res.data, bool):
                return rpc_res.data
        except Exception as exc:
            logger.debug("RPC sn_acquire_worker_lock unavailable (%s); trying direct table.", exc)

    if not hasattr(db, "table"):
        return None

    now = datetime.now(timezone.utc)
    expires_at = (now + timedelta(seconds=ttl_seconds)).isoformat()
    now_iso = now.isoformat()

    try:
        existing = db.table("worker_locks").select("lock_name,owner_id,expires_at").eq("lock_name", lock_name).execute()
        rows = existing.data or []
        if rows:
            current = rows[0]
            if current.get("expires_at") and current["expires_at"] > now_iso:
                return False
            reclaimed = (
                db.table("worker_locks")
                .update({"owner_id": owner_id, "acquired_at": now_iso, "expires_at": expires_at})
                .eq("lock_name", lock_name)
                .eq("expires_at", current["expires_at"])
                .execute()
            )
            return bool(reclaimed.data)

        inserted = (
            db.table("worker_locks")
            .insert({"lock_name": lock_name, "owner_id": owner_id, "acquired_at": now_iso, "expires_at": expires_at})
            .execute()
        )
        return bool(inserted.data)
    except Exception as exc:
        logger.debug("Distributed worker_locks table unavailable (%s); falling back to file lock.", exc)
        return None


def _release_db_lock(db: Any, lock_name: str, owner_id: str) -> None:
    if db is None:
        return
    if hasattr(db, "rpc"):
        try:
            db.rpc(
                "sn_release_worker_lock",
                {"p_lock_name": lock_name, "p_owner_id": owner_id},
            ).execute()
            return
        except Exception:
            pass
    if not hasattr(db, "table"):
        return
    try:
        db.table("worker_locks").delete().eq("lock_name", lock_name).eq("owner_id", owner_id).execute()
    except Exception as exc:
        logger.warning("Failed releasing distributed worker lock: %s", exc)


@contextmanager
def worker_lock(
    lock_path: Path = DEFAULT_LOCK_PATH,
    stale_seconds: int = STALE_LOCK_SECONDS,
    db: Any | None = None,
    lock_name: str = WORKER_LOCK_NAME,
) -> Iterator[None]:
    """Distributed DB lease lock (for cloud schedulers) with local file-lock fallback."""
    owner_id = f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"
    db_lock_state = _try_acquire_db_lock(db, lock_name=lock_name, owner_id=owner_id, ttl_seconds=stale_seconds)

    if db_lock_state is False:
        raise WorkerAlreadyRunningError(f"Distributed worker lock '{lock_name}' is already active")

    if db_lock_state is True:
        try:
            yield
        finally:
            _release_db_lock(db, lock_name=lock_name, owner_id=owner_id)
        return

    if lock_path.exists():
        age = time.time() - lock_path.stat().st_mtime
        if age < stale_seconds:
            raise WorkerAlreadyRunningError(f"Worker lock already active at {lock_path}")
        logger.warning("Removing stale worker lock (age=%.0fs)", age)
        lock_path.unlink(missing_ok=True)

    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(f"owner={owner_id} started={datetime.now(timezone.utc).isoformat()}\n")
    except FileExistsError as exc:
        raise WorkerAlreadyRunningError(f"Worker lock already active at {lock_path}") from exc

    try:
        yield
    finally:
        lock_path.unlink(missing_ok=True)


def _has_valid_openai_key() -> bool:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    key = (os.getenv("OPENAI_API_KEY") or "").strip()
    return bool(key) and not key.startswith("YOUR_")


def _select_articles_needing_precompute(
    database: Any,
    analysis_version: str,
    rewrite_version: str,
    batch_limit: int,
) -> list[dict[str, Any]]:
    """Select approved analyzed articles that still have uncached eligible sentences."""
    scan_limit = max(batch_limit * 5, 50)
    res = (
        database.table("articles")
        .select("id,title,original_text,content_hash,processing_allowed,analysis,analysis_version")
        .eq("processing_allowed", True)
        .eq("analysis_version", analysis_version)
        .not_.is_("analysis", "null")
        .order("id")
        .limit(scan_limit)
        .execute()
    )

    selected: list[dict[str, Any]] = []
    for article in res.data or []:
        if len(selected) >= batch_limit:
            break

        sentences = (article.get("analysis") or {}).get("sentences") or []
        eligible_ids = {
            s["sentence_id"]
            for s in sentences
            if s.get("sentence_id") and needs_precomputed_rewrite(s)
        }
        if not eligible_ids:
            continue

        cached = get_valid_cached_rewrites(
            database,
            article_id=article["id"],
            content_hash=article.get("content_hash") or "",
            analysis_version=analysis_version,
            rewrite_version=rewrite_version,
        )
        if eligible_ids - set(cached.keys()):
            selected.append(article)

    return selected


def run_worker(
    db: Any | None = None,
    ai_client: Any | None = None,
    adapter: OpenAIAdapter | None = None,
    verify_semantic_fn: Callable[[dict[str, Any], str, dict[str, int]], dict[str, bool]] | None = None,
    sources: list[NewsSource] | None = None,
    lock_path: Path = DEFAULT_LOCK_PATH,
    batch_limit: int = 3,
) -> dict[str, Any]:
    """Execute one full background pipeline cycle: ingest -> analyze -> precompute & verify rewrites."""
    tracker = _TokenUsageTracker()
    report: dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "token_usage": tracker.to_dict(),
        "batch_limit": batch_limit,
        "ingestion": {},
        "analyzed": 0,
        "analysis_failed": 0,
        "analysis_skipped_failed": 0,
        "precomputed_rewrites": 0,
        "precompute_passed": 0,
        "precompute_pending": 0,
        "precompute_failed": 0,
        "ai_skipped_no_key": False,
    }

    database = db if db is not None else get_db()

    with worker_lock(lock_path=lock_path, db=database):
        report["ingestion"] = ingest_all_sources(database, sources=sources)

        if ai_client is None and adapter is None:
            if not _has_valid_openai_key():
                logger.info("OPENAI_API_KEY not configured; skipping AI analysis and rewrite steps.")
                report["ai_skipped_no_key"] = True
                report["finished_at"] = datetime.now(timezone.utc).isoformat()
                return report

            from openai import OpenAI

            key = os.environ["OPENAI_API_KEY"]
            ai_client = OpenAI(api_key=key, timeout=45.0, max_retries=1)
            adapter = OpenAIAdapter(
                ai_client,
                model=os.getenv("OPENAI_MODEL") or "gpt-4o-mini",
                verification_model=os.getenv("OPENAI_VERIFICATION_MODEL") or None,
            )

        tracker.attach(ai_client)
        if adapter is not None:
            tracker.attach(getattr(adapter, "client", None))

        # Connect semantic verifier by default when an adapter is available
        active_verifier = verify_semantic_fn
        if active_verifier is None and adapter is not None:
            active_verifier = build_sentence_semantic_verifier(adapter)

        failed_marker = f"failed:{ANALYSIS_VERSION}"
        analysis_scan_limit = max(batch_limit * 5, 50)
        pending_res = (
            database.table("articles")
            .select("id,title,original_text,content_hash,processing_allowed,analysis_version")
            .eq("processing_allowed", True)
            .or_(
                f"analysis.is.null,"
                f"analysis_version.is.null,"
                f"analysis_version.neq.{ANALYSIS_VERSION}"
            )
            .order("id")
            .limit(analysis_scan_limit)
            .execute()
        )

        analysis_attempts = 0
        for article in pending_res.data or []:
            if analysis_attempts >= batch_limit:
                break
            if article.get("analysis_version") == failed_marker:
                report["analysis_skipped_failed"] += 1
                continue
            analysis_attempts += 1
            article_id = article["id"]
            try:
                analysis = analyze_article(ai_client, article["title"], article["original_text"])
            except ValueError as exc:
                report["analysis_failed"] += 1
                logger.warning("Analysis failed permanently for %s: %s", article_id, exc)
                try:
                    mark_query = (
                        database.table("articles")
                        .update({"analysis_version": failed_marker})
                        .eq("id", article_id)
                        .eq("content_hash", article["content_hash"])
                        .eq("processing_allowed", True)
                    )
                    if hasattr(mark_query, "is_"):
                        mark_query = mark_query.is_("analysis", "null")
                    mark_query.execute()
                except Exception as mark_exc:
                    logger.debug("Could not persist failed marker for %s: %s", article_id, mark_exc)
                continue
            except Exception as exc:
                report["analysis_failed"] += 1
                logger.warning("Analysis failed transiently for %s: %s", article_id, exc)
                continue

            try:
                update_res = (
                    database.table("articles")
                    .update(
                        {
                            "analysis": analysis,
                            "analysis_version": ANALYSIS_VERSION,
                            "analyzed_at": datetime.now(timezone.utc).isoformat(),
                        }
                    )
                    .eq("id", article_id)
                    .eq("content_hash", article["content_hash"])
                    .eq("processing_allowed", True)
                    .execute()
                )
                if not update_res.data:
                    raise ValueError("Article changed or update unconfirmed")
                report["analyzed"] += 1
            except Exception as exc:
                report["analysis_failed"] += 1
                logger.warning("Analysis DB update failed for %s: %s", article_id, exc)

        if adapter is not None:
            articles_to_process = _select_articles_needing_precompute(
                database,
                analysis_version=ANALYSIS_VERSION,
                rewrite_version=REWRITE_VERSION,
                batch_limit=batch_limit,
            )

            for article in articles_to_process:
                res = precompute_article_rewrites(
                    database,
                    article,
                    rewrite_fn=adapter.rewrite_sentence,
                    verify_semantic_fn=active_verifier,
                    analysis_version=ANALYSIS_VERSION,
                    rewrite_version=REWRITE_VERSION,
                )
                report["precomputed_rewrites"] += res.get("rewritten", 0)
                report["precompute_passed"] += res.get("passed", 0)
                report["precompute_pending"] += res.get("pending", 0)
                report["precompute_failed"] += res.get("failed", 0)

        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        report["token_usage"] = tracker.to_dict()
        logger.info("Worker token usage: %s", report["token_usage"])
        return report


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SafeNews AI pipeline background worker")
    parser.add_argument(
        "--limit",
        type=int,
        default=3,
        help="Maximum articles to analyze and precompute per run (default: 3)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    args = _parse_args()
    summary = run_worker(batch_limit=max(1, args.limit))
    print(summary)

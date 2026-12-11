"""Background worker for SafeNews (scheduled twice daily: 08:00 & 20:00 Asia/Jerusalem).

Run manually from repository root:
    python -m backend.ai_pipeline.worker
"""

from contextlib import contextmanager
from datetime import datetime, timezone
import logging
import os
from pathlib import Path
import time
from typing import Any, Iterator

from dotenv import load_dotenv

from backend.ai_pipeline.analyzer import ANALYSIS_VERSION, analyze_article
from backend.ai_pipeline.precompute import REWRITE_VERSION, precompute_article_rewrites
from backend.ai_pipeline.sources import NewsSource, ingest_all_sources
from backend.algorithm.ai_adapter import OpenAIAdapter
from backend.database.database import get_db

logger = logging.getLogger(__name__)

DEFAULT_LOCK_PATH = Path(__file__).resolve().parent / ".worker.lock"
STALE_LOCK_SECONDS = 2 * 60 * 60  # 2 hours


class WorkerAlreadyRunningError(RuntimeError):
    """Raised when another background worker instance holds the active lock."""


@contextmanager
def worker_lock(lock_path: Path = DEFAULT_LOCK_PATH, stale_seconds: int = STALE_LOCK_SECONDS) -> Iterator[None]:
    """File-based lock preventing concurrent worker executions."""
    if lock_path.exists():
        age = time.time() - lock_path.stat().st_mtime
        if age < stale_seconds:
            raise WorkerAlreadyRunningError(f"Worker lock already active at {lock_path}")
        logger.warning("Removing stale worker lock (age=%.0fs)", age)
        lock_path.unlink(missing_ok=True)

    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(f"pid={os.getpid()} started={datetime.now(timezone.utc).isoformat()}\n")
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


def run_worker(
    db: Any | None = None,
    ai_client: Any | None = None,
    adapter: OpenAIAdapter | None = None,
    sources: list[NewsSource] | None = None,
    lock_path: Path = DEFAULT_LOCK_PATH,
    batch_limit: int = 10,
) -> dict[str, Any]:
    """Execute one full background pipeline cycle: ingest -> analyze -> precompute rewrites."""
    report: dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "ingestion": {},
        "analyzed": 0,
        "analysis_failed": 0,
        "precomputed_rewrites": 0,
        "precompute_failed": 0,
        "ai_skipped_no_key": False,
    }

    with worker_lock(lock_path=lock_path):
        database = db if db is not None else get_db()

        # 1. Ingest new RSS items across configured sources
        report["ingestion"] = ingest_all_sources(database, sources=sources)

        # Initialize OpenAI clients only if provided or configured in environment
        if ai_client is None and adapter is None:
            if not _has_valid_openai_key():
                logger.info("OPENAI_API_KEY not configured; skipping AI analysis and rewrite steps.")
                report["ai_skipped_no_key"] = True
                report["finished_at"] = datetime.now(timezone.utc).isoformat()
                return report

            from openai import OpenAI

            key = os.environ["OPENAI_API_KEY"]
            ai_client = OpenAI(api_key=key, timeout=45.0, max_retries=1)
            adapter = OpenAIAdapter(ai_client, model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"))

        # 2. Analyze approved articles missing current ANALYSIS_VERSION
        pending_res = (
            database.table("articles")
            .select("id,title,original_text,content_hash,processing_allowed")
            .eq("processing_allowed", True)
            .or_(
                f"analysis.is.null,"
                f"analysis_version.is.null,"
                f"analysis_version.neq.{ANALYSIS_VERSION}"
            )
            .order("id")
            .limit(batch_limit)
            .execute()
        )

        for article in pending_res.data or []:
            article_id = article["id"]
            try:
                analysis = analyze_article(ai_client, article["title"], article["original_text"])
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
                logger.warning("Analysis failed for %s: %s", article_id, exc)

        # 3. Precompute sentence rewrites for analyzed approved articles
        if adapter is not None:
            analyzed_res = (
                database.table("articles")
                .select("id,title,original_text,content_hash,processing_allowed,analysis,analysis_version")
                .eq("processing_allowed", True)
                .eq("analysis_version", ANALYSIS_VERSION)
                .not_.is_("analysis", "null")
                .order("id")
                .limit(batch_limit)
                .execute()
            )

            for article in analyzed_res.data or []:
                res = precompute_article_rewrites(
                    database,
                    article,
                    rewrite_fn=adapter.rewrite_sentence,
                    analysis_version=ANALYSIS_VERSION,
                    rewrite_version=REWRITE_VERSION,
                )
                report["precomputed_rewrites"] += res.get("rewritten", 0)
                report["precompute_failed"] += res.get("failed", 0)

        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        return report


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    summary = run_worker()
    print(summary)
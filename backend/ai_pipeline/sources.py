"""Multi-source RSS ingestion for SafeNews.

Enforces explicit per-source processing permissions (defaulting to False),
permitted-excerpt rules, and deduplication (source_url + content_hash).
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import logging
from typing import Any
import gzip
import io
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup
import feedparser

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class NewsSource:
    name: str
    rss_url: str
    full_text_allowed: bool = False
    processing_allowed: bool = False
    license: str | None = None
    attribution: str | None = None
    enabled: bool = True


# Default Israeli news RSS feeds.
# processing_allowed remains False until explicit content licensing is approved.
DEFAULT_SOURCES: list[NewsSource] = [
    NewsSource(
        name="Ynet",
        rss_url="https://www.ynet.co.il/Integration/StoryRss2.xml",
        full_text_allowed=False,
        processing_allowed=False,
        attribution="Ynet RSS excerpt",
    ),
    NewsSource(
        name="Kan News",
        rss_url="https://www.kan.org.il/lobby/kan-news/rss/",
        full_text_allowed=False,
        processing_allowed=False,
        attribution="Kan News RSS excerpt",
    ),
    NewsSource(
        name="Walla News",
        rss_url="https://rss.walla.co.il/feed/1",
        full_text_allowed=False,
        processing_allowed=False,
        attribution="Walla News RSS excerpt",
    ),
    NewsSource(
        name="Mako / N12",
        rss_url="https://rcs.mako.co.il/rss/news-military.xml",
        full_text_allowed=False,
        processing_allowed=False,
        attribution="Mako / N12 RSS excerpt",
    ),
]


def _plain_text(value: str | None) -> str:
    return BeautifulSoup(value or "", "html.parser").get_text(" ", strip=True)


def _is_valid_http_url(value: str | None) -> bool:
    parsed = urlparse(value or "")
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def compute_content_hash(title: str, text: str) -> str:
    """Deterministic hash matching DB generated column md5(title || '\\n' || original_text)."""
    normalized = f"{title}\n{text}".encode("utf-8")
    return hashlib.md5(normalized).hexdigest()


def parse_rss_bytes(raw_bytes: bytes, source: NewsSource, max_entries: int = 20) -> list[dict[str, Any]]:
    """Parse raw RSS XML bytes into normalized article rows matching the DB schema."""
    feed = feedparser.parse(raw_bytes)
    if not getattr(feed, "entries", None):
        raise RuntimeError(f"No RSS entries found for source '{source.name}'")

    articles: list[dict[str, Any]] = []
    for entry in feed.entries[:max_entries]:
        title = _plain_text(entry.get("title"))
        link = (entry.get("link") or "").strip()
        if not title or not _is_valid_http_url(link):
            continue

        content = entry.get("content") or []
        full = _plain_text(content[0].get("value")) if source.full_text_allowed and content else ""

        summary_soup = BeautifulSoup(entry.get("summary", ""), "html.parser")
        excerpt = ""
        for paragraph in summary_soup.find_all("p"):
            candidate = paragraph.get_text(" ", strip=True)
            if candidate:
                excerpt = candidate
                break
        if not excerpt:
            lines = summary_soup.get_text("\n", strip=True).splitlines()
            excerpt = lines[0] if lines else ""

        text = full or excerpt
        if not text:
            continue

        parsed_time = entry.get("published_parsed")
        published_at = (
            datetime(*parsed_time[:6], tzinfo=timezone.utc).isoformat()
            if parsed_time
            else None
        )

        # Explicit source permission is required; never default unapproved content to True
        is_permitted = bool(source.processing_allowed)

        articles.append(
            {
                "title": title,
                "original_text": text,
                "source_name": source.name,
                "source_url": link,
                "published_at": published_at,
                "content_type": "full" if full else "excerpt",
                "processing_allowed": is_permitted,
                "license": source.license,
                "attribution": source.attribution or source.name,
                "content_hash": compute_content_hash(title, text),
            }
        )

    return articles


def fetch_from_source(source: NewsSource, timeout: int = 20, max_entries: int = 20) -> list[dict[str, Any]]:
    """Fetch and parse articles from a single RSS source."""
    if not source.enabled:
        return []
    if not _is_valid_http_url(source.rss_url):
        raise ValueError(f"Invalid RSS URL for source '{source.name}': {source.rss_url}")

    req = Request(source.rss_url, headers={"User-Agent": "SafeNews-Hackathon/1.0"})
    with urlopen(req, timeout=timeout) as response:
        raw = response.read(5_000_001)
        content_encoding = (response.headers.get("Content-Encoding") or "").lower()

    if len(raw) > 5_000_000:
        raise RuntimeError(f"Feed from '{source.name}' exceeded 5MB limit")

    if "gzip" in content_encoding or raw.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:
            raw = gz.read(5_000_001)
        if len(raw) > 5_000_000:
            raise RuntimeError(f"Decompressed feed from '{source.name}' exceeded 5MB limit")

    return parse_rss_bytes(raw, source, max_entries=max_entries)


def ingest_all_sources(
    db: Any,
    sources: list[NewsSource] | None = None,
    max_entries_per_source: int = 15,
) -> dict[str, Any]:
    """Fetch articles from all enabled sources and upsert new ones into Supabase.

    Failure in one source is logged and skipped so other sources continue uninterrupted.
    """
    active_sources = sources if sources is not None else DEFAULT_SOURCES
    summary: dict[str, Any] = {
        "sources_checked": 0,
        "sources_succeeded": 0,
        "sources_failed": [],
        "fetched": 0,
        "inserted": 0,
    }

    for source in active_sources:
        if not source.enabled:
            continue
        summary["sources_checked"] += 1
        try:
            items = fetch_from_source(source, max_entries=max_entries_per_source)
            summary["fetched"] += len(items)

            for row in items:
                # content_hash is a GENERATED ALWAYS column in Postgres
                db_row = {k: v for k, v in row.items() if k != "content_hash"}
                res = (
                    db.table("articles")
                    .upsert(db_row, on_conflict="source_url,content_hash", ignore_duplicates=True)
                    .execute()
                )
                summary["inserted"] += len(res.data or [])

            summary["sources_succeeded"] += 1
            logger.info("Source '%s': fetched %d items.", source.name, len(items))
        except Exception as exc:
            logger.warning("Source '%s' failed: %s", source.name, exc)
            summary["sources_failed"].append({"source": source.name, "error": str(exc)})

    return summary
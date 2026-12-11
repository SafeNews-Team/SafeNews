"""Automated unit & pipeline tests for SafeNews AI Pipeline (offline / mocked)."""

from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
import pytest

from backend.ai_pipeline.analyzer import ANALYSIS_VERSION, analyze_article
from backend.ai_pipeline.precompute import needs_precomputed_rewrite, precompute_article_rewrites
from backend.ai_pipeline.sources import NewsSource, compute_content_hash, ingest_all_sources, parse_rss_bytes
from backend.ai_pipeline.worker import WorkerAlreadyRunningError, run_worker, worker_lock


SAMPLE_TITLE = "מתיחות ביטחונית בעקבות התרעה"
SAMPLE_BODY = (
    "בשעה 09:00 הופעלה התרעה באזור לדוגמה. "
    "הרשויות דיווחו כי לא היו נפגעים. "
    "הרשויות ביקשו לעקוב אחר ההנחיות הרשמיות."
)


def _valid_analysis_payload() -> dict:
    return {
        "sentences": [
            {
                "sentence_id": "headline",
                "text": SAMPLE_TITLE,
                "category": "war_security",
                "sensitivity_score": 4,
                "essential": False,
                "public_safety": False,
                "claim_type": "reported_fact",
                "hard_entities": [],
                "essential_facts": [],
            },
            {
                "sentence_id": "s1",
                "text": "בשעה 09:00 הופעלה התרעה באזור לדוגמה.",
                "category": "war_security",
                "sensitivity_score": 5,
                "essential": True,
                "public_safety": False,
                "claim_type": "reported_fact",
                "hard_entities": [{"type": "time", "value": "09:00"}],
                "essential_facts": ["הופעלה התרעה באזור לדוגמה בשעה 09:00"],
            },
            {
                "sentence_id": "s2",
                "text": "הרשויות דיווחו כי לא היו נפגעים.",
                "category": "neutral",
                "sensitivity_score": 0,
                "essential": True,
                "public_safety": False,
                "claim_type": "attributed_claim",
                "hard_entities": [],
                "essential_facts": ["לפי דיווח הרשויות לא היו נפגעים"],
            },
            {
                "sentence_id": "s3",
                "text": "הרשויות ביקשו לעקוב אחר ההנחיות הרשמיות.",
                "category": "war_security",
                "sensitivity_score": 2,
                "essential": True,
                "public_safety": True,
                "claim_type": "reported_fact",
                "hard_entities": [],
                "essential_facts": ["הרשויות ביקשו לעקוב אחר ההנחיות הרשמיות"],
            },
        ]
    }


class _FakeParsed:
    def __init__(self, data: dict):
        self._data = data

    def model_dump(self) -> dict:
        return deepcopy(self._data)


class _FakeOpenAIClient:
    def __init__(self, payload: dict | None = None, finish_reason: str = "stop", refusal: str | None = None, raise_exc: Exception | None = None):
        self._payload = payload
        self._finish_reason = finish_reason
        self._refusal = refusal
        self._raise_exc = raise_exc
        self.chat = SimpleNamespace(completions=SimpleNamespace(parse=self._parse))

    def _parse(self, **kwargs):
        if self._raise_exc is not None:
            raise self._raise_exc
        parsed_obj = _FakeParsed(self._payload) if self._payload is not None else None
        msg = SimpleNamespace(parsed=parsed_obj, refusal=self._refusal)
        choice = SimpleNamespace(finish_reason=self._finish_reason, message=msg)
        return SimpleNamespace(choices=[choice])


# --- 1. Analyzer Tests ---

def test_analyze_article_valid_preserves_source():
    client = _FakeOpenAIClient(payload=_valid_analysis_payload())
    result = analyze_article(client, SAMPLE_TITLE, SAMPLE_BODY)
    assert len(result["sentences"]) == 4
    assert result["sentences"][0]["sentence_id"] == "headline"
    assert result["sentences"][0]["text"] == SAMPLE_TITLE


def test_analyze_article_supports_all_categories():
    payload = _valid_analysis_payload()
    payload["sentences"][1]["category"] = "sexual_harm_violence"
    payload["sentences"][3]["category"] = "body_image"
    client = _FakeOpenAIClient(payload=payload)
    result = analyze_article(client, SAMPLE_TITLE, SAMPLE_BODY)
    cats = {s["category"] for s in result["sentences"]}
    assert cats == {"war_security", "sexual_harm_violence", "body_image", "neutral"}


def test_analyze_article_rejects_missing_sentence():
    payload = _valid_analysis_payload()
    payload["sentences"].pop()  # Remove last sentence
    client = _FakeOpenAIClient(payload=payload)
    with pytest.raises(ValueError, match="Analysis body differs"):
        analyze_article(client, SAMPLE_TITLE, SAMPLE_BODY)


def test_analyze_article_rejects_duplicate_sentence_id():
    payload = _valid_analysis_payload()
    payload["sentences"][2]["sentence_id"] = "s1"
    client = _FakeOpenAIClient(payload=payload)
    with pytest.raises(ValueError, match="duplicate or out-of-order"):
        analyze_article(client, SAMPLE_TITLE, SAMPLE_BODY)


def test_analyze_article_rejects_modified_source_text():
    payload = _valid_analysis_payload()
    payload["sentences"][1]["text"] = "בשעה 10:00 הופעלה התרעה באזור אחר."
    client = _FakeOpenAIClient(payload=payload)
    with pytest.raises(ValueError, match="Analysis body differs"):
        analyze_article(client, SAMPLE_TITLE, SAMPLE_BODY)


def test_analyze_article_rejects_invalid_category_or_score():
    bad_cat = _valid_analysis_payload()
    bad_cat["sentences"][1]["category"] = "war"  # legacy invalid name
    with pytest.raises(Exception):
        analyze_article(_FakeOpenAIClient(payload=bad_cat), SAMPLE_TITLE, SAMPLE_BODY)

    bad_score = _valid_analysis_payload()
    bad_score["sentences"][1]["sensitivity_score"] = 11
    with pytest.raises(Exception):
        analyze_article(_FakeOpenAIClient(payload=bad_score), SAMPLE_TITLE, SAMPLE_BODY)


def test_analyze_article_handles_none_refusal_and_api_errors():
    with pytest.raises(ValueError, match="complete analysis"):
        analyze_article(_FakeOpenAIClient(payload=None), SAMPLE_TITLE, SAMPLE_BODY)

    with pytest.raises(ValueError, match="complete analysis"):
        analyze_article(_FakeOpenAIClient(payload=_valid_analysis_payload(), refusal="Refused"), SAMPLE_TITLE, SAMPLE_BODY)

    with pytest.raises(RuntimeError, match="API down"):
        analyze_article(_FakeOpenAIClient(raise_exc=RuntimeError("API down")), SAMPLE_TITLE, SAMPLE_BODY)


# --- 2. Multi-source RSS & Deduplication Tests ---

def test_parse_rss_bytes_extracts_permitted_excerpt():
    xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>Test Title</title>
        <link>https://example.com/news/1</link>
        <description>&lt;p&gt;Permitted excerpt text.&lt;/p&gt;</description>
      </item>
    </channel></rss>"""
    src = NewsSource(name="TestNews", rss_url="https://example.com/rss")
    items = parse_rss_bytes(xml, src)
    assert len(items) == 1
    assert items[0]["source_name"] == "TestNews"
    assert items[0]["original_text"] == "Permitted excerpt text."
    assert items[0]["content_type"] == "excerpt"
    assert items[0]["content_hash"] == compute_content_hash("Test Title", "Permitted excerpt text.")


def test_ingest_all_sources_skips_failing_source_and_deduplicates(monkeypatch):
    src_ok = NewsSource(name="GoodSource", rss_url="https://good.example/rss")
    src_bad = NewsSource(name="BrokenSource", rss_url="https://bad.example/rss")

    def fake_fetch(source, max_entries=15):
        if source.name == "BrokenSource":
            raise ConnectionError("Timeout")
        return [
            {
                "title": "Headline 1",
                "original_text": "Body 1",
                "source_name": source.name,
                "source_url": "https://good.example/1",
                "published_at": None,
                "content_type": "excerpt",
                "processing_allowed": True,
                "content_hash": "hash1",
            }
        ]

    monkeypatch.setattr("backend.ai_pipeline.sources.fetch_from_source", fake_fetch)

    seen_urls: set[str] = set()

    class _FakeTable:
        def upsert(self, row, on_conflict=None, ignore_duplicates=True):
            self._row = row
            return self

        def execute(self):
            url = self._row["source_url"]
            if url in seen_urls:
                return SimpleNamespace(data=[])
            seen_urls.add(url)
            return SimpleNamespace(data=[self._row])

    fake_db = SimpleNamespace(table=lambda name: _FakeTable())

    first = ingest_all_sources(fake_db, sources=[src_bad, src_ok])
    assert first["sources_succeeded"] == 1
    assert len(first["sources_failed"]) == 1
    assert first["inserted"] == 1

    second = ingest_all_sources(fake_db, sources=[src_ok])
    assert second["inserted"] == 0  # Duplicate skipped


# --- 3. Precompute & Worker Lock Tests ---

def test_needs_precomputed_rewrite_logic():
    sentences = _valid_analysis_payload()["sentences"]
    assert needs_precomputed_rewrite(sentences[0]) is True   # headline, war_security=4
    assert needs_precomputed_rewrite(sentences[1]) is True   # s1, essential=True, war_security=5
    assert needs_precomputed_rewrite(sentences[2]) is False  # neutral
    assert needs_precomputed_rewrite(sentences[3]) is False  # public_safety=True


def test_precompute_article_rewrites_stores_only_eligible_sentences():
    stored_rows: list[dict] = []

    class _FakeRewritesTable:
        def select(self, *args):
            return self

        def eq(self, *args):
            return self

        def upsert(self, row, on_conflict=None):
            self._pending = row
            return self

        def execute(self):
            if hasattr(self, "_pending"):
                stored_rows.append(self._pending)
                delattr(self, "_pending")
                return SimpleNamespace(data=[stored_rows[-1]])
            return SimpleNamespace(data=[])

    fake_db = SimpleNamespace(table=lambda name: _FakeRewritesTable())
    article = {
        "id": "art-1",
        "processing_allowed": True,
        "content_hash": "h123",
        "analysis": _valid_analysis_payload(),
    }

    res = precompute_article_rewrites(
        fake_db,
        article,
        rewrite_fn=lambda s, p: f"גרסה מעודנת: {s['text']}",
        analysis_version=ANALYSIS_VERSION,
    )
    assert res["rewritten"] == 2  # headline + s1 only
    assert {r["sentence_id"] for r in stored_rows} == {"headline", "s1"}


def test_worker_lock_prevents_concurrent_runs(tmp_path: Path):
    lock = tmp_path / "test_worker.lock"
    with worker_lock(lock_path=lock):
        with pytest.raises(WorkerAlreadyRunningError):
            with worker_lock(lock_path=lock):
                pass
    assert not lock.exists()
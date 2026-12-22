"""Automated unit & pipeline tests for SafeNews AI Pipeline (offline / mocked)."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
import pytest

from backend.ai_pipeline.analyzer import ANALYSIS_VERSION, analyze_article
from backend.ai_pipeline.precompute import (
    get_valid_cached_rewrites,
    needs_precomputed_rewrite,
    precompute_article_rewrites,
    verify_sentence_rewrite_structure,
)
from backend.ai_pipeline.sources import NewsSource, compute_content_hash, ingest_all_sources, parse_rss_bytes
from backend.ai_pipeline.worker import (
    WorkerAlreadyRunningError,
    _select_articles_needing_precompute,
    worker_lock,
)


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
    payload["sentences"].pop()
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
    bad_cat["sentences"][1]["category"] = "war"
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


# --- 2. Multi-source RSS, Permissions & Deduplication Tests ---

def test_parse_rss_bytes_defaults_processing_allowed_to_false():
    xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>Test Title</title>
        <link>https://example.com/news/1</link>
        <description>&lt;p&gt;Permitted excerpt text.&lt;/p&gt;</description>
      </item>
    </channel></rss>"""
    unapproved_src = NewsSource(name="UnapprovedNews", rss_url="https://example.com/rss")
    items = parse_rss_bytes(xml, unapproved_src)
    assert len(items) == 1
    assert items[0]["processing_allowed"] is False
    assert items[0]["content_hash"] == compute_content_hash("Test Title", "Permitted excerpt text.")

    approved_src = NewsSource(
        name="ApprovedDemo",
        rss_url="https://example.com/rss",
        processing_allowed=True,
        license="Approved Demo License",
    )
    approved_items = parse_rss_bytes(xml, approved_src)
    assert approved_items[0]["processing_allowed"] is True
    assert approved_items[0]["license"] == "Approved Demo License"


def test_ingest_all_sources_skips_failing_source_and_deduplicates(monkeypatch):
    src_ok = NewsSource(name="GoodSource", rss_url="https://good.example/rss", processing_allowed=False)
    src_bad = NewsSource(name="BrokenSource", rss_url="https://bad.example/rss", processing_allowed=False)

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
                "processing_allowed": False,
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
    assert second["inserted"] == 0


# --- 3. Structural & Semantic Verification, Cache Validation & Worker Selection ---

def test_structural_verification_detects_changed_time_or_unchanged_text():
    sentence = _valid_analysis_payload()["sentences"][1]  # has time 09:00

    bad_time = verify_sentence_rewrite_structure(sentence, "בשעה 11:00 הופעלה התרעה באזור לדוגמה.")
    assert bad_time["structural_checks_passed"] is False
    assert "digit_tokens_changed" in bad_time["errors"]

    unchanged = verify_sentence_rewrite_structure(sentence, sentence["text"])
    assert unchanged["structural_checks_passed"] is False
    assert "rewrite_unchanged" in unchanged["errors"]

    good = verify_sentence_rewrite_structure(sentence, "בשעה 09:00 נשמעה התרעה באזור לדוגמה.")
    assert good["structural_checks_passed"] is True


def test_precompute_never_marks_passed_without_semantic_verification():
    stored_rows: list[dict] = []

    class _FakeTable:
        def __init__(self):
            self._filters = {}

        def select(self, *args):
            return self

        def eq(self, col, val):
            self._filters[col] = val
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

    fake_db = SimpleNamespace(table=lambda name: _FakeTable())
    article = {
        "id": "art-1",
        "processing_allowed": True,
        "content_hash": "h123",
        "analysis": _valid_analysis_payload(),
    }

    # Without semantic verifier -> status must be 'pending', NEVER 'passed'
    res_pending = precompute_article_rewrites(
        fake_db,
        article,
        rewrite_fn=lambda s, p: f"גרסה מעודנת: {s['text']}",
        verify_semantic_fn=None,
        analysis_version=ANALYSIS_VERSION,
    )
    assert res_pending["pending"] == 2
    assert res_pending["passed"] == 0
    assert all(r["verification_status"] == "pending" for r in stored_rows)

    # With passing semantic verifier -> status becomes 'passed'
    stored_rows.clear()
    res_passed = precompute_article_rewrites(
        fake_db,
        article,
        rewrite_fn=lambda s, p: f"גרסה מעודנת: {s['text']}",
        verify_semantic_fn=lambda s, cand, p: {
            "source_supported": True,
            "essential_facts_preserved": True,
            "attribution_preserved": True,
            "sensitivity_appropriate": True,
        },
        analysis_version=ANALYSIS_VERSION,
    )
    assert res_passed["passed"] == 2
    assert all(r["verification_status"] == "passed" for r in stored_rows)


def test_cache_lookup_requires_exact_hash_versions_and_passed_status():
    rows_in_db = [
        {
            "article_id": "art-1",
            "sentence_id": "s1",
            "rewritten_text": "valid rewrite",
            "content_hash": "hash_v1",
            "analysis_version": "v2",
            "rewrite_version": "v1",
            "verification_status": "passed",
        },
        {
            "article_id": "art-1",
            "sentence_id": "headline",
            "rewritten_text": "unverified rewrite",
            "content_hash": "hash_v1",
            "analysis_version": "v2",
            "rewrite_version": "v1",
            "verification_status": "pending",
        },
    ]

    class _Query:
        def __init__(self):
            self._eq = {}

        def select(self, *args):
            return self

        def eq(self, col, val):
            self._eq[col] = val
            return self

        def execute(self):
            matched = [
                r for r in rows_in_db
                if all(r.get(k) == v for k, v in self._eq.items())
            ]
            return SimpleNamespace(data=matched)

    fake_db = SimpleNamespace(table=lambda name: _Query())

    valid = get_valid_cached_rewrites(fake_db, "art-1", "hash_v1", "v2", "v1")
    assert set(valid.keys()) == {"s1"}  # 'headline' with status='pending' excluded

    wrong_hash = get_valid_cached_rewrites(fake_db, "art-1", "hash_CHANGED", "v2", "v1")
    assert wrong_hash == {}


def test_worker_advances_past_already_precomputed_articles():
    # Article 1 already has cached 'passed' rewrites; Article 2 still needs precompute
    articles_data = [
        {
            "id": "art-1",
            "title": SAMPLE_TITLE,
            "original_text": SAMPLE_BODY,
            "content_hash": "h1",
            "processing_allowed": True,
            "analysis": _valid_analysis_payload(),
            "analysis_version": "v2",
        },
        {
            "id": "art-2",
            "title": SAMPLE_TITLE,
            "original_text": SAMPLE_BODY,
            "content_hash": "h2",
            "processing_allowed": True,
            "analysis": _valid_analysis_payload(),
            "analysis_version": "v2",
        },
    ]
    rewrites_data = [
        {"article_id": "art-1", "sentence_id": "headline", "rewritten_text": "r1", "content_hash": "h1", "analysis_version": "v2", "rewrite_version": "v1", "verification_status": "passed"},
        {"article_id": "art-1", "sentence_id": "s1", "rewritten_text": "r2", "content_hash": "h1", "analysis_version": "v2", "rewrite_version": "v1", "verification_status": "passed"},
    ]

    class _TableQuery:
        def __init__(self, table_name):
            self._table = table_name
            self._eq = {}

        def select(self, *args):
            return self

        def eq(self, col, val):
            self._eq[col] = val
            return self

        @property
        def not_(self):
            return self

        def is_(self, *args):
            return self

        def order(self, *args):
            return self

        def limit(self, *args):
            return self

        def execute(self):
            src = articles_data if self._table == "articles" else rewrites_data
            return SimpleNamespace(data=[r for r in src if all(r.get(k) == v for k, v in self._eq.items())])

    fake_db = SimpleNamespace(table=lambda name: _TableQuery(name))
    selected = _select_articles_needing_precompute(fake_db, "v2", "v1", batch_limit=1)
    assert [a["id"] for a in selected] == ["art-2"]


def test_distributed_and_local_worker_locks(tmp_path: Path):
    # 1. Local fallback lock
    lock = tmp_path / "test_worker.lock"
    with worker_lock(lock_path=lock, db=None):
        with pytest.raises(WorkerAlreadyRunningError):
            with worker_lock(lock_path=lock, db=None):
                pass
    assert not lock.exists()

    # 2. Distributed DB lock blocks concurrent cloud worker when active lease exists
    future = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
    locks_table = [{"lock_name": "safenews_ai_pipeline_worker", "owner_id": "cloud-node-1", "expires_at": future}]

    class _LockQuery:
        def select(self, *args):
            return self

        def eq(self, *args):
            return self

        def execute(self):
            return SimpleNamespace(data=locks_table)

    fake_cloud_db = SimpleNamespace(table=lambda name: _LockQuery())
    with pytest.raises(WorkerAlreadyRunningError):
        with worker_lock(lock_path=lock, db=fake_cloud_db):
            pass


def test_parse_rss_skips_empty_image_paragraph():
    from backend.ai_pipeline.sources import NewsSource, parse_rss_bytes

    xml = (
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<rss version="2.0"><channel>'
        b'<item><title>Headline</title><link>https://example.com/a</link>'
        b'<description>Lead text here&lt;p&gt;&lt;img src="https://example.com/i.jpg"/&gt;&lt;/p&gt;</description>'
        b'</item></channel></rss>'
    )
    items = parse_rss_bytes(xml, NewsSource(name="Mako", rss_url="https://example.com/rss"))
    assert len(items) == 1
    assert items[0]["original_text"] == "Lead text here"


def test_fetch_from_source_decompresses_gzip(monkeypatch):
    import gzip
    from backend.ai_pipeline import sources as sources_mod
    from backend.ai_pipeline.sources import NewsSource

    xml = (
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<rss version="2.0"><channel>'
        b'<item><title>Hello</title><link>https://example.com/b</link>'
        b'<description>Body</description></item></channel></rss>'
    )
    gz_bytes = gzip.compress(xml)

    class _FakeResp:
        headers = {"Content-Encoding": "gzip"}
        def read(self, n=-1):
            return gz_bytes[:n] if n >= 0 else gz_bytes
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    monkeypatch.setattr(sources_mod, "urlopen", lambda req, timeout=20: _FakeResp())
    items = sources_mod.fetch_from_source(NewsSource(name="Walla", rss_url="https://example.com/rss"))
    assert len(items) == 1
    assert items[0]["title"] == "Hello"


def test_build_sentence_semantic_verifier_wraps_sentence():
    from types import SimpleNamespace
    from backend.ai_pipeline.worker import build_sentence_semantic_verifier

    captured = {}
    def _fake_verify(article, candidate, prefs):
        captured["article"] = article
        captured["candidate"] = candidate
        captured["prefs"] = prefs
        return {"meaning_preserved": True}

    verifier = build_sentence_semantic_verifier(SimpleNamespace(verify_semantics=_fake_verify))
    res = verifier({"sentence_id": "s1", "text": "orig"}, "rewritten", {"violence": 5})
    assert res == {"meaning_preserved": True}
    assert captured["article"]["original_text"] == "orig"
    assert captured["candidate"]["adapted_text"] == "rewritten"
    assert captured["prefs"] == {"violence": 5}


def test_token_usage_tracker_accumulates_without_double_counting():
    from types import SimpleNamespace
    from backend.ai_pipeline.worker import _TokenUsageTracker

    tracker = _TokenUsageTracker()
    resp1 = SimpleNamespace(usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15))
    resp2 = SimpleNamespace(usage=SimpleNamespace(prompt_tokens=20, completion_tokens=10, total_tokens=30))

    class _Completions:
        def create(self):
            return resp1
        def parse(self):
            self.create()
            return resp2

    client = SimpleNamespace(chat=SimpleNamespace(completions=_Completions()))
    tracker.attach(client)
    tracker.attach(client)
    client.chat.completions.create()
    client.chat.completions.parse()
    assert tracker.to_dict() == {
        "calls": 2,
        "prompt_tokens": 30,
        "completion_tokens": 15,
        "total_tokens": 45,
    }


def test_worker_parse_args_limit(monkeypatch):
    import sys
    from backend.ai_pipeline.worker import _parse_args

    monkeypatch.setattr(sys, "argv", ["worker.py"])
    assert _parse_args().limit == 3
    monkeypatch.setattr(sys, "argv", ["worker.py", "--limit", "7"])
    assert _parse_args().limit == 7


def _make_articles_fake_db(rows):
    from types import SimpleNamespace

    class _Query:
        def __init__(self):
            self._eq = {}
            self._is_null = []
            self._filter_pending = False
            self._order_col = None
            self._limit = None
            self._update_payload = None

        def select(self, _cols):
            return self

        def eq(self, col, val):
            self._eq[col] = val
            return self

        def is_(self, col, val):
            if val == "null":
                self._is_null.append(col)
            return self

        def or_(self, _expr):
            self._filter_pending = True
            return self

        def order(self, col):
            self._order_col = col
            return self

        def limit(self, n):
            self._limit = n
            return self

        def update(self, payload):
            self._update_payload = payload
            return self

        def _matches(self, row):
            for col, val in self._eq.items():
                if row.get(col) != val:
                    return False
            for col in self._is_null:
                if row.get(col) is not None:
                    return False
            if self._filter_pending:
                from backend.ai_pipeline.worker import ANALYSIS_VERSION
                if not (
                    row.get("analysis") is None
                    or row.get("analysis_version") is None
                    or row.get("analysis_version") != ANALYSIS_VERSION
                ):
                    return False
            return True

        def execute(self):
            matched = [r for r in rows if self._matches(r)]
            if self._update_payload is not None:
                for r in matched:
                    r.update(self._update_payload)
                return SimpleNamespace(data=[dict(r) for r in matched])
            if self._order_col:
                matched.sort(key=lambda r: r.get(self._order_col, ""))
            if self._limit is not None:
                matched = matched[: self._limit]
            return SimpleNamespace(data=[dict(r) for r in matched])

    class _FakeDB:
        def rpc(self, name, _params):
            return SimpleNamespace(execute=lambda: SimpleNamespace(data=(name == "sn_acquire_worker_lock")))

        def table(self, name):
            assert name == "articles"
            return _Query()

    return _FakeDB()


def test_worker_marks_permanent_analysis_failure_and_skips_on_next_run(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from backend.ai_pipeline import worker as worker_mod

    rows = [
        {"id": "a1", "title": "t1", "original_text": "bad", "content_hash": "h1", "processing_allowed": True, "analysis": None, "analysis_version": None},
        {"id": "a2", "title": "t2", "original_text": "ok2", "content_hash": "h2", "processing_allowed": True, "analysis": None, "analysis_version": None},
        {"id": "a3", "title": "t3", "original_text": "ok3", "content_hash": "h3", "processing_allowed": True, "analysis": None, "analysis_version": None},
    ]
    fake_db = _make_articles_fake_db(rows)
    seen = []

    def _fake_analyze(_client, _title, text):
        seen.append(text)
        if text == "bad":
            raise ValueError("Invalid analysis schema")
        return {"sentences": []}

    monkeypatch.setattr(worker_mod, "ingest_all_sources", lambda db, sources=None: {})
    monkeypatch.setattr(worker_mod, "_select_articles_needing_precompute", lambda *a, **kw: [])
    monkeypatch.setattr(worker_mod, "analyze_article", _fake_analyze)

    dummy_adapter = SimpleNamespace(verify_semantics=lambda *a: {}, rewrite_sentence=lambda *a: "", client=None)
    r1 = worker_mod.run_worker(db=fake_db, ai_client=object(), adapter=dummy_adapter, lock_path=tmp_path / "w.lock", batch_limit=2)
    assert r1["analysis_failed"] == 1
    assert r1["analyzed"] == 1
    assert rows[0]["analysis"] is None
    assert rows[0]["analysis_version"] == f"failed:{worker_mod.ANALYSIS_VERSION}"

    r2 = worker_mod.run_worker(db=fake_db, ai_client=object(), adapter=dummy_adapter, lock_path=tmp_path / "w.lock", batch_limit=2)
    assert r2["analysis_skipped_failed"] == 1
    assert r2["analysis_failed"] == 0
    assert r2["analyzed"] == 1
    assert seen.count("bad") == 1


def test_worker_keeps_transient_analysis_failure_retryable(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from backend.ai_pipeline import worker as worker_mod

    rows = [
        {"id": "a1", "title": "t1", "original_text": "tmp", "content_hash": "h1", "processing_allowed": True, "analysis": None, "analysis_version": None},
    ]
    fake_db = _make_articles_fake_db(rows)
    seen = []

    def _fake_analyze(_client, _title, text):
        seen.append(text)
        raise RuntimeError("transient timeout")

    monkeypatch.setattr(worker_mod, "ingest_all_sources", lambda db, sources=None: {})
    monkeypatch.setattr(worker_mod, "_select_articles_needing_precompute", lambda *a, **kw: [])
    monkeypatch.setattr(worker_mod, "analyze_article", _fake_analyze)

    dummy_adapter = SimpleNamespace(verify_semantics=lambda *a: {}, rewrite_sentence=lambda *a: "", client=None)
    r1 = worker_mod.run_worker(db=fake_db, ai_client=object(), adapter=dummy_adapter, lock_path=tmp_path / "w.lock", batch_limit=2)
    r2 = worker_mod.run_worker(db=fake_db, ai_client=object(), adapter=dummy_adapter, lock_path=tmp_path / "w.lock", batch_limit=2)
    assert r1["analysis_failed"] == 1
    assert r2["analysis_failed"] == 1
    assert r2["analysis_skipped_failed"] == 0
    assert rows[0]["analysis_version"] is None
    assert len(seen) == 2

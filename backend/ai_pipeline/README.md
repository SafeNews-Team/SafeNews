# SafeNews — AI Analysis & Background Pipeline

## Components
- `analyzer.py`: Structured article sentence analysis (`v2` schema, categories `war_security`, `sexual_harm_violence`, `body_image`, `neutral`, sensitivity `0–10`).
- `sources.py`: Multi-source Israeli RSS ingestion (`Ynet`, `Kan News`, `Walla News`, `Mako / N12`) with explicit per-source permission flags (`processing_allowed=False` by default) and deduplication (`source_url` + `content_hash`).
- `precompute.py`: Offline pre-computation and verification of candidate sentence rewrites (`article_rewrites`), requiring structural checks and semantic verification before marking `verification_status="passed"`.
- `worker.py`: Background pipeline runner (`ingest -> analyze -> precompute`) with distributed DB lease lock (`worker_locks`) for cloud schedulers and local file-lock fallback.
- `test_analyzer.py`: Offline mocked unit and pipeline tests (`pytest`).

## Required Python Libraries
Install dependencies from `backend/database/requirements.txt` and `backend/requirements-integration.txt`, plus test/feed packages:
```bash
pip install pytest feedparser beautifulsoup4 pydantic python-dotenv supabase openai
# AI Analysis Pipeline
# SafeNews — AI Analysis & Background Pipeline

## Components
- `analyzer.py`: Structured article sentence analysis (`v2` schema, categories `war_security`, `sexual_harm_violence`, `body_image`, `neutral`, sensitivity `0–10`).
- `sources.py`: Multi-source Israeli RSS ingestion (`Ynet`, `Kan News`, `Walla News`, `Mako / N12`) with deduplication (`source_url` + `content_hash`) and per-source fault isolation.
- `precompute.py`: Offline pre-computation of candidate sentence rewrites (`article_rewrites`) for eligible sensitive sentences (`decide_action == "rewrite"` at sensitivity 10), tagged by `analysis_version` and `rewrite_version`.
- `worker.py`: Background pipeline runner (`ingest -> analyze -> precompute`) with file-lock protection against concurrent runs.
- `test_analyzer.py`: Offline mocked unit and pipeline tests (`12 passed`).

## Running Manually
From the repository root:
```bash
python -m backend.ai_pipeline.worker
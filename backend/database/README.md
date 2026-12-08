# SafeNews — database starter

Server-only PostgreSQL/Supabase MVP. Keep only synthetic user profiles until real authentication and authorization exist.

## Setup
1. The team uses one existing Supabase project. For a fresh database, run `schema.sql`, then `seed.sql`. For an existing starter database, run `migration_002_content_permissions.sql`, then `migration_003_preferences.sql` in SQL Editor. Both are safe to repeat on the supplied schema. Do not create a separate project for each developer.
2. Copy `.env.example` to `.env` in this folder. Fill project URL and server secret key (never commit or share in WhatsApp).
3. In this folder: `python -m venv .venv`, then activate or use the venv Python directly. Run `python -m pip install -r requirements.txt` and `python test_connection.py`.
4. Optional: set authorized RSS feed URL/name. Run `python ingest_rss.py`. A feed is not itself a content license. By default only excerpts are imported; only mark full content if permission and full-text availability are established. No article-page scraping or scheduling is included.

## Team contract
- Tables: `users`, `articles`, `personalized_feed`. IDs are UUID strings. Categories: `war_security`, `sexual_harm_violence`, `body_image`, `neutral`. User preference column names match the three non-neutral categories. Preferences are integers 0–10; 0 = no personalization (default), 10 = maximum personalization subject to factual and safety constraints. AI sentence sensitivity is a separate score, proposed range 0–10; 0 = not sensitive, 10 = most sensitive. Neutral bypasses personalization. Proposed decision rule (algorithm owner must confirm): when level > 0 and sentence sensitivity > 10 - level, consider adaptation; preserve essential facts and safety instructions.
- `articles.analysis` NULL means not analyzed. `analysis_example.json` is a manually authored example for discussion, not AI output. AI teammate should store a full JSON object, `analysis_version` and `analyzed_at` together; select rows with NULL analysis or outdated analysis_version. For MVP choose a single analysis worker; no concurrent-worker locking implemented.
- Treat article original title/body as immutable. A changed RSS title/body creates a new version (unique URL + hash); the old version remains in the database. Backend should show latest version per URL where appropriate. Seed fixtures have no source URL, date, or actual event.
- Personalization: use `preferences_snapshot` and `analysis_version`; regenerate if either differs or verification_status is pending. The migration invalidates old personalized caches (empty preferences_snapshot and pending status); do not display them until regenerated and verified. Upsert by `user_id,article_id`, reset verification when content changes, update `updated_at`. `changes` is an array of objects with sentence_id, action (keep/rewrite/hide/warn), optionally before/after/reason. Never hide essential facts or public safety instructions.
- Verification status: `pending` not checked; `passed` source fidelity checks passed; `failed` rejected; `fallback` a checked limited summary (only set after verification). `verification` may include missing_facts, changed_entities, contradictions, notes. Source fidelity does not establish news truth.
- Feed rows seeded for demo are manual examples and pending, not validated. The backend must only show passed or separately validated fallback content to users; pending rows are developer previews.
- Frontend talks to Python API only. RLS is on and access revoked for browser roles. Secret key is privileged and bypasses RLS; keep in trusted development/server environment. No app login, user authorization, or public endpoint security is implemented by this starter. Before exposing endpoints, authenticate users and authorize each profile/feed request.
- Use a separate Free organization for the hackathon. Invite team members via organization team settings. Share project dashboard URL, Git PR, and contract. An owner can provision individual server keys if needed and transfer them securely (not via Git/WhatsApp); frontend developer needs no secret.
- `schema.sql` is initial setup, not a migration runner. Changes after setup should be separate versioned SQL migrations. Do not run destructive changes without team coordination.

## Content permission and handoff
- AI workers must filter `processing_allowed = true` before analysis or transformation. `license` and `attribution` store the reviewed license and credit. New RSS rows default to false. Only fictional demo rows are approved by the migration; other rows need separate permission review. Do not present demo fixtures as real news.
- The live RSS feed is a manually triggered ingestion demo, not a scheduled job. The permitted full-text news corpus has not yet been added. Do not send unapproved RSS text to the AI provider or show rewritten RSS content.
- Example (from the backend/database directory):
  ```python
  from database import get_db
  db = get_db()
  rows = db.table("articles").select("*").eq("processing_allowed", True).is_("analysis", "null").execute().data
  ```

## Repository layout
Database files live in `backend/database/`. From that directory, `from database import get_db` works for standalone scripts. For application imports from the repository root, coordinate with the backend owner (e.g. `from backend.database.database import get_db`). Keep `.env` in `backend/database/`; do not commit it or `.venv`.

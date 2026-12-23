"""Run manually or from the scheduled worker. Never run on an incoming request."""
from pathlib import Path
from dotenv import load_dotenv
import logging
from datetime import datetime,timezone,timedelta
load_dotenv(Path(__file__).with_name('.env'))
from .database.database import get_db
from .ai_pipeline.sources import DEFAULT_SOURCES,ingest_all_sources
from .live import run,VERSION,feed,CATEGORY_MAPPING

def main():
    logging.basicConfig(level=logging.WARNING)
    logging.getLogger('safenews').setLevel(logging.INFO)
    db=get_db()
    run()
    rows=(db.table('articles').select('id,title,original_text,content_type,source_name,source_url,created_at,published_at,analysis,analysis_version,attribution,processing_allowed')
          .eq('analysis_version',VERSION).or_(f"created_at.gte.{(datetime.now(timezone.utc)-timedelta(days=3)).isoformat()},source_name.eq.SafeNews")
          .order('created_at',desc=True).limit(40).execute().data)
    counts=[len(feed(rows,dict.fromkeys(CATEGORY_MAPPING,i))) for i in range(11)]
    print('Verified feed counts for levels 0 through 10:',counts,flush=True)
    result=ingest_all_sources(db,sources=[s for s in DEFAULT_SOURCES if not s.processing_allowed],max_entries_per_source=3)
    print('RSS entries fetched:',result['fetched'])
    if not any(counts):raise SystemExit('EMPTY FEED: no verified items. Check the worker logs.')
if __name__=='__main__':main()

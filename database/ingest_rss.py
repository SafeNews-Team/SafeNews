"""Import permitted feed content. Excerpts remain excerpts; no web scraping."""
import os
from datetime import datetime, timezone
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import feedparser
from bs4 import BeautifulSoup
from database import get_db


def plain(value):
    return BeautifulSoup(value or '', 'html.parser').get_text(' ', strip=True)


def http_url(value):
    p = urlparse(value or '')
    return p.scheme in ('http', 'https') and bool(p.netloc)


def main():
    db = get_db()
    url = os.getenv('RSS_URL', '').strip()
    source = os.getenv('RSS_SOURCE_NAME', '').strip()
    full_allowed = os.getenv('RSS_FULL_TEXT_ALLOWED', 'false').lower() == 'true'
    if not http_url(url) or not source:
        raise SystemExit('Set a permitted RSS_URL and RSS_SOURCE_NAME in database/.env first.')
    with urlopen(Request(url, headers={'User-Agent': 'SafeNews-Hackathon/1.0'}), timeout=20) as response:
        raw = response.read(5_000_001)
    if len(raw) > 5_000_000:
        raise RuntimeError('Feed is too large')
    feed = feedparser.parse(raw)
    if not feed.entries:
        raise RuntimeError('No RSS entries found; check URL and feed format.')
    inserted = 0
    for entry in feed.entries[:20]:
        title = plain(entry.get('title'))
        link = entry.get('link', '')
        if not title or not http_url(link):
            continue
        content = entry.get('content') or []
        full = plain(content[0].get('value')) if full_allowed and content else ''
        summary = BeautifulSoup(
            entry.get('summary', ''),
            'html.parser'
        )

        paragraph = summary.find('p')

        if paragraph:
            text = paragraph.get_text(' ', strip=True)
        else:
            lines = summary.get_text('\n', strip=True).splitlines()
            text = lines[0] if lines else ''

        text = full or text
        if not text:
            continue
        parsed = entry.get('published_parsed')
        published = datetime(*parsed[:6], tzinfo=timezone.utc).isoformat() if parsed else None
        row = {'title': title, 'original_text': text, 'source_name': source,
               'source_url': link, 'published_at': published,
               'content_type': 'full' if full else 'excerpt'}
        result = db.table('articles').upsert(row, on_conflict='source_url,content_hash',
                                             ignore_duplicates=True).execute()
        inserted += len(result.data or [])
    print(f'Inserted {inserted} new article versions. Existing versions unchanged.')


if __name__ == '__main__':
    main()

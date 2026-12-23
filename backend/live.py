"""Shared verified feed logic for backend.cloud and backend.publish."""
import logging
import re
from datetime import datetime, timedelta, timezone
from itertools import product
from types import SimpleNamespace
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4
import json

from .algorithm.decision import CATEGORY_MAPPING, decide_action
from .algorithm.personalization import personalize_article
from .ai_pipeline.analyzer import analyze_article

VERSION = "brief-v1"
WIKI = "ויקיפדיה העברית · חדשות ואקטואליה"
LICENSE = "https://creativecommons.org/licenses/by-sa/4.0/"
LIMIT = 32
SHOW_BRIEFS = False  # Short Wikipedia bulletins. The feed shows full stories only.
log = logging.getLogger("safenews")


def parse_wiki(markup, revision):
    from lxml import html
    root = html.fromstring(markup)
    for li in root.xpath("//li[not(.//li)]"):
        refs = li.xpath('.//a[contains(concat(" ",normalize-space(@class)," ")," external ")]')
        if not refs:
            continue
        url = refs[0].get("href", "")
        if url.startswith("//"):
            url = "https:" + url
        if not url.startswith("https://") or not urlsplit(url).hostname:
            continue
        for el in refs + li.xpath(".//sup|.//style|.//script"):
            if el.getparent() is not None:
                el.drop_tree()
        body = " ".join(li.text_content().replace("(בתמונה)", "").split())
        body = re.sub(r"\(\s*[,; ]*\)\s*$", "", body).strip()
        if not 30 <= len(body) <= 1200:
            continue
        yield dict(title="מבזק חדשות", original_text=body,
                   source_name=WIKI, source_url=url, content_type="excerpt",
                   processing_allowed=True, license=LICENSE,
                   attribution=f"https://he.wikipedia.org/w/index.php?oldid={int(revision)}" if revision else "https://he.wikipedia.org/wiki/תבנית:חדשות_ואקטואליה")


def wiki():
    params = dict(action="parse", page="תבנית:חדשות ואקטואליה",
                  prop="text|revid", format="json", formatversion=2,
                  disableeditsection=1, disabletoc=1)
    req = Request("https://he.wikipedia.org/w/api.php?" + urlencode(params),
                  headers={"User-Agent": "SafeNews/1.0 (https://github.com/SafeNews-Team/SafeNews)"})
    try:
        with urlopen(req, timeout=12) as response:
            page = json.loads(response.read(3000000))["parse"]
        items = list(parse_wiki(page["text"], page["revid"]))
        if not items: raise ValueError("empty")
    except Exception:
        from urllib.parse import quote
        from lxml import html
        req=Request("https://he.wikipedia.org/wiki/"+quote("תבנית:חדשות_ואקטואליה"),headers=req.headers)
        with urlopen(req,timeout=12) as response:
            markup=response.read(3000000).decode("utf-8")
        revision=re.search(r'"wgRevisionId":(\d+)',markup)
        root=html.fromstring(markup).get_element_by_id("mw-content-text")
        items=list(parse_wiki(html.tostring(root,encoding="unicode"),revision[1] if revision else None))
    if not items:
        raise ValueError("empty feed")
    return items[:6]


def collect():
    from .ai_pipeline.sources import DEFAULT_SOURCES, fetch_from_source
    for source in DEFAULT_SOURCES:
        if source.enabled and source.processing_allowed:
            try:
                for row in fetch_from_source(source, max_entries=3):
                    row.pop("content_hash", None)
                    if row["processing_allowed"] and row["source_url"].startswith("https://"):
                        yield row
            except Exception as error:
                log.warning("%s unavailable: %s", source.name, type(error).__name__)


    if not SHOW_BRIEFS:
        return
    try:
        yield from wiki()
    except Exception as error:
        log.warning("Wikipedia unavailable: %s", type(error).__name__)


def signature(sentences, prefs):
    return ",".join(decide_action(s, prefs) for s in sentences)


def profiles(sentences):
    levels = []
    for category in CATEGORY_MAPPING:
        points = {10}
        for s in sentences:
            if s["category"] == category and not s["public_safety"]:
                points.add(10 - s["sensitivity_score"])
        levels.append(sorted(points, reverse=True))
    seen = set()
    for values in product(*levels):
        prefs = dict(zip(CATEGORY_MAPPING, values))
        key = signature(sentences, prefs)
        if key not in seen:
            seen.add(key)
            yield key, prefs
            if len(seen) >= 6:
                break


# Versions that passed the AI check but were rejected by an editor on 23 December 2026.
REJECTED_TITLES = {
    "תלמידה גילתה שתמונה שלה מופצת בבית הספר",  # Lost the fact that the image is fake.
    "תלמידה גילתה שמפיצה תמונה מזויפת שלה בבית הספר",  # Reads as if she shared it herself.
}
REJECTED_OPENINGS = ("ציור אחד היה אמור להיות דומה לגוף שלהם",)  # Starts without its context.


def passed(result):
    if ((result.get("adapted_title") or "").strip().rstrip(".") in REJECTED_TITLES
            or (result.get("adapted_text") or "").startswith(REJECTED_OPENINGS)):
        return False
    # Quarantine a confirmed hallucination in a previously accepted cached variant.
    if "קרובי משפחה" in " ".join((result.get("adapted_title") or "").split()) and "תמונה אינטימית" in (result.get("adapted_title") or ""):
        return False
    checks = result.get("verification") or {}
    return (result.get("verification_status") == "passed"
            and checks.get("structural_checks_passed") is True
            and checks.get("semantic_check") == "passed"
            and bool((result.get("adapted_text") or "").strip())
            and bool((result.get("adapted_title") or "").strip()))


def prepare(row, adapter):
    try:
        analysis = analyze_article(adapter.client, row["title"], row["original_text"])
    except ValueError:
        analysis = analyze_article(adapter.client, row["title"], row["original_text"])
    sentences = analysis["sentences"]
    if len(sentences) == 2:
        # A single sentence carries the entire bulletin.
        sentences[1]["essential"] = True
    variants = {}
    for key, prefs in profiles(sentences):
        result = personalize_article(
            {**row, "analysis": analysis}, prefs,
            rewrite_sentence=adapter.rewrite_sentence,
            verify_semantics=adapter.verify_semantics)
        if passed(result):
            variants[key] = result
    if variants:
        return {**analysis, "variants": variants}
    return None


def update(db, adapter, count):
    processed = 0
    seen = set()
    for row in collect():
        if row.get("published_at"):
            try:
                date = datetime.fromisoformat(row["published_at"].replace("Z", "+00:00"))
                if date < datetime.now(timezone.utc) - timedelta(days=3):
                    continue
            except (TypeError, ValueError):
                continue
        if count[0] >= LIMIT or processed >= 6:
            break
        url = row["source_url"]
        if url in seen or len(row["original_text"]) > 2400 or len(row["title"]) > 300:
            continue
        seen.add(url)
        try:
            found = (db.table("articles").select("id,title,original_text,processing_allowed,analysis_version")
                     .eq("source_url", url).order("created_at", desc=True).limit(20).execute().data)
            same = next((x for x in found if x["title"] == row["title"]
                         and x["original_text"] == row["original_text"]), None)
            if same or any(not x["processing_allowed"] for x in found):
                continue
            processed += 1
            analysis = prepare(row, adapter)
            if not analysis:
                log.warning("No verified version for %s", row["source_name"])
                continue
            payload = dict(row, analysis=analysis, analysis_version=VERSION,
                           analyzed_at=datetime.now(timezone.utc).isoformat())
            db.table("articles").upsert(payload, on_conflict="source_url,content_hash",
                                        ignore_duplicates=True).execute()
            print("Saved verified brief, variants:",len(analysis["variants"]),flush=True)
        except Exception as error:
            log.warning("Item failed: %s %s", type(error).__name__, getattr(error, "code", ""))
    log.info("Sources returned %d unique links, attempted %d items, AI calls %d", len(seen), processed, count[0])


def run():
    from .algorithm.ai_adapter import OpenAIAdapter
    from .database.database import get_db
    db = get_db()
    lock = dict(p_lock_name="safenews_briefs", p_owner_id=str(uuid4()))
    if db.rpc("sn_acquire_worker_lock", dict(lock, p_ttl_seconds=1800)).execute().data is not True:
        log.info("Another worker is running")
        return
    try:
        adapter = OpenAIAdapter.from_env()
        api = adapter.client.with_options(max_retries=0, timeout=25).chat.completions
        count = [0]

        def limited(fn):
            def request(*args, **kwargs):
                if count[0] >= LIMIT:
                    raise RuntimeError("Run limit reached")
                count[0] += 1
                return fn(*args, **kwargs)
            return request

        adapter.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
            parse=limited(api.parse), create=limited(api.create))))
        update(db, adapter, count)
    finally:
        db.rpc("sn_release_worker_lock", lock).execute()


EDITORIAL = "SafeNews · סיפור בדיוני"
EDITORIAL_BASE = "https://safenews-hackathon.onrender.com/#story-"
EDITORIAL_IDS = {EDITORIAL_BASE + x for x in ("rail", "school", "campus")}

from .newsroom import TOPICS


def topic_for(url, text, sentences):
    if url in TOPICS: return TOPICS[url]
    if any(s["category"] == "war_security" for s in sentences): return "security"
    if any(s["category"] == "body_image" for s in sentences): return "health"
    if re.search(r"בריאות|רפוא|חיסון|בתי חולים|בית חולים|תרופה|מגפה|מחלה",text): return "health"
    if re.search(r"טכנולוג|בינה מלאכותית|חללית|חלל |מחשב|סייבר|ספייס אקס|שבבים|SpaceX|OpenAI",text,re.I): return "technology"
    return "general"


PROTECTION = {"keep": 0, "rewrite": 1, "hide": 2}


def choose_variant(variants, sentences, prefs):
    """The exact verified version, or else the closest one that protects at least as much."""
    wanted = signature(sentences, prefs)
    exact = variants.get(wanted)
    if exact and passed(exact):
        return exact
    if not any(prefs.values()):
        return None  # Without any sensitivity the reader gets the original only.
    needed = [PROTECTION[action] for action in wanted.split(",")]
    safe = []
    for key, result in variants.items():
        level = [PROTECTION.get(action, -1) for action in key.split(",")]
        if (len(level) == len(needed) and all(a >= b for a, b in zip(level, needed))
                and passed(result)):
            safe.append((sum(level), key, result))
    return min(safe, key=lambda option: option[:2])[2] if safe else None


def summarize(text, limit=180, longest=260):
    """Card preview made of whole sentences. Only a very long first sentence is cut."""
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    summary = parts[0]
    for part in parts[1:]:
        if len(summary) + 1 + len(part) > limit:
            break
        summary += " " + part
    if len(summary) <= longest:
        return summary
    return summary[:limit].rsplit(" ", 1)[0].rstrip(",") + "…"


SEXUAL = re.compile(r"מינית|מיניות|מיניים|מיני(?![א-ת])|אינטימי|אונס|נאנס")


def support_for(category, sentences):
    """Help lines that suit the article. The UI owns the names and phone numbers."""
    lines = []
    if any(s["category"] == "sexual_harm_violence" and SEXUAL.search(s["text"]) for s in sentences):
        lines.append("sexual")
    if category == "online":
        lines.append("online")
    if lines or any(s["category"] != "neutral" for s in sentences):
        lines.append("emotional")
    return lines


def feed(rows, prefs):
    from .ai_pipeline.sources import DEFAULT_SOURCES
    allowed = {s.name for s in DEFAULT_SOURCES if s.enabled and s.processing_allowed}
    items, seen = [], set()
    for row in rows:
        try:
            url = row["source_url"]
            if url in seen or not url.startswith("https://") or not urlsplit(url).hostname:
                continue
            if row.get("content_type") == "demo" or row["source_name"] == EDITORIAL:
                continue
            wiki_item = row["source_name"] == WIKI
            if wiki_item and not SHOW_BRIEFS:
                continue
            internal = (row["source_name"] == "SafeNews" and url in TOPICS
                        and row.get("content_type") == "full")
            if not internal and not wiki_item and row["source_name"] not in allowed:
                continue
            if not row["processing_allowed"] or row["analysis_version"] != VERSION:
                continue
            analysis = row["analysis"]
            sentences = analysis["sentences"]
            result = choose_variant(analysis["variants"], sentences, prefs)
            if not result:
                continue
            if not any(prefs.values()):
                # Serve only an exact, verified baseline, never a rewritten cache entry.
                if (result["changes"] or result["adapted_title"] != row["title"]
                        or result["adapted_text"].split() != row["original_text"].split()):
                    continue
            changes = []
            for change in result["changes"]:
                sid = change["sentence_id"]
                label = "הכותרת" if sid == "headline" else "משפט " + sid[1:]
                changes.append(label + (" · ניסוח מחדש" if change["action"] == "rewrite" else " · הסתרה"))
            text = result["adapted_text"] if any(prefs.values()) else row["original_text"]
            # Correct a spelling error only in adapted copy, before building the preview.
            if internal and result["changes"] and url == "https://www.ynet.co.il/news/article/hysfvnezxg":
                text = text.replace("והשליחו חפצים לעבר שוטרים", "והשליכו חפצים לעבר שוטרים")
            if internal and result["changes"]:
                text = text.replace("ותכופות ההפוגעים", "ולעיתים קרובות הפוגעים")
            seen.add(url)
            title = result["adapted_title"]
            if internal and result["changes"]:
                title = title.strip().removesuffix(".")
            from .newsroom import RAMOT_URL
            if internal and url == RAMOT_URL:
                title = "מהארכיון · 8.9.2025 | " + title
            category = topic_for(url, title + " " + text, sentences)
            parts = re.split(r"(?<=[.!?])\s+", text.strip())
            body = [" ".join(parts[i:i+2]) for i in range(0,len(parts),2)]
            preview = text
            if wiki_item and title.strip() == "מבזק חדשות":
                words = text.split()
                if len(parts) > 1 and len(parts[0]) <= 88:
                    title = parts[0].rstrip(".")
                    preview = " ".join(parts[1:])
                elif len(words)>10:
                    title = " ".join(words[:9]).rstrip(",") + "…"
                    preview = text
                else:
                    title, preview = text, ""
            summary = summarize(preview)
            items.append(dict(id=row["id"], title=title, body=body,
                              summary=summary,
                              category=category, source=row["source_name"], reference=url,
                              credit=row["attribution"] if wiki_item else None,
                              published_at=row["published_at"] or "", collected=row["created_at"],
                              changes=changes, support=support_for(category, sentences)))
        except (KeyError, ValueError, AttributeError, TypeError):
            continue
    return items

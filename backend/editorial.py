"""One-time import of original, fictional stories into the normal SafeNews feed."""
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from . import live
from .algorithm.ai_adapter import OpenAIAdapter
from .database.database import get_db

STORIES = [
 ("rail","war_security",
  "בהלה בתחנה בזמן אזעקה, תנועת הרכבות חודשה",
  "נוסעים תיארו רגעים של חרדה כשקול האזעקה מילא את התחנה. לפי הנהלת התחנה, תנועת הרכבות הופסקה למשך 20 דקות בעקבות התרעה ביטחונית. הרכבות חזרו לפעול בשעה 09:40. הנהלת התחנה דיווחה כי לא היו נפגעים. הנוסעים התבקשו לבדוק את לוח הנסיעות לפני היציאה לתחנה."),
 ("school","body_image",
  "מי נראית הכי טוב? בית ספר ביטל תחרות שדירגה תלמידות לפי מראה הגוף",
  "תלמידות סיפרו שהשוו את מבנה גופן לזה של הזוכות בשנה שעברה. לדברי המנהלת, בית הספר ביטל את התחרות בעקבות ביקורת על דירוג תלמידות לפי מראה חיצוני. ביום ראשון תיפתח במקומה תערוכת צילום בנושא חברות. כל תמונה תוצג לצד סיפור קצר, ללא דירוג או הצבעה."),
 ("campus","sexual_harm_violence",
  "אחרי עדויות מטלטלות על הטרדות מיניות, הקמפוס פותח מוקד סיוע",
  "סטודנטיות סיפרו שחששו להגיע לבד לשיעורי הערב. אגודת הסטודנטים מסרה כי קיבלה דיווחים על הטרדה מינית בקמפוס. בעקבות הפניות הודיעה הנהלת הקמפוס על פתיחת מוקד סיוע. המוקד יפעל בימים ראשון עד חמישי בין 10:00 ל־18:00. ניתן לפנות בעילום שם ולקבל מידע על אפשרויות הסיוע והדיווח.")
]
CAP=60
def source(story):
    slug,cat,title,body=story
    return dict(title=title, original_text=body,content_type="demo",
        source_name=live.EDITORIAL,source_url=live.EDITORIAL_BASE+slug,
        processing_allowed=True,attribution=live.EDITORIAL)

def make_versions(row,cat,adapter):
    # Same analyzer, decision engine, rewrite adapter and full article checks as the live feed.
    for attempt in range(2):
        try:
            analysis=live.analyze_article(adapter.client,row["title"],row["original_text"])
            break
        except ValueError:
            if attempt: raise
    sentences=analysis["sentences"]
    todo={}
    for n in (0,10,9,1,5,8,7,6,4,3,2):
        prefs=dict.fromkeys(live.CATEGORY_MAPPING,0)
        prefs[cat]=n
        todo.setdefault(live.signature(sentences,prefs),prefs)
    for key,prefs in live.profiles(sentences):
        todo.setdefault(key,prefs)
    variants={}
    for key,prefs in list(todo.items())[:8]:
        for _ in range(2):
            r=live.personalize_article({**row,"analysis":analysis},prefs,
                rewrite_sentence=adapter.rewrite_sentence,verify_semantics=adapter.verify_semantics)
            if live.passed(r):
                variants[key]=r
                break
    return {**analysis,"variants":variants}

def report(analysis,cat):
    def pick(n):
        prefs=dict.fromkeys(live.CATEGORY_MAPPING,0)
        prefs[cat]=n
        return analysis["variants"].get(live.signature(analysis["sentences"],prefs))
    original=pick(0)
    if not original or not live.passed(original): return False
    for n in range(10,0,-1):
        r=pick(n)
        if r and live.passed(r) and any(c["action"]=="rewrite" for c in r["changes"]):
            print('ONLY',cat,'=',n,'| other sliders = 0',flush=True)
            print(r["adapted_title"],r["adapted_text"],r["changes"],sep="\n",flush=True)
            return True
    return False

def main():
    db=get_db()
    adapter=OpenAIAdapter.from_env()
    remote=adapter.client.with_options(max_retries=0,timeout=35).chat.completions
    usage=[0,0]
    def wrap(f):
        def call(*a,**kw):
            if usage[0]>=budget: raise RuntimeError("API call limit")
            usage[0]+=1
            res=f(*a,**kw)
            usage[1]+=getattr(getattr(res,"usage",None),"total_tokens",0) or 0
            return res
        return call
    adapter.client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        parse=wrap(remote.parse),create=wrap(remote.create))))
    ok=0
    for idx,story in enumerate(STORIES):
        budget=(idx+1)*CAP//len(STORIES)
        row=source(story)
        print('\n',story[0],row['title'],flush=True)
        try:
            old=db.table('articles').select('id,analysis,analysis_version,processing_allowed,source_name,created_at').eq('source_url',row['source_url']).limit(1).execute().data
            if old:
                found=old[0]
                if (found['processing_allowed'] and found['source_name']==live.EDITORIAL
                    and found['analysis_version']==live.VERSION and
                    datetime.fromisoformat(found['created_at'].replace('Z','+00:00'))>datetime.now(timezone.utc)-timedelta(days=3)
                    and report(found['analysis'],story[1])):
                    ok+=1
                    print("Already saved")
                else: print("Existing row needs review. No overwrite.")
                continue
            analysis=make_versions(row,story[1],adapter)
            if not report(analysis,story[1]):
                print('SKIPPED: no verified pair with a rewrite')
                continue
            row.update(analysis=analysis,analysis_version=live.VERSION,analyzed_at=datetime.now(timezone.utc).isoformat())
            saved=db.table('articles').upsert(row,on_conflict='source_url,content_hash',ignore_duplicates=True).execute().data
            if saved:
                print('SAVED',story[0],flush=True)
                ok+=1
        except Exception as e:
            print('ERROR',type(e).__name__,getattr(e,'code',None),flush=True)
    print('READY',ok,'/ 3 | Calls:',usage[0],'| Reported tokens:',usage[1])
    if not ok: raise SystemExit(1)

if __name__=='__main__':main()

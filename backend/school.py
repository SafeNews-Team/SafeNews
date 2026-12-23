"""Publish a sourced feature only after automated checks and an editor preview."""
from types import SimpleNamespace
from datetime import datetime, timezone
from . import features, live
from .newsroom import STORIES
from .database.database import get_db
from .algorithm.ai_adapter import OpenAIAdapter, REWRITE_PROMPT, REWRITE_SCHEMA
from .algorithm.verification import contains_entity

URL = next(s[3] for s in STORIES if s[0]=='school')
TITLE = 'בין הפגזות לאזעקות באוקראינה, דוד בן ה־9 רוצה לחזור לכיתה'
LINES = [
    'דוד הגיע עם אמו לראות את המקלט החדש בבית הספר, אבל בדרך הוא נעצר דווקא במגרש המשחקים.',
    'רק אחרי שסיים להתנדנד ולטפס הוא ירד בגרם המדרגות הארוך אל הכיתה שבה ילמד בזמן אזעקה.',
    'בעיר קריבי ריה שבאוקראינה, במרחק של כ־50 קילומטרים מאזור הלחימה, גם השאלה איפה יושבים בשיעור תלויה במצב הביטחוני.',
    'דוד התחיל את כיתה א אחרי פרוץ המלחמה ולמד במשך שנים דרך מסך או בשילוב של לימודים מרחוק ומפגשים בכיתה.',
    'אמו סיפרה ליוניסף שהבדידות, ההפגזות והלחץ המתמשך של המלחמה השפיעו על מצבו הרגשי של בנה.',
    'כשדוד הסביר מה חסר לו, הוא דיבר על החברים שלו ועל הקושי לנהל איתם שיחה כשכל אחד יושב לבד בבית מול מסך קטן.',
    'בדיווח שפרסם יוניסף בספטמבר 2026 אפשר לראות איך בתי ספר בעיר נערכו לחזרה ללימודים פנים אל פנים.',
    'בבית ספר מספר 33 התלמידים התאמנו על הריקוד לטקס פתיחת השנה בשעה שהפועלים סיימו לצבוע את המקלט.',
    'מתחת לאדמה כבר חיכו לתלמידים שולחנות וכיסאות, והמרחב צויד גם בחימום, במים ובחיבור לאינטרנט.',
    'לדברי מנהלת בית הספר, המרחב המוגן מאפשר להמשיך בשיעורים גם בזמן התרעות והפסקות חשמל.',
    'לצד 257 תלמידי בית הספר המקומי תוכנן לקלוט בבניין עוד 74 תלמידים מבית ספר שהועתק ממחוז חרסון.',
    'עבור דוד, אחד הדברים המשמחים בחזרה לבית הספר הוא האפשרות לראות לעיתים קרובות יותר את המורה שהוא כל כך אוהב.'
]
BODY = ' '.join(LINES)
ANCHORS = {
    'headline':['אוקראינה','דוד','9'], 's1':['דוד'], 's3':['קריבי ריה','אוקראינה','כ־50 קילומטרים'],
    's4':['דוד','כיתה א'], 's5':['יוניסף'], 's6':['דוד'], 's7':['יוניסף','ספטמבר 2026'],
    's8':['33'], 's11':['257','74','מחוז חרסון'], 's12':['דוד']
}


def bind(source, labels):
    if source != dict(headline=TITLE,**{f's{i}':t for i,t in enumerate(LINES,1)}):
        raise ValueError('Unknown feature text')
    for key,text in source.items():
        label=labels[key]
        entities=[e for e in label['hard_entities'] if e['value'].strip() and contains_entity(text,e['value'])]
        for value in ANCHORS.get(key,[]):
            if not contains_entity(text,value): raise ValueError('Source anchor mismatch')
            if not any(e['value']==value for e in entities):
                entities.append({'type':'literal','value':value})
        label['hard_entities']=entities
        if key=='headline':
            label['essential_facts']=['דוד בן ה־9 רוצה לחזור לכיתה באוקראינה בזמן מלחמה.']


class Editor(OpenAIAdapter):
    def rewrite_sentence(self,sentence,preferences):
        if sentence['public_safety']: raise ValueError('Protected instruction')
        prompt=REWRITE_PROMPT+"""
Write natural Hebrew. Focus on access to school and friendships. Replace vivid war language with calm,
accurate context where possible. Keep the child's age, name, location and attribution when present.
Do not add details from other sentences. Avoid framing the child as a victim."""
        data=self._request(self.model,prompt,dict(sentence=sentence,adaptation_level=preferences[sentence['category']]),
                           'safe_rewrite',REWRITE_SCHEMA,600)
        if data['can_rewrite'] is not True or not data['text'].strip(): raise ValueError('No faithful rewrite')
        return data['text']


def main():
    db=get_db()
    old=db.table('articles').select('id,analysis,analysis_version,processing_allowed,title,original_text').eq('source_url',URL).eq('source_name','SafeNews').limit(1).execute().data
    if old:
        if old[0]['title']!=TITLE or old[0]['original_text']!=BODY or not old[0]['processing_allowed'] or old[0]['analysis_version']!=live.VERSION:
            raise SystemExit('Existing story differs. Nothing overwritten.')
        features.report(old[0]['analysis'],'war_security')
        print('Already saved')
        return
    row=dict(title=TITLE,original_text=BODY,processing_allowed=True,source_url=URL,source_name='SafeNews',content_type='full',attribution=URL)
    adapter=Editor.from_env()
    remote=adapter.client.with_options(max_retries=0,timeout=75).chat.completions
    calls=0
    def wrap(fn):
        def call(*a,**kw):
            nonlocal calls
            if calls>=24: raise RuntimeError('Call cap')
            calls+=1
            print('AI',calls,'/ 24',flush=True)
            return fn(*a,**kw)
        return call
    adapter.client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=wrap(remote.parse),create=wrap(remote.create))))
    analysis=features.prepare(row,'war_security',adapter,lambda:24-calls)
    levels={}
    for n in range(11):
        prefs=dict.fromkeys(live.CATEGORY_MAPPING,0)
        prefs['war_security']=n
        key=live.signature(analysis['sentences'],prefs)
        r=analysis['variants'].get(key)
        if r and live.passed(r): levels.setdefault(key,[]).append(n)
    if not any(0 in ns for ns in levels.values()): raise SystemExit('No original')
    print('ORIGINAL',TITLE,BODY,sep='\n')
    approved={}
    for k,ns in levels.items():
        r=analysis['variants'][k]
        if 0 in ns:
            if r['changes'] or r['adapted_title']!=TITLE or r['adapted_text']!=BODY:
                raise SystemExit('Source mismatch')
            approved[k]=r
            continue
        if r["adapted_title"]==TITLE: continue
        print('SECURITY LEVELS',ns,flush=True)
        print(r['adapted_title'],r['adapted_text'],sep='\n')
        if input('Publish this version? Type YES to approve, Enter to skip: ').strip()=='YES':
            approved[k]=r
    if len(approved)<2: raise SystemExit('No approved new headline. No write.')
    analysis['variants']=approved
    row.update(analysis=analysis,analysis_version=live.VERSION,analyzed_at=datetime.now(timezone.utc).isoformat())
    saved=db.table('articles').upsert(row,on_conflict='source_url,content_hash',ignore_duplicates=True).execute().data
    if not saved: raise SystemExit('Insert not confirmed')
    print('SAVED. War slider:',sorted(n for k in approved for n in levels[k]),'other sliders: 0')


if __name__=='__main__': main()

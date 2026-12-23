"""Publish a sourced feature only after automated checks and an editor preview."""
from types import SimpleNamespace
from datetime import datetime, timezone
from . import features, live
from .newsroom import RAMOT_URL as URL
from .database.database import get_db
from .algorithm.ai_adapter import OpenAIAdapter, REWRITE_PROMPT, REWRITE_SCHEMA
from .algorithm.verification import contains_entity

TITLE = 'יריות באוטובוס, נוסעים נמלטו על נפשם: שישה נרצחו בפיגוע בצומת רמות'
LINES = [
    'בתיעוד ממצלמת רכב בצומת רמות בירושלים נשמעות יריות בזו אחר זו ואנשים נראים רצים לכל עבר.',
    'ליד האוטובוס, כשקליעים פגעו בסמוך אליו, נהג מונית פנה דווקא אל הדלת האחורית של רכבו כדי לעזור לנוסעת מבוגרת.',
    'בפיגוע הירי שהתרחש בבוקר 8 בספטמבר 2025 בצפון ירושלים נרצחו שישה בני אדם ואחרים נפצעו.',
    'אחת הנוסעות בקו 62 סיפרה לחדשות 12 שהאוטובוס היה מלא ושהתקשתה להאמין שיצאה ממנו בחיים.',
    'נהג המונית יגאל סיפר לחדשות 12 כי כשהגיע לצומת ושמע את הירי הבין שמדובר בפיגוע.',
    'הוא פתח את הדלת, הושיט יד לנוסעת וכיוון אותה אל הדרך העולה מהצומת כדי שתוכל להתרחק מהזירה.',
    'בזמן שאנשים ניסו למצוא מחסה, צוותי ההצלה נדרשו להגיע לפצועים בכמה מוקדים.',
    'פרמדיקית של איחוד הצלה תיארה כיצד עוברי אורח קראו לה לעזרה והפנו אותה ממקום למקום.',
    'לדבריה, אחרי פינוי של פצוע אחד הובאה לטיפולם אישה שנפצעה קשה בעת שעמדה בתחנה.',
    'כשנשאל יגאל איך הצליח לשמור על קור רוח, הוא חזר לדבר על הנוסעת שישבה מאחור.',
    'מבחינתו, כפי שהסביר בריאיון, לא הייתה אפשרות להשאיר אותה לבדה במונית.'
]
BODY = ' '.join(LINES)
ANCHORS = {
    'headline':['שישה','צומת רמות'], 's1':['צומת רמות','ירושלים'],
    's3':['8 בספטמבר 2025','צפון ירושלים','שישה'], 's4':['62','חדשות 12'],
    's5':['יגאל','חדשות 12'], 's8':['איחוד הצלה'], 's10':['יגאל']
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
        # Explicit editorial topic for attack-related details. Scores remain model-generated.
        if label['category']=='sexual_harm_violence' or key in ('headline','s1','s2','s3'):
            label['category']='war_security'
        if key=='headline':
            label['essential_facts']=['שישה נרצחו בפיגוע ירי בצומת רמות.']
        if key in ('s1','s2','s3'):
            label['essential']=True


class Editor(OpenAIAdapter):
    def rewrite_sentence(self,sentence,preferences):
        if sentence['public_safety']: raise ValueError('Protected instruction')
        prompt=REWRITE_PROMPT+"""
Write concise idiomatic Hebrew. For an attack, preserve the event, victim count, date, location,
source, agency and the driver's assistance when stated. Replace vivid sensory descriptions with
plain reporting. A headline must retain the shooting attack, six deaths and junction but remove
panic language. Do not infer facts from other sentences or add advice. Do not invent quotations."""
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
        if r["adapted_title"]==TITLE or not any(c['sentence_id'] in ('s1','s2') for c in r['changes']): continue
        if not all(x in r['adapted_title'] for x in ('שישה','רמות','פיגוע')): continue
        if not all(x in r['adapted_text'] for x in ('שישה','8 בספטמבר 2025','ירושלים')): continue
        print('SECURITY LEVELS',ns,flush=True)
        print(r['adapted_title'],r['adapted_text'],sep='\n')
        if input('Publish this version? Type YES to approve, Enter to skip: ').strip()=='YES':
            approved[k]=r
    if len(approved)<2: raise SystemExit('No approved new headline. No write.')
    analysis['variants']=approved
    row.update(analysis=analysis,analysis_version=live.VERSION,analyzed_at=datetime.now(timezone.utc).isoformat())
    saved=db.table('articles').upsert(row,on_conflict='source_url,content_hash',ignore_duplicates=True).execute().data
    if not saved: raise SystemExit('Insert not confirmed')
    ready=sorted(n for k in approved for n in levels[k])
    print('SAVED. War slider:',ready,'other sliders: 0')
    pair=[n for k in approved for n in levels[k] if n>0 and n-1 in ready and n-1 not in levels[k]]
    if pair: print('Recommended for feedback:',max(pair),'->',max(pair)-1)


if __name__=='__main__': main()

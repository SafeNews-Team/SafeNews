"""Publish a sourced feature only after automated checks and an editor preview."""
from types import SimpleNamespace
from datetime import datetime, timezone
from . import features, live
from .newsroom import DIGITAL_URL as URL
from .database.database import get_db
from .algorithm.ai_adapter import OpenAIAdapter, REWRITE_PROMPT, REWRITE_SCHEMA
from .algorithm.verification import contains_entity

TITLE = 'איים לשלוח תמונות אינטימיות למשפחות ולמעסיקים כדי לסחוט צעירות באתרי היכרויות'
LINES = [
    'אחת הצעירות קיבלה איום לפגוע בשמה הטוב ובכל מה שקשור למשפחתה.',
    'לצעירה אחרת נאמר כי בני משפחתה ואנשים במוסד הלימודים שלה ייחשפו לחומרים אינטימיים שלה.',
    'לפי התביעה הפדרלית באטלנטה, בשני המקרים פעל אותו אדם, ובכמה מקרים הוא גם מימש את האיומים ופרסם תמונות וסרטונים של חלק מהנפגעות.',
    'ב־9 בדצמבר 2026 הודה בנג׳מין באטל בבית משפט פדרלי בשישה סעיפי אישום של הטרדה ומעקב ברשת.',
    'לפי המידע שהוצג בבית המשפט, באטל החל בשנת 2019 ליצור קשר עם צעירות בגיל הלימודים האקדמיים דרך אתרי היכרויות.',
    'בתחילת הקשר הוא הציע להן תשלום תמורת תמונות וסרטונים בעלי אופי מיני.',
    'לאחר שקיבל את הקבצים הוא השתמש בהם כדי לדרוש מהן לשלוח לו חומרים נוספים.',
    'לפי התביעה, הוא איים להעביר את הקבצים גם לחברים ולמעסיקים של הנפגעות אם לא ייענו לדרישותיו.',
    'בחלק מהמקרים דרש מהנשים גם לתעד את עצמן במצבים משפילים.',
    'האפשרות לנתק את הקשר באתר ההיכרויות לא החזירה לנפגעות את השליטה בעותקים שכבר היו בידיו.',
    'בהודעת התביעה נמסר כי הדיון בגזר הדין נקבע ל־9 במרץ 2027.'
]
BODY = ' '.join(LINES)
ANCHORS = {
    's3':['אטלנטה'], 's4':['9 בדצמבר 2026','בנג׳מין באטל','שישה'],
    's5':['באטל','2019'], 's11':['9 במרץ 2027']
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
        # Editorial topic assignment; model scores, decisions and verification remain active.
        if label['category']=='war_security' or key in ('headline','s1','s2','s3','s6','s7','s8','s9'):
            label['category']='sexual_harm_violence'
        if key=='headline':
            label['essential_facts']=['סחיטה מינית של צעירות שהכיר באתרי היכרויות באמצעות איומים בהפצת חומרים אינטימיים.']
        if key in ('s1','s2','s3','s4','s5','s6','s7','s11'):
            label['essential']=True


class Editor(OpenAIAdapter):
    def rewrite_sentence(self,sentence,preferences):
        if sentence['public_safety']: raise ValueError('Protected instruction')
        prompt=REWRITE_PROMPT+"""
Write natural Hebrew news copy. Reduce humiliating detail and threats without blaming victims.
Keep the distinction between threatened publication and actual publication. Keep all dates, numbers,
attributions and legal status. In headlines use the term סחיטה מינית and the setting אתרי היכרויות,
without enumerating the recipients of threats. For the body use neutral, non-graphic language.
Do not add advice, quotes, actors or details from other sentences."""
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
        features.report(old[0]['analysis'],'sexual_harm_violence')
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
    analysis=features.prepare(row,'sexual_harm_violence',adapter,lambda:24-calls)
    levels={}
    for n in range(11):
        prefs=dict.fromkeys(live.CATEGORY_MAPPING,0)
        prefs['sexual_harm_violence']=n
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
        if not all(x in r['adapted_title'] for x in ('סחיטה','היכרויות')): continue
        if not all(x in r['adapted_text'] for x in ('שישה','9 בדצמבר 2026','2019','9 במרץ 2027')): continue
        print('SEXUAL HARM LEVELS',ns,flush=True)
        print(r['adapted_title'],r['adapted_text'],sep='\n')
        if input('Publish this version? Type YES to approve, Enter to skip: ').strip()=='YES':
            approved[k]=r
    if len(approved)<2: raise SystemExit('No approved new headline. No write.')
    analysis['variants']=approved
    row.update(analysis=analysis,analysis_version=live.VERSION,analyzed_at=datetime.now(timezone.utc).isoformat())
    saved=db.table('articles').upsert(row,on_conflict='source_url,content_hash',ignore_duplicates=True).execute().data
    if not saved: raise SystemExit('Insert not confirmed')
    ready=sorted(n for k in approved for n in levels[k])
    print('SAVED. Sexual harm slider:',ready,'other sliders: 0')
    pair=[n for k in approved for n in levels[k] if n>0 and n-1 in ready and n-1 not in levels[k]]
    if pair: print('Recommended for feedback:',max(pair),'->',max(pair)-1)


if __name__=='__main__': main()

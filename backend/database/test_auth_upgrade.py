"""Explicitly run only against an isolated test Supabase project with email/password enabled.
Creates two confirmed synthetic Auth accounts and cleans up. No OpenAI calls.
"""
import argparse
import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from supabase import create_client
from .database import get_db
from .user_repository import verified_auth_id, _rpc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--test-project-ref', required=True, help='Isolated project ref; shared project is rejected')
    args = parser.parse_args()
    url = os.environ['SUPABASE_URL']
    if args.test_project_ref == 'cvqqmaxvwzomyqutsfby' or url.rstrip('/') != f'https://{args.test_project_ref}.supabase.co':
        raise SystemExit('Refusing shared or mismatched project')
    public_key = os.environ['SUPABASE_PUBLISHABLE_KEY']
    if public_key == os.environ.get('SUPABASE_SECRET_KEY') or public_key.startswith('sb_secret_'):
        raise SystemExit('Use a publishable/anon key only')
    db = get_db(); ids=[]; clients=[]; article_id=str(uuid4()); tag=uuid4().hex
    try:
        for i in range(2):
            email=f'safenews-test-{tag}-{i}@example.com'; password=secrets.token_urlsafe(24)
            user=db.auth.admin.create_user({'email':email,'password':password,'email_confirm':True}).user
            uid=str(user.id); ids.append(uid)
            client=create_client(url,public_key); clients.append(client)
            token=client.auth.sign_in_with_password({'email':email,'password':password}).session.access_token
            assert verified_auth_id(token,db)==uid
            profile=_rpc(db,'sn_create_profile',p_auth_id=uid,p_display_name=f'Test {i}')
            assert profile['preferences_version']==0 and not profile['auto_learning_enabled'] and not profile['reading_history_enabled']
            assert _rpc(db,'sn_create_profile',p_auth_id=uid,p_display_name='repeat')['id']==profile['id']
        for client in clients:
            for table in ('users','reading_history','article_feedback','personalized_feed','article_rewrites','worker_locks'):
                try: client.table(table).select('*').limit(1).execute()
                except Exception as exc:
                    assert getattr(exc,'code',None)=='42501', str(exc)
                else: raise AssertionError(f'Unexpected direct table access: {table}')
            try: client.rpc('sn_create_profile',{'p_auth_id':ids[1],'p_display_name':'forbidden'}).execute()
            except Exception as exc: assert getattr(exc,'code',None)=='42501',str(exc)
            else: raise AssertionError('Unexpected direct RPC access')
        db.table('articles').insert({'id':article_id,'title':'Synthetic test','original_text':'Test body.','source_name':'Test','content_type':'demo'}).execute()
        a,b=ids
        assert _rpc(db,'sn_record_open',p_auth_id=a,p_article_id=article_id) is False
        prefs={'war_security':3,'sexual_harm_violence':4,'body_image':5}
        def change(_): return _rpc(get_db(),'sn_update_preferences',p_auth_id=a,p_expected_version=0,p_preferences=prefs)
        with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(change,range(2)))
        assert sum(r.get('error')=='version_conflict' for r in results)==1
        assert _rpc(db,'sn_update_preferences',p_auth_id=a,p_expected_version=1,p_consents={'auto_learning_enabled':False,'reading_history_enabled':True})['preferences_version']==2
        assert _rpc(db,'sn_record_open',p_auth_id=a,p_article_id=article_id) is True
        assert _rpc(db,'sn_delete_history',p_auth_id=b)==0
        assert _rpc(db,'sn_delete_history',p_auth_id=a)==1
        def feedback(_): return _rpc(get_db(),'sn_submit_feedback',p_auth_id=a,p_article_id=article_id,p_category='war_security',p_rating='too_sensitive',p_expected_version=2,p_new_preferences={'war_security':9,'sexual_harm_violence':4,'body_image':5})
        with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(feedback,range(2)))
        assert sum(r['duplicate'] for r in results)==1
        assert all(not r['preferences_changed'] and r['preferences']==prefs for r in results)
        # Synthetic learning result tests persistence only; this is not Hani's algorithm.
        _rpc(db,'sn_update_preferences',p_auth_id=b,p_expected_version=0,p_consents={'auto_learning_enabled':True,'reading_history_enabled':False})
        learned={'war_security':2,'sexual_harm_violence':0,'body_image':0}
        result=_rpc(db,'sn_submit_feedback',p_auth_id=b,p_article_id=article_id,p_category='war_security',p_rating='too_sensitive',p_expected_version=1,p_new_preferences=learned)
        assert result['preferences_changed'] and result['preferences']==learned and result['preferences_version']==2
        again=_rpc(db,'sn_submit_feedback',p_auth_id=b,p_article_id=article_id,p_category='war_security',p_rating='too_sensitive',p_expected_version=1,p_new_preferences=learned)
        assert again['duplicate'] and not again['preferences_changed'] and again['preferences_version']==2
        # Cache test: synthetic verification fixture, never real user-visible news.
        row=db.table('articles').update({'processing_allowed':True,'analysis':{'sentences':[]},'analysis_version':'test-v2'}).eq('id',article_id).execute().data[0]
        cache={'article_id':article_id,'adapted_title':'Synthetic test','adapted_text':'Test body.', 'changes':[], 'verification':{'test_fixture':True},'verification_status':'passed','preferences_snapshot':learned,'preferences_version':2,'content_hash':row['content_hash'],'analysis_version':'test-v2','rewrite_version':'test-v1','algorithm_version':'test-a1'}
        assert not _rpc(db,'sn_save_feed',p_auth_id=b,p_row=cache).get('error')
        def feed(uid, algorithm='test-a1'): return _rpc(db,'sn_verified_feed',p_auth_id=uid,p_analysis='test-v2',p_rewrite='test-v1',p_algorithm=algorithm)
        assert len(feed(b))==1 and not feed(a) and not feed(b,'other')
        db.table('articles').update({'processing_allowed':False}).eq('id',article_id).execute()
        assert not feed(b)
        db.table('articles').update({'processing_allowed':True}).eq('id',article_id).execute()
        assert _rpc(db,'sn_update_preferences',p_auth_id=b,p_expected_version=2,p_preferences=prefs)['preferences_version']==3
        assert not feed(b)
        print('Auth, private access, CAS, reading consent, feedback and cache checks passed.')
    finally:
        db.table('articles').delete().eq('id',article_id).execute()
        for uid in ids: db.auth.admin.delete_user(uid)


if __name__=='__main__': main()

-- Execute on TEST database only. Rolls back every synthetic row.
BEGIN;
DO $$
DECLARE uid uuid:=gen_random_uuid(); aid uuid:=gen_random_uuid(); n integer;
BEGIN
 INSERT INTO public.users(id,display_name) VALUES(uid,'upgrade-test-demo');
 IF NOT EXISTS(SELECT 1 FROM public.users WHERE id=uid AND preferences_version=0 AND NOT auto_learning_enabled AND NOT reading_history_enabled AND auth_user_id IS NULL) THEN RAISE EXCEPTION 'Defaults failed'; END IF;
 INSERT INTO public.articles(id,title,original_text,source_name,content_type) VALUES(aid,'test','test body','test','demo');
 IF NOT EXISTS(SELECT 1 FROM public.articles WHERE id=aid AND processing_status='not_allowed') THEN RAISE EXCEPTION 'Permission default failed'; END IF;
 INSERT INTO public.article_feedback(user_id,article_id,rating) VALUES(uid,aid,'just_right');
 BEGIN INSERT INTO public.article_feedback(user_id,article_id,rating) VALUES(uid,aid,'just_right'); RAISE EXCEPTION 'Duplicate accepted'; EXCEPTION WHEN unique_violation THEN NULL; END;
 DELETE FROM public.article_feedback WHERE user_id=uid;
 BEGIN INSERT INTO public.article_feedback(user_id,article_id,rating,category) VALUES(uid,aid,'too_sensitive',NULL); RAISE EXCEPTION 'Invalid category accepted'; EXCEPTION WHEN check_violation THEN NULL; END;
 BEGIN INSERT INTO public.article_feedback(user_id,article_id,rating,category) VALUES(uid,aid,'just_right','body_image'); RAISE EXCEPTION 'Invalid just_right accepted'; EXCEPTION WHEN check_violation THEN NULL; END;
 IF NOT public.sn_acquire_worker_lock(uid::text,'worker-a',60) THEN RAISE EXCEPTION 'Lock acquire failed'; END IF;
 IF public.sn_acquire_worker_lock(uid::text,'worker-b',60) THEN RAISE EXCEPTION 'Duplicate lock accepted'; END IF;
 IF public.sn_release_worker_lock(uid::text,'worker-b') THEN RAISE EXCEPTION 'Wrong owner released lock'; END IF;
 IF NOT public.sn_release_worker_lock(uid::text,'worker-a') THEN RAISE EXCEPTION 'Release failed'; END IF;
 IF has_table_privilege('authenticated','public.users','SELECT') OR has_table_privilege('anon','public.article_feedback','SELECT') OR has_function_privilege('authenticated','public.sn_create_profile(uuid,text)','EXECUTE') THEN RAISE EXCEPTION 'Unexpected public permissions'; END IF;
 BEGIN INSERT INTO public.article_rewrites(article_id,sentence_id,rewritten_text,content_hash,analysis_version,rewrite_version,verification,verification_status) VALUES(aid,'s1','test','hash','v2','v1','{}','pending'); RAISE EXCEPTION 'Unauthorized rewrite accepted'; EXCEPTION WHEN raise_exception THEN IF SQLERRM='Unauthorized rewrite accepted' THEN RAISE; END IF; END;
 RAISE NOTICE 'SQL smoke checks passed (transaction rolled back).';
END $$;
ROLLBACK;

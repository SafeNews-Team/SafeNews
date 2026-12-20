BEGIN;

CREATE TABLE IF NOT EXISTS public.users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    display_name text NOT NULL,
    war_security integer NOT NULL DEFAULT 0 CHECK (war_security BETWEEN 0 AND 10),
    sexual_harm_violence integer NOT NULL DEFAULT 0 CHECK (sexual_harm_violence BETWEEN 0 AND 10),
    body_image integer NOT NULL DEFAULT 0 CHECK (body_image BETWEEN 0 AND 10),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.articles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    title text NOT NULL CHECK (length(trim(title)) > 0),
    original_text text NOT NULL CHECK (length(trim(original_text)) > 0),
    source_name text NOT NULL,
    source_url text,
    published_at timestamptz,
    content_type text NOT NULL DEFAULT 'excerpt'
        CHECK (content_type IN ('full', 'excerpt', 'demo')),
    content_hash text GENERATED ALWAYS AS (md5(title || chr(10) || original_text)) STORED,
    processing_allowed boolean NOT NULL DEFAULT false,
    license text,
    attribution text,
    analysis jsonb CHECK (analysis IS NULL OR jsonb_typeof(analysis) = 'object'),
    analysis_version text,
    analyzed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source_url, content_hash)
);

CREATE TABLE IF NOT EXISTS public.personalized_feed (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    article_id uuid NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    adapted_title text NOT NULL,
    adapted_text text NOT NULL,
    changes jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(changes) = 'array'),
    verification jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(verification) = 'object'),
    verification_status text NOT NULL DEFAULT 'pending'
        CHECK (verification_status IN ('pending', 'passed', 'failed', 'fallback')),
    preferences_snapshot jsonb NOT NULL CHECK (jsonb_typeof(preferences_snapshot) = 'object'),
    analysis_version text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, article_id)
);

CREATE INDEX IF NOT EXISTS articles_published_at_idx ON public.articles(published_at DESC);
CREATE INDEX IF NOT EXISTS feed_article_id_idx ON public.personalized_feed(article_id);

ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.articles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.personalized_feed ENABLE ROW LEVEL SECURITY;

-- MVP: server-only access. No browser access, including authenticated clients.
REVOKE ALL ON public.users, public.articles, public.personalized_feed FROM anon, authenticated, PUBLIC;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.users, public.articles, public.personalized_feed TO service_role;
COMMIT;

-- Apply once, after 002/003, on a backed-up and tested database.
-- All operations are transactional; no existing rows are deleted.
BEGIN;
ALTER TABLE public.users
 ADD COLUMN auth_user_id uuid UNIQUE REFERENCES auth.users(id) ON DELETE CASCADE,
 ADD COLUMN auto_learning_enabled boolean NOT NULL DEFAULT false,
 ADD COLUMN reading_history_enabled boolean NOT NULL DEFAULT false,
 ADD COLUMN preferences_version integer NOT NULL DEFAULT 0 CHECK (preferences_version >= 0),
 ADD COLUMN last_login_at timestamptz;
ALTER TABLE public.articles ADD COLUMN ingested_at timestamptz;
UPDATE public.articles SET ingested_at=created_at;
ALTER TABLE public.articles ALTER COLUMN ingested_at SET DEFAULT now(), ALTER COLUMN ingested_at SET NOT NULL;
ALTER TABLE public.articles ADD COLUMN processing_status text GENERATED ALWAYS AS (
 CASE WHEN NOT processing_allowed THEN 'not_allowed' WHEN analysis IS NULL OR analysis_version IS NULL THEN 'pending' ELSE 'analyzed' END
) STORED;
CREATE TABLE public.reading_history (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
 article_id uuid NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE, opened_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.article_feedback (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
 article_id uuid NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
 category text, rating text NOT NULL CHECK (rating IN ('too_sensitive','just_right','too_filtered')),
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(user_id,article_id),
 CHECK ((rating='just_right' AND category IS NULL) OR (rating IN ('too_sensitive','too_filtered') AND category IS NOT NULL AND category IN ('war_security','sexual_harm_violence','body_image')))
);
CREATE TABLE public.article_rewrites (
 article_id uuid NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
 sentence_id text NOT NULL CHECK (length(trim(sentence_id))>0), rewritten_text text NOT NULL,
 content_hash text NOT NULL, analysis_version text NOT NULL, rewrite_version text NOT NULL,
 verification jsonb NOT NULL CHECK (jsonb_typeof(verification)='object'),
 verification_status text NOT NULL CHECK (verification_status IN ('pending','passed','failed')),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(article_id,sentence_id,content_hash,analysis_version,rewrite_version),
 CHECK (verification_status <> 'passed' OR (length(trim(rewritten_text))>0 AND (verification->>'structural_checks_passed') IS NOT DISTINCT FROM 'true' AND (verification->>'semantic_check') IS NOT DISTINCT FROM 'passed'))
);
CREATE TABLE public.worker_locks (
 lock_name text PRIMARY KEY, owner_id text NOT NULL, acquired_at timestamptz NOT NULL,
 expires_at timestamptz NOT NULL CHECK(expires_at>acquired_at)
);
ALTER TABLE public.personalized_feed
 ADD COLUMN content_hash text, ADD COLUMN rewrite_version text,
 ADD COLUMN algorithm_version text, ADD COLUMN preferences_version integer CHECK(preferences_version>=0);
-- Invalidate old cache entries without deleting their text or IDs.
UPDATE public.personalized_feed SET verification_status='pending', updated_at=now();
ALTER TABLE public.personalized_feed ADD CONSTRAINT feed_passed_version_check CHECK (
 verification_status <> 'passed' OR (content_hash IS NOT NULL AND analysis_version IS NOT NULL AND rewrite_version IS NOT NULL AND algorithm_version IS NOT NULL AND preferences_version IS NOT NULL)
);
CREATE INDEX reading_history_user_opened_idx ON public.reading_history(user_id,opened_at DESC);
CREATE INDEX reading_history_article_idx ON public.reading_history(article_id);
CREATE INDEX feedback_article_idx ON public.article_feedback(article_id);
CREATE INDEX rewrites_valid_idx ON public.article_rewrites(article_id,content_hash,analysis_version,rewrite_version) WHERE verification_status='passed';
CREATE INDEX articles_process_idx ON public.articles(analysis_version,id) WHERE processing_allowed;
CREATE INDEX articles_source_latest_idx ON public.articles(source_url,created_at DESC,id DESC);
CREATE INDEX feed_valid_idx ON public.personalized_feed(user_id,preferences_version,analysis_version,rewrite_version,algorithm_version) WHERE verification_status='passed';
-- Keep existing server-only architecture. Auth users are authenticated at the API boundary.
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.articles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.personalized_feed ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reading_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.article_feedback ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.article_rewrites ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.worker_locks ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.users,public.articles,public.personalized_feed,public.reading_history,public.article_feedback,public.article_rewrites,public.worker_locks FROM PUBLIC,anon,authenticated;
GRANT SELECT,INSERT,UPDATE,DELETE ON public.users,public.articles,public.personalized_feed,public.reading_history,public.article_feedback,public.article_rewrites,public.worker_locks TO service_role;

-- Private server RPCs. p_auth_id must come from a verified Supabase access token, never request JSON.
CREATE FUNCTION public.sn_snapshot(u public.users) RETURNS jsonb LANGUAGE sql STABLE SET search_path='' AS $$
 SELECT jsonb_build_object('preferences',jsonb_build_object('war_security',u.war_security,'sexual_harm_violence',u.sexual_harm_violence,'body_image',u.body_image),'preferences_version',u.preferences_version,'auto_learning_enabled',u.auto_learning_enabled,'reading_history_enabled',u.reading_history_enabled);
$$;
CREATE FUNCTION public.sn_create_profile(p_auth_id uuid,p_display_name text) RETURNS jsonb LANGUAGE plpgsql SET search_path='' AS $$
DECLARE u public.users;
BEGIN
 IF p_auth_id IS NULL OR p_display_name IS NULL OR length(trim(p_display_name))=0 THEN RAISE EXCEPTION 'Invalid profile'; END IF;
 INSERT INTO public.users(auth_user_id,display_name) VALUES(p_auth_id,trim(p_display_name)) ON CONFLICT(auth_user_id) DO NOTHING;
 SELECT * INTO STRICT u FROM public.users WHERE auth_user_id=p_auth_id;
 RETURN to_jsonb(u);
END; $$;
CREATE FUNCTION public.sn_update_preferences(p_auth_id uuid,p_expected_version integer,p_preferences jsonb DEFAULT NULL,p_consents jsonb DEFAULT NULL) RETURNS jsonb LANGUAGE plpgsql SET search_path='' AS $$
DECLARE u public.users;
BEGIN
 SELECT * INTO u FROM public.users WHERE auth_user_id=p_auth_id FOR UPDATE;
 IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
 IF p_expected_version IS DISTINCT FROM u.preferences_version THEN RETURN jsonb_build_object('error','version_conflict'); END IF;
 IF (p_preferences IS NULL)=(p_consents IS NULL) THEN RAISE EXCEPTION 'Supply either preferences or consents'; END IF;
 IF p_preferences IS NOT NULL THEN
  UPDATE public.users SET war_security=(p_preferences->>'war_security')::integer, sexual_harm_violence=(p_preferences->>'sexual_harm_violence')::integer, body_image=(p_preferences->>'body_image')::integer, preferences_version=preferences_version+1 WHERE id=u.id RETURNING * INTO u;
 ELSE
  UPDATE public.users SET auto_learning_enabled=(p_consents->>'auto_learning_enabled')::boolean, reading_history_enabled=(p_consents->>'reading_history_enabled')::boolean, preferences_version=preferences_version+1 WHERE id=u.id RETURNING * INTO u;
 END IF;
 RETURN public.sn_snapshot(u);
END; $$;
CREATE FUNCTION public.sn_submit_feedback(p_auth_id uuid,p_article_id uuid,p_category text,p_rating text,p_expected_version integer,p_new_preferences jsonb DEFAULT NULL) RETURNS jsonb LANGUAGE plpgsql SET search_path='' AS $$
DECLARE u public.users; changed boolean:=false;
BEGIN
 SELECT * INTO u FROM public.users WHERE auth_user_id=p_auth_id FOR UPDATE;
 IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
 IF EXISTS(SELECT 1 FROM public.article_feedback WHERE user_id=u.id AND article_id=p_article_id) THEN
  RETURN public.sn_snapshot(u)||jsonb_build_object('duplicate',true,'preferences_changed',false);
 END IF;
 IF NOT EXISTS(SELECT 1 FROM public.articles WHERE id=p_article_id) THEN RETURN jsonb_build_object('error','not_found'); END IF;
 IF p_expected_version IS DISTINCT FROM u.preferences_version THEN RETURN jsonb_build_object('error','version_conflict'); END IF;
 IF u.auto_learning_enabled AND p_rating<>'just_right' AND p_new_preferences IS NULL THEN RAISE EXCEPTION 'Learning result required'; END IF;
 INSERT INTO public.article_feedback(user_id,article_id,category,rating) VALUES(u.id,p_article_id,p_category,p_rating);
 IF u.auto_learning_enabled AND p_rating<>'just_right' AND p_new_preferences IS NOT NULL THEN
  changed:= (u.war_security,u.sexual_harm_violence,u.body_image) IS DISTINCT FROM ((p_new_preferences->>'war_security')::integer,(p_new_preferences->>'sexual_harm_violence')::integer,(p_new_preferences->>'body_image')::integer);
  IF changed THEN
   UPDATE public.users SET war_security=(p_new_preferences->>'war_security')::integer, sexual_harm_violence=(p_new_preferences->>'sexual_harm_violence')::integer, body_image=(p_new_preferences->>'body_image')::integer, preferences_version=preferences_version+1 WHERE id=u.id RETURNING * INTO u;
  END IF;
 END IF;
 RETURN public.sn_snapshot(u)||jsonb_build_object('duplicate',false,'preferences_changed',changed);
END; $$;
CREATE FUNCTION public.sn_record_open(p_auth_id uuid,p_article_id uuid) RETURNS boolean LANGUAGE plpgsql SET search_path='' AS $$
DECLARE u public.users;
BEGIN
 SELECT * INTO u FROM public.users WHERE auth_user_id=p_auth_id FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Profile not found'; END IF;
 IF NOT u.reading_history_enabled THEN RETURN false; END IF;
 INSERT INTO public.reading_history(user_id,article_id) VALUES(u.id,p_article_id);
 RETURN true;
END; $$;
CREATE FUNCTION public.sn_delete_history(p_auth_id uuid) RETURNS integer LANGUAGE plpgsql SET search_path='' AS $$
DECLARE n integer; uid uuid;
BEGIN
 SELECT id INTO STRICT uid FROM public.users WHERE auth_user_id=p_auth_id FOR UPDATE;
 DELETE FROM public.reading_history WHERE user_id=uid;
 GET DIAGNOSTICS n=ROW_COUNT; RETURN n;
END; $$;
-- Preserve immutable article versions: workers may update analysis/permission, never original content in place.
CREATE FUNCTION public.sn_article_immutable() RETURNS trigger LANGUAGE plpgsql SET search_path='' AS $$
BEGIN
 IF (NEW.title,NEW.original_text,NEW.source_url) IS DISTINCT FROM (OLD.title,OLD.original_text,OLD.source_url) THEN RAISE EXCEPTION 'Insert a new article version instead'; END IF;
 RETURN NEW;
END; $$;
CREATE TRIGGER sn_article_immutable BEFORE UPDATE ON public.articles FOR EACH ROW EXECUTE FUNCTION public.sn_article_immutable();
-- Reject stale/unauthorized rewrites even when the worker writes directly through PostgREST.
CREATE FUNCTION public.sn_check_rewrite() RETURNS trigger LANGUAGE plpgsql SET search_path='' AS $$
DECLARE a public.articles;
BEGIN
 SELECT * INTO a FROM public.articles WHERE id=NEW.article_id FOR SHARE;
 IF NOT FOUND OR NOT a.processing_allowed OR a.content_hash IS DISTINCT FROM NEW.content_hash OR a.analysis_version IS DISTINCT FROM NEW.analysis_version OR a.analysis IS NULL THEN RAISE EXCEPTION 'Rewrite article not eligible or version changed'; END IF;
 RETURN NEW;
END; $$;
CREATE TRIGGER sn_check_rewrite BEFORE INSERT OR UPDATE ON public.article_rewrites FOR EACH ROW EXECUTE FUNCTION public.sn_check_rewrite();
CREATE FUNCTION public.sn_valid_rewrites(p_article_id uuid,p_hash text,p_analysis text,p_rewrite text) RETURNS SETOF public.article_rewrites LANGUAGE sql STABLE SET search_path='' AS $$
 SELECT r.* FROM public.article_rewrites r JOIN public.articles a ON a.id=r.article_id WHERE r.article_id=p_article_id AND r.content_hash=p_hash AND r.analysis_version=p_analysis AND r.rewrite_version=p_rewrite AND r.verification_status='passed' AND a.processing_allowed AND a.analysis IS NOT NULL AND a.content_hash=r.content_hash AND a.analysis_version=r.analysis_version AND NOT EXISTS(SELECT 1 FROM public.articles newer WHERE a.source_url IS NOT NULL AND newer.source_url=a.source_url AND (newer.created_at,newer.id)>(a.created_at,a.id));
$$;
CREATE FUNCTION public.sn_save_feed(p_auth_id uuid,p_row jsonb) RETURNS jsonb LANGUAGE plpgsql SET search_path='' AS $$
DECLARE u public.users; a public.articles; f public.personalized_feed;
BEGIN
 SELECT * INTO u FROM public.users WHERE auth_user_id=p_auth_id FOR SHARE;
 IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
 SELECT * INTO a FROM public.articles WHERE id=(p_row->>'article_id')::uuid FOR SHARE;
 IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
 IF (p_row->>'preferences_version')::integer IS DISTINCT FROM u.preferences_version OR p_row->'preferences_snapshot' IS DISTINCT FROM (public.sn_snapshot(u)->'preferences') THEN RETURN jsonb_build_object('error','version_conflict'); END IF;
 IF NOT a.processing_allowed OR a.analysis IS NULL OR a.content_hash IS DISTINCT FROM p_row->>'content_hash' OR a.analysis_version IS DISTINCT FROM p_row->>'analysis_version' OR a.content_hash IS NULL OR a.analysis_version IS NULL OR p_row->>'verification_status' IS DISTINCT FROM 'passed' OR nullif(trim(p_row->>'rewrite_version'),'') IS NULL OR nullif(trim(p_row->>'algorithm_version'),'') IS NULL OR EXISTS(SELECT 1 FROM public.articles newer WHERE a.source_url IS NOT NULL AND newer.source_url=a.source_url AND (newer.created_at,newer.id)>(a.created_at,a.id)) THEN RETURN jsonb_build_object('error','invalid_cache'); END IF;
 INSERT INTO public.personalized_feed(user_id,article_id,adapted_title,adapted_text,changes,verification,verification_status,preferences_snapshot,analysis_version,content_hash,rewrite_version,algorithm_version,preferences_version)
 VALUES(u.id,a.id,p_row->>'adapted_title',p_row->>'adapted_text',p_row->'changes',p_row->'verification','passed',p_row->'preferences_snapshot',a.analysis_version,a.content_hash,p_row->>'rewrite_version',p_row->>'algorithm_version',u.preferences_version)
 ON CONFLICT(user_id,article_id) DO UPDATE SET adapted_title=EXCLUDED.adapted_title,adapted_text=EXCLUDED.adapted_text,changes=EXCLUDED.changes,verification=EXCLUDED.verification,verification_status='passed',preferences_snapshot=EXCLUDED.preferences_snapshot,analysis_version=EXCLUDED.analysis_version,content_hash=EXCLUDED.content_hash,rewrite_version=EXCLUDED.rewrite_version,algorithm_version=EXCLUDED.algorithm_version,preferences_version=EXCLUDED.preferences_version,updated_at=now() RETURNING * INTO f;
 RETURN to_jsonb(f);
END; $$;
CREATE FUNCTION public.sn_verified_feed(p_auth_id uuid,p_analysis text,p_rewrite text,p_algorithm text) RETURNS SETOF public.personalized_feed LANGUAGE sql STABLE SET search_path='' AS $$
 SELECT f.* FROM public.personalized_feed f JOIN public.users u ON u.id=f.user_id JOIN public.articles a ON a.id=f.article_id
 WHERE u.auth_user_id=p_auth_id AND a.processing_allowed AND a.analysis IS NOT NULL AND f.verification_status='passed' AND f.content_hash=a.content_hash AND f.analysis_version=a.analysis_version AND f.analysis_version=p_analysis AND f.rewrite_version=p_rewrite AND f.algorithm_version=p_algorithm AND f.preferences_version=u.preferences_version AND f.preferences_snapshot=(public.sn_snapshot(u)->'preferences') AND NOT EXISTS(SELECT 1 FROM public.articles newer WHERE a.source_url IS NOT NULL AND newer.source_url=a.source_url AND (newer.created_at,newer.id)>(a.created_at,a.id));
$$;
-- Atomic server-time lease API for Gali to adopt; compatible with existing table columns.
CREATE FUNCTION public.sn_acquire_worker_lock(p_lock_name text,p_owner_id text,p_ttl_seconds integer) RETURNS boolean LANGUAGE plpgsql SET search_path='' AS $$
DECLARE n integer;
BEGIN
 IF p_ttl_seconds IS NULL OR p_ttl_seconds<=0 THEN RAISE EXCEPTION 'Invalid TTL'; END IF;
 INSERT INTO public.worker_locks AS l(lock_name,owner_id,acquired_at,expires_at) VALUES(p_lock_name,p_owner_id,clock_timestamp(),clock_timestamp()+make_interval(secs=>p_ttl_seconds)) ON CONFLICT(lock_name) DO UPDATE SET owner_id=EXCLUDED.owner_id,acquired_at=EXCLUDED.acquired_at,expires_at=EXCLUDED.expires_at WHERE l.expires_at<=clock_timestamp();
 GET DIAGNOSTICS n=ROW_COUNT; RETURN n=1;
END; $$;
CREATE FUNCTION public.sn_release_worker_lock(p_lock_name text,p_owner_id text) RETURNS boolean LANGUAGE plpgsql SET search_path='' AS $$
DECLARE n integer;
BEGIN DELETE FROM public.worker_locks WHERE lock_name=p_lock_name AND owner_id=p_owner_id; GET DIAGNOSTICS n=ROW_COUNT; RETURN n=1; END; $$;
-- PostgreSQL grants EXECUTE to PUBLIC by default: explicitly close every new RPC.
DO $$ DECLARE f record; BEGIN
 FOR f IN SELECT p.oid::regprocedure AS signature FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public' AND p.proname IN ('sn_snapshot','sn_create_profile','sn_update_preferences','sn_submit_feedback','sn_record_open','sn_delete_history','sn_article_immutable','sn_check_rewrite','sn_valid_rewrites','sn_save_feed','sn_verified_feed','sn_acquire_worker_lock','sn_release_worker_lock') LOOP
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC, anon, authenticated', f.signature);
  EXECUTE format('GRANT EXECUTE ON FUNCTION %s TO service_role', f.signature);
 END LOOP;
END $$;
COMMIT;

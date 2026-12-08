BEGIN;

CREATE TABLE IF NOT EXISTS public.users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    display_name text NOT NULL,
    war_threshold integer NOT NULL DEFAULT 5 CHECK (war_threshold BETWEEN 1 AND 10),
    violence_threshold integer NOT NULL DEFAULT 5 CHECK (violence_threshold BETWEEN 1 AND 10),
    body_image_threshold integer NOT NULL DEFAULT 5 CHECK (body_image_threshold BETWEEN 1 AND 10),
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

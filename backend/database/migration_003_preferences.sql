-- Existing SafeNews database: align preferences and categories with frontend.
BEGIN;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema='public' AND table_name='users' AND column_name='war_threshold') THEN
    ALTER TABLE public.users DROP CONSTRAINT IF EXISTS users_war_threshold_check,
      DROP CONSTRAINT IF EXISTS users_violence_threshold_check,
      DROP CONSTRAINT IF EXISTS users_body_image_threshold_check;
    ALTER TABLE public.users RENAME COLUMN war_threshold TO war_security;
    ALTER TABLE public.users RENAME COLUMN violence_threshold TO sexual_harm_violence;
    ALTER TABLE public.users RENAME COLUMN body_image_threshold TO body_image;
    -- Rescale old 1..10 tolerance into new 10..0 adaptation level.
    UPDATE public.users SET
      war_security = round((10-war_security)*10.0/9)::integer,
      sexual_harm_violence = round((10-sexual_harm_violence)*10.0/9)::integer,
      body_image = round((10-body_image)*10.0/9)::integer;
    ALTER TABLE public.users ALTER COLUMN war_security SET DEFAULT 0,
      ALTER COLUMN sexual_harm_violence SET DEFAULT 0,
      ALTER COLUMN body_image SET DEFAULT 0,
      ADD CONSTRAINT users_war_security_check CHECK (war_security BETWEEN 0 AND 10),
      ADD CONSTRAINT users_sexual_harm_violence_check CHECK (sexual_harm_violence BETWEEN 0 AND 10),
      ADD CONSTRAINT users_body_image_check CHECK (body_image BETWEEN 0 AND 10);
    -- Preserve text and IDs, but invalidate stale generated versions for regeneration.
    UPDATE public.personalized_feed SET
      preferences_snapshot = '{}'::jsonb,
      verification_status = 'pending',
      verification = '{}'::jsonb,
      updated_at = now();
    -- Rename legacy category values in cached AI sentence arrays, preserving other fields.
    UPDATE public.articles AS a
    SET analysis = jsonb_set(a.analysis, '{sentences}', (
      SELECT jsonb_agg(CASE s.value->>'category'
        WHEN 'war' THEN jsonb_set(s.value, '{category}', '"war_security"'::jsonb)
        WHEN 'violence' THEN jsonb_set(s.value, '{category}', '"sexual_harm_violence"'::jsonb)
        ELSE s.value END ORDER BY s.ord)
      FROM jsonb_array_elements(a.analysis->'sentences') WITH ORDINALITY AS s(value, ord)
    ))
    WHERE jsonb_typeof(a.analysis->'sentences') = 'array'
      AND EXISTS (SELECT 1 FROM jsonb_array_elements(CASE WHEN jsonb_typeof(a.analysis->'sentences') = 'array' THEN a.analysis->'sentences' ELSE '[]'::jsonb END) AS x(value) WHERE x.value->>'category' IN ('war','violence'));
  END IF;
END $$;
COMMIT;

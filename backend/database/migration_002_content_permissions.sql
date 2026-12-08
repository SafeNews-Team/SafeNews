BEGIN;
ALTER TABLE public.articles
    ADD COLUMN IF NOT EXISTS processing_allowed boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS license text,
    ADD COLUMN IF NOT EXISTS attribution text;
UPDATE public.articles
SET processing_allowed = true,
    license = 'SafeNews original demo',
    attribution = 'SafeNews Team'
WHERE content_type = 'demo';
COMMIT;

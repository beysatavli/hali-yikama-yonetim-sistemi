BEGIN;

ALTER TABLE public.carpets
ADD COLUMN IF NOT EXISTS texture VARCHAR(120)
CHECK (texture IS NULL OR char_length(trim(texture)) > 0);

COMMIT;

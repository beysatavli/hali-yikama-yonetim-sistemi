BEGIN;

CREATE TABLE IF NOT EXISTS public.vendor_review_replies (
    review_id BIGINT PRIMARY KEY REFERENCES public.vendor_reviews (id) ON DELETE RESTRICT,
    author_user_id BIGINT NOT NULL REFERENCES public.users (id) ON DELETE RESTRICT,
    body TEXT NOT NULL CHECK (char_length(body) <= 2000 AND body ~ '[^[:space:]]'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE IF NOT EXISTS public.vendor_review_moderation (
    review_id BIGINT PRIMARY KEY REFERENCES public.vendor_reviews (id) ON DELETE RESTRICT,
    hidden BOOLEAN NOT NULL,
    reason TEXT NOT NULL CHECK (char_length(reason) <= 2000 AND reason ~ '[^[:space:]]'),
    moderated_by BIGINT NOT NULL REFERENCES public.users (id) ON DELETE RESTRICT,
    moderated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS public.vendor_review_reports (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    review_id BIGINT NOT NULL REFERENCES public.vendor_reviews (id) ON DELETE RESTRICT,
    reporter_user_id BIGINT NOT NULL REFERENCES public.users (id) ON DELETE RESTRICT,
    reason TEXT NOT NULL CHECK (char_length(reason) <= 2000 AND reason ~ '[^[:space:]]'),
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    resolution TEXT CHECK (char_length(resolution) <= 2000 AND resolution ~ '[^[:space:]]'),
    resolved_by BIGINT REFERENCES public.users (id) ON DELETE RESTRICT,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (review_id, reporter_user_id),
    CHECK (
        (status = 'pending' AND resolution IS NULL AND resolved_by IS NULL AND resolved_at IS NULL)
        OR (status IN ('resolved', 'dismissed') AND resolution IS NOT NULL AND resolved_by IS NOT NULL
            AND resolved_at IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS vendor_review_reports_status_id_idx
    ON public.vendor_review_reports (status, id DESC);

COMMIT;

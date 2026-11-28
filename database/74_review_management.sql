BEGIN;

-- Her değerlendirme için ölçüt bazlı ek puanlar saklanabilir.
-- Genel puan mevcut vendor_reviews.rating alanında kalır.
CREATE TABLE IF NOT EXISTS public.vendor_review_ratings (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    review_id BIGINT NOT NULL,
    criterion VARCHAR(40) NOT NULL,
    rating SMALLINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT vendor_review_ratings_review_fk
        FOREIGN KEY (review_id)
        REFERENCES public.vendor_reviews (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_review_ratings_criterion_check
        CHECK (criterion IN (
            'cleaning_quality',
            'stain_removal',
            'staff',
            'on_time_delivery',
            'price_performance'
        )),

    CONSTRAINT vendor_review_ratings_rating_check
        CHECK (rating BETWEEN 1 AND 5),

    CONSTRAINT vendor_review_ratings_review_criterion_unique
        UNIQUE (review_id, criterion)
);

-- Değerlendirmeye eklenen fotoğrafları dosya kayıtlarına bağlar.
CREATE TABLE IF NOT EXISTS public.vendor_review_photos (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    review_id BIGINT NOT NULL,
    media_file_id BIGINT NOT NULL,
    uploaded_by BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT vendor_review_photos_review_fk
        FOREIGN KEY (review_id)
        REFERENCES public.vendor_reviews (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_review_photos_media_fk
        FOREIGN KEY (media_file_id)
        REFERENCES public.media_files (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_review_photos_uploader_fk
        FOREIGN KEY (uploaded_by)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_review_photos_review_media_unique
        UNIQUE (review_id, media_file_id)
);

-- Firma cevabını değerlendirmeden ayrı saklar; özgün müşteri yorumu korunur.
CREATE UNIQUE INDEX IF NOT EXISTS vendor_reviews_id_vendor_unique
    ON public.vendor_reviews (id, vendor_id);

CREATE TABLE IF NOT EXISTS public.vendor_review_responses (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    review_id BIGINT NOT NULL UNIQUE,
    vendor_id BIGINT NOT NULL,
    responded_by BIGINT NOT NULL,
    response_text TEXT NOT NULL,
    responded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT vendor_review_responses_review_vendor_fk
        FOREIGN KEY (review_id, vendor_id)
        REFERENCES public.vendor_reviews (id, vendor_id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_review_responses_vendor_fk
        FOREIGN KEY (vendor_id)
        REFERENCES public.vendors (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_review_responses_user_fk
        FOREIGN KEY (responded_by)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_review_responses_text_check
        CHECK (CHAR_LENGTH(TRIM(response_text)) > 0)
);

-- Yönetici gizleme/kaldırma/geri açma kararlarının geçmişini saklar.
CREATE TABLE IF NOT EXISTS public.vendor_review_moderation_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    review_id BIGINT NOT NULL,
    moderator_user_id BIGINT NOT NULL,
    action VARCHAR(20) NOT NULL,
    reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT vendor_review_moderation_review_fk
        FOREIGN KEY (review_id)
        REFERENCES public.vendor_reviews (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_review_moderation_user_fk
        FOREIGN KEY (moderator_user_id)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_review_moderation_action_check
        CHECK (action IN ('hidden', 'removed', 'restored')),

    CONSTRAINT vendor_review_moderation_reason_check
        CHECK (
            (action = 'restored' AND
                (reason IS NULL OR CHAR_LENGTH(TRIM(reason)) > 0))
            OR
            (action IN ('hidden', 'removed') AND
                reason IS NOT NULL AND CHAR_LENGTH(TRIM(reason)) > 0)
        )
);

CREATE INDEX IF NOT EXISTS vendor_review_moderation_latest_idx
    ON public.vendor_review_moderation_events (review_id, created_at DESC, id DESC);

CREATE OR REPLACE FUNCTION public.protect_vendor_review_moderation_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'Yorum moderasyon geçmişi değiştirilemez veya silinemez.';
END;
$$;

DROP TRIGGER IF EXISTS vendor_review_moderation_immutable
    ON public.vendor_review_moderation_events;

CREATE TRIGGER vendor_review_moderation_immutable
BEFORE UPDATE OR DELETE
ON public.vendor_review_moderation_events
FOR EACH ROW
EXECUTE FUNCTION public.protect_vendor_review_moderation_history();

DROP TRIGGER IF EXISTS vendor_review_moderation_no_truncate
    ON public.vendor_review_moderation_events;

CREATE TRIGGER vendor_review_moderation_no_truncate
BEFORE TRUNCATE
ON public.vendor_review_moderation_events
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_vendor_review_moderation_history();

COMMIT;

-- Beklenen sonuç: 4 yeni tablo.
SELECT COUNT(*) AS olusturulan_tablo_sayisi
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_name IN (
      'vendor_review_ratings',
      'vendor_review_photos',
      'vendor_review_responses',
      'vendor_review_moderation_events'
  );

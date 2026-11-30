BEGIN;

CREATE TABLE IF NOT EXISTS public.order_media_consents (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    consent_type VARCHAR(30) NOT NULL,
    decision VARCHAR(20) NOT NULL,
    consent_version VARCHAR(30) NOT NULL,
    consent_text TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT order_media_consents_order_customer_fk
        FOREIGN KEY (order_id, customer_id)
        REFERENCES public.orders (id, customer_id)
        ON DELETE RESTRICT,

    CONSTRAINT order_media_consents_type_check
        CHECK (
            consent_type IN (
                'photo_storage',
                'ai_analysis',
                'marketing_use'
            )
        ),

    CONSTRAINT order_media_consents_decision_check
        CHECK (decision IN ('granted', 'withdrawn')),

    CONSTRAINT order_media_consents_version_check
        CHECK (CHAR_LENGTH(TRIM(consent_version)) > 0),

    CONSTRAINT order_media_consents_text_check
        CHECK (CHAR_LENGTH(TRIM(consent_text)) > 0)
);

CREATE INDEX IF NOT EXISTS order_media_consents_order_type_idx
    ON public.order_media_consents (order_id, consent_type, recorded_at DESC, id);

CREATE INDEX IF NOT EXISTS order_media_consents_customer_idx
    ON public.order_media_consents (customer_id, recorded_at DESC);

CREATE OR REPLACE FUNCTION public.protect_order_media_consent_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Medya izin geçmişi değiştirilemez veya silinemez; yeni bir karar kaydı ekleyin.';
END;
$$;

DROP TRIGGER IF EXISTS order_media_consents_immutable
    ON public.order_media_consents;

CREATE TRIGGER order_media_consents_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE
ON public.order_media_consents
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_order_media_consent_history();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'order_media_consents') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name = 'order_media_consents_immutable') AS tetikleyici_sayisi;

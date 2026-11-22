BEGIN;

CREATE TABLE IF NOT EXISTS public.order_terms_acceptances (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    terms_version VARCHAR(30) NOT NULL,
    terms_text TEXT NOT NULL,
    accepted_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT order_terms_acceptances_order_customer_fk
        FOREIGN KEY (order_id, customer_id)
        REFERENCES public.orders (id, customer_id)
        ON DELETE RESTRICT,

    CONSTRAINT order_terms_acceptances_version_check
        CHECK (CHAR_LENGTH(TRIM(terms_version)) > 0),

    CONSTRAINT order_terms_acceptances_text_check
        CHECK (CHAR_LENGTH(TRIM(terms_text)) > 0),

    CONSTRAINT order_terms_acceptances_order_version_unique
        UNIQUE (order_id, terms_version)
);

CREATE INDEX IF NOT EXISTS order_terms_acceptances_customer_idx
    ON public.order_terms_acceptances (customer_id, accepted_at DESC);

CREATE OR REPLACE FUNCTION public.protect_order_terms_acceptance()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Kabul edilen hizmet koşulları kaydı değiştirilemez veya silinemez.';
END;
$$;

DROP TRIGGER IF EXISTS order_terms_acceptances_immutable
    ON public.order_terms_acceptances;

CREATE TRIGGER order_terms_acceptances_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE
ON public.order_terms_acceptances
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_order_terms_acceptance();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'order_terms_acceptances') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name = 'order_terms_acceptances_immutable')
       AS tetikleyici_sayisi;

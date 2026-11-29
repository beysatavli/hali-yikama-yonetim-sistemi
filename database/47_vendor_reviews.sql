BEGIN;

CREATE TABLE IF NOT EXISTS public.vendor_reviews (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    vendor_id BIGINT NOT NULL,
    rating SMALLINT NOT NULL,
    review_text TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT vendor_reviews_order_customer_fk
        FOREIGN KEY (order_id, customer_id)
        REFERENCES public.orders (id, customer_id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_reviews_order_vendor_fk
        FOREIGN KEY (order_id, vendor_id)
        REFERENCES public.orders (id, vendor_id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_reviews_rating_check
        CHECK (rating BETWEEN 1 AND 5),

    CONSTRAINT vendor_reviews_text_check
        CHECK (
            review_text IS NULL
            OR CHAR_LENGTH(TRIM(review_text)) > 0
        )
);

CREATE INDEX IF NOT EXISTS vendor_reviews_vendor_created_idx
    ON public.vendor_reviews (vendor_id, created_at DESC);

CREATE OR REPLACE FUNCTION public.guard_vendor_review()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    order_customer_id BIGINT;
    order_vendor_id BIGINT;
    order_status VARCHAR(40);
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'Değerlendirme kaydı değiştirilemez veya silinemez.';
    END IF;

    SELECT customer_id, vendor_id, status
    INTO order_customer_id, order_vendor_id, order_status
    FROM public.orders
    WHERE id = NEW.order_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Sipariş bulunamadı.';
    END IF;

    IF NEW.customer_id <> order_customer_id
       OR NEW.vendor_id <> order_vendor_id THEN
        RAISE EXCEPTION 'Değerlendirme siparişin müşterisi ve firmasıyla eşleşmelidir.';
    END IF;

    IF order_status <> 'delivered' THEN
        RAISE EXCEPTION 'Yalnızca teslim edilmiş sipariş değerlendirilebilir.';
    END IF;

    NEW.created_at := clock_timestamp();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS vendor_reviews_guard
    ON public.vendor_reviews;

CREATE TRIGGER vendor_reviews_guard
BEFORE INSERT OR UPDATE OR DELETE
ON public.vendor_reviews
FOR EACH ROW
EXECUTE FUNCTION public.guard_vendor_review();

COMMIT;

-- Tablo ve tetikleyiciyi kontrol et.
SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'vendor_reviews') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name = 'vendor_reviews_guard') AS tetikleyici_sayisi;

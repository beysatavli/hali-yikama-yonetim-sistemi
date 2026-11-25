BEGIN;

CREATE OR REPLACE FUNCTION public.guard_quote_item_inspection_version()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    parent_quote_type VARCHAR(20);
BEGIN
    SELECT quote_type
    INTO parent_quote_type
    FROM public.quotes
    WHERE id = NEW.quote_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Teklif bulunamadı.';
    END IF;

    IF parent_quote_type = 'final'
       AND NEW.order_item_id IS NOT NULL THEN
        IF NEW.inspection_id IS NULL THEN
            RAISE EXCEPTION 'Kesin teklif kalemi fiziksel kontrol sürümüne bağlanmalıdır.';
        END IF;

        IF EXISTS (
            SELECT 1
            FROM public.quote_items AS qi
            WHERE qi.quote_id = NEW.quote_id
              AND qi.order_item_id = NEW.order_item_id
              AND qi.id IS DISTINCT FROM NEW.id
              AND qi.inspection_id IS DISTINCT FROM NEW.inspection_id
        ) THEN
            RAISE EXCEPTION 'Aynı kesin teklifte bir halının tüm kalemleri aynı fiziksel kontrol sürümünü kullanmalıdır.';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS quote_items_inspection_version_guard
    ON public.quote_items;

CREATE TRIGGER quote_items_inspection_version_guard
BEFORE INSERT OR UPDATE OF quote_id, order_item_id, inspection_id
ON public.quote_items
FOR EACH ROW
EXECUTE FUNCTION public.guard_quote_item_inspection_version();

COMMIT;

SELECT COUNT(DISTINCT trigger_name) AS tetikleyici_sayisi
FROM information_schema.triggers
WHERE event_object_schema = 'public'
  AND event_object_table = 'quote_items'
  AND trigger_name = 'quote_items_inspection_version_guard';

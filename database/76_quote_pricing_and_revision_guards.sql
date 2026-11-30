BEGIN;

-- Numeric NaN compares greater than finite values in PostgreSQL. Explicitly
-- exclude it at the stored-measurement and stored-tariff boundaries.
ALTER TABLE public.carpets
    ADD CONSTRAINT carpets_length_finite_check
        CHECK (length_m IS NULL OR length_m NOT IN ('NaN'::NUMERIC, 'Infinity'::NUMERIC, '-Infinity'::NUMERIC)),
    ADD CONSTRAINT carpets_width_finite_check
        CHECK (width_m IS NULL OR width_m NOT IN ('NaN'::NUMERIC, 'Infinity'::NUMERIC, '-Infinity'::NUMERIC));

ALTER TABLE public.order_items
    ADD CONSTRAINT order_items_declared_length_finite_check
        CHECK (declared_length_m IS NULL OR declared_length_m NOT IN ('NaN'::NUMERIC, 'Infinity'::NUMERIC, '-Infinity'::NUMERIC)),
    ADD CONSTRAINT order_items_declared_width_finite_check
        CHECK (declared_width_m IS NULL OR declared_width_m NOT IN ('NaN'::NUMERIC, 'Infinity'::NUMERIC, '-Infinity'::NUMERIC));

ALTER TABLE public.carpet_inspections
    ADD CONSTRAINT carpet_inspections_length_finite_check
        CHECK (length_m NOT IN ('NaN'::NUMERIC, 'Infinity'::NUMERIC, '-Infinity'::NUMERIC)),
    ADD CONSTRAINT carpet_inspections_width_finite_check
        CHECK (width_m NOT IN ('NaN'::NUMERIC, 'Infinity'::NUMERIC, '-Infinity'::NUMERIC));

ALTER TABLE public.ai_analyses
    ADD CONSTRAINT ai_analyses_dimensions_finite_check
        CHECK (
            (predicted_length_m IS NULL OR predicted_length_m NOT IN ('NaN'::NUMERIC, 'Infinity'::NUMERIC, '-Infinity'::NUMERIC))
            AND (predicted_width_m IS NULL OR predicted_width_m NOT IN ('NaN'::NUMERIC, 'Infinity'::NUMERIC, '-Infinity'::NUMERIC))
        );

ALTER TABLE public.vendor_carpet_prices
    ADD CONSTRAINT vendor_carpet_prices_finite_check
        CHECK (price_per_sqm NOT IN ('NaN'::NUMERIC, 'Infinity'::NUMERIC, '-Infinity'::NUMERIC));

ALTER TABLE public.vendor_stain_prices
    ADD CONSTRAINT vendor_stain_prices_finite_check
        CHECK (unit_price NOT IN ('NaN'::NUMERIC, 'Infinity'::NUMERIC, '-Infinity'::NUMERIC));

ALTER TABLE public.vendor_extra_service_prices
    ADD CONSTRAINT vendor_extra_service_prices_finite_check
        CHECK (unit_price NOT IN ('NaN'::NUMERIC, 'Infinity'::NUMERIC, '-Infinity'::NUMERIC));

-- A stain can be charged through the generated stain_treatment lines or as
-- one of the stain-treatment extra services, but not through both paths on
-- the same quote and carpet. The existing quote-row lock serializes writers.
CREATE INDEX quote_items_stain_treatment_quote_item_idx
    ON public.quote_items (quote_id, order_item_id)
    WHERE line_type = 'stain_treatment';

CREATE OR REPLACE FUNCTION public.guard_quote_stain_double_charge()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    service_code TEXT;
    duplicate_path BOOLEAN := FALSE;
BEGIN
    IF NEW.order_item_id IS NULL
       OR NEW.line_type NOT IN ('stain_treatment', 'extra_service') THEN
        RETURN NEW;
    END IF;

    -- Serialize this decision with all other edits to the same draft quote.
    PERFORM 1 FROM public.quotes WHERE id = NEW.quote_id FOR UPDATE;

    IF NEW.line_type = 'stain_treatment' THEN
        SELECT EXISTS (
            SELECT 1
            FROM public.quote_items qi
            JOIN public.extra_services es ON es.id = qi.extra_service_id
            WHERE qi.quote_id = NEW.quote_id
              AND qi.order_item_id = NEW.order_item_id
              AND qi.id IS DISTINCT FROM NEW.id
              AND qi.line_type = 'extra_service'
              AND es.code IN ('professional_stain_removal', 'intensive_stain_treatment')
        ) INTO duplicate_path;
    ELSE
        SELECT code INTO service_code
        FROM public.extra_services
        WHERE id = NEW.extra_service_id;

        IF service_code IN ('professional_stain_removal', 'intensive_stain_treatment') THEN
            SELECT EXISTS (
                SELECT 1
                FROM public.quote_items qi
                WHERE qi.quote_id = NEW.quote_id
                  AND qi.order_item_id = NEW.order_item_id
                  AND qi.id IS DISTINCT FROM NEW.id
                  AND qi.line_type = 'stain_treatment'
            ) INTO duplicate_path;
        END IF;
    END IF;

    IF duplicate_path THEN
        RAISE EXCEPTION
            'Aynı halının leke işlemi normal leke ve leke ek hizmeti yollarından birlikte ücretlendirilemez.';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS quote_items_stain_double_charge_guard
    ON public.quote_items;
CREATE TRIGGER quote_items_stain_double_charge_guard
BEFORE INSERT OR UPDATE OF quote_id, order_item_id, line_type, extra_service_id
ON public.quote_items
FOR EACH ROW
EXECUTE FUNCTION public.guard_quote_stain_double_charge();

-- Every quote version belongs to one unbroken same-order/same-type chain.
-- Version 1 is the root; each later version points to the immediately previous
-- version. Existing quote content remains unchanged by this migration.
CREATE OR REPLACE FUNCTION public.guard_quote_revision_chain()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    previous_version INTEGER;
    previous_order_id BIGINT;
    previous_quote_type VARCHAR(20);
BEGIN
    IF TG_OP = 'UPDATE'
       AND (OLD.status <> 'draft' OR EXISTS (
           SELECT 1 FROM public.quotes child
           WHERE child.previous_quote_id = OLD.id
       ))
       AND (NEW.order_id, NEW.version_number, NEW.quote_type, NEW.previous_quote_id)
           IS DISTINCT FROM
           (OLD.order_id, OLD.version_number, OLD.quote_type, OLD.previous_quote_id) THEN
        RAISE EXCEPTION 'Kullanılan teklif revizyon zinciri değiştirilemez.';
    END IF;

    IF NEW.version_number = 1 THEN
        IF NEW.previous_quote_id IS NOT NULL THEN
            RAISE EXCEPTION 'İlk teklif sürümünün önceki teklif bağlantısı olamaz.';
        END IF;
        RETURN NEW;
    END IF;

    IF NEW.previous_quote_id IS NULL THEN
        RAISE EXCEPTION 'Revize teklif önceki teklif sürümüne bağlanmalıdır.';
    END IF;

    SELECT version_number, order_id, quote_type
      INTO previous_version, previous_order_id, previous_quote_type
      FROM public.quotes
     WHERE id = NEW.previous_quote_id;

    IF NOT FOUND
       OR previous_order_id <> NEW.order_id
       OR previous_quote_type <> NEW.quote_type
       OR previous_version <> NEW.version_number - 1 THEN
        RAISE EXCEPTION
            'Revize teklif aynı sipariş ve türdeki hemen önceki sürüme bağlanmalıdır.';
    END IF;

    IF NULLIF(BTRIM(NEW.revision_reason), '') IS NULL THEN
        RAISE EXCEPTION 'Revize teklif için açıklama gereklidir.';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS quotes_revision_chain_guard ON public.quotes;
CREATE TRIGGER quotes_revision_chain_guard
BEFORE INSERT OR UPDATE OF order_id, version_number, quote_type, previous_quote_id, revision_reason
ON public.quotes
FOR EACH ROW
EXECUTE FUNCTION public.guard_quote_revision_chain();

COMMIT;


BEGIN;

-- Her satır, bir halının bir kalite kontrol denemesini temsil eder.
-- Yeniden işleme sonrası yeni kontrol için yeni satır eklenir.
CREATE TABLE public.quality_control_records (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_item_id BIGINT NOT NULL,
    checked_by BIGINT NOT NULL,

    overall_result VARCHAR(20) NOT NULL,
    stain_result VARCHAR(20) NOT NULL DEFAULT 'not_applicable',
    odor_result VARCHAR(20) NOT NULL,
    moisture_result VARCHAR(20) NOT NULL,
    physical_condition_result VARCHAR(20) NOT NULL,
    fringe_result VARCHAR(20) NOT NULL DEFAULT 'not_applicable',
    extra_services_verified BOOLEAN NOT NULL DEFAULT FALSE,

    notes TEXT,
    rework_reason TEXT,
    checked_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT quality_control_records_order_item_fk
        FOREIGN KEY (order_item_id)
        REFERENCES public.order_items (id)
        ON DELETE RESTRICT,

    CONSTRAINT quality_control_records_checker_fk
        FOREIGN KEY (checked_by)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CONSTRAINT quality_control_records_overall_result_check
        CHECK (overall_result IN ('passed', 'rework_required', 'failed')),

    CONSTRAINT quality_control_records_stain_result_check
        CHECK (
            stain_result IN (
                'not_applicable',
                'removed',
                'reduced',
                'unchanged'
            )
        ),

    CONSTRAINT quality_control_records_odor_result_check
        CHECK (odor_result IN ('acceptable', 'unacceptable')),

    CONSTRAINT quality_control_records_moisture_result_check
        CHECK (moisture_result IN ('dry', 'damp')),

    CONSTRAINT quality_control_records_condition_result_check
        CHECK (
            physical_condition_result IN (
                'unchanged',
                'new_damage',
                'needs_review'
            )
        ),

    CONSTRAINT quality_control_records_fringe_result_check
        CHECK (
            fringe_result IN (
                'not_applicable',
                'acceptable',
                'needs_repair'
            )
        ),

    CONSTRAINT quality_control_records_rework_reason_check
        CHECK (
            overall_result <> 'rework_required'
            OR (
                rework_reason IS NOT NULL
                AND CHAR_LENGTH(TRIM(rework_reason)) > 0
            )
        ),

    CONSTRAINT quality_control_records_notes_check
        CHECK (notes IS NULL OR CHAR_LENGTH(TRIM(notes)) > 0)
);

CREATE INDEX quality_control_records_item_history_idx
    ON public.quality_control_records (order_item_id, checked_at DESC, id);

CREATE INDEX quality_control_records_checker_idx
    ON public.quality_control_records (checked_by, checked_at DESC);

-- Kalite kontrol geçmişi güncellenmez veya silinmez; yeni kontrol satırı eklenir.
CREATE OR REPLACE FUNCTION public.protect_quality_control_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'Kalite kontrol geçmişi değiştirilemez veya silinemez; yeni kontrol kaydı ekleyin.';
END;
$$;

CREATE TRIGGER quality_control_records_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE
ON public.quality_control_records
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_quality_control_history();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'quality_control_records') AS tablo_sayisi,
    (SELECT COUNT(*)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND event_object_table = 'quality_control_records'
       AND trigger_name = 'quality_control_records_immutable') AS tetikleyici_sayisi;

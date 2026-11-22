BEGIN;

CREATE TABLE IF NOT EXISTS public.customer_complaints (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    vendor_id BIGINT NOT NULL,
    category VARCHAR(30) NOT NULL,
    description TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'open',
    resolution TEXT,
    resolved_by BIGINT,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT customer_complaints_order_customer_fk
        FOREIGN KEY (order_id, customer_id)
        REFERENCES public.orders (id, customer_id)
        ON DELETE RESTRICT,

    CONSTRAINT customer_complaints_order_vendor_fk
        FOREIGN KEY (order_id, vendor_id)
        REFERENCES public.orders (id, vendor_id)
        ON DELETE RESTRICT,

    CONSTRAINT customer_complaints_resolved_by_fk
        FOREIGN KEY (resolved_by)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CONSTRAINT customer_complaints_category_check
        CHECK (
            category IN (
                'cleaning_quality',
                'carpet_damage',
                'missing_item',
                'late_delivery',
                'pricing',
                'staff_behavior',
                'other'
            )
        ),

    CONSTRAINT customer_complaints_status_check
        CHECK (status IN ('open', 'under_review', 'resolved', 'rejected')),

    CONSTRAINT customer_complaints_description_check
        CHECK (CHAR_LENGTH(TRIM(description)) > 0),

    CONSTRAINT customer_complaints_resolution_check
        CHECK (
            resolution IS NULL
            OR CHAR_LENGTH(TRIM(resolution)) > 0
        ),

    CONSTRAINT customer_complaints_resolution_required_check
        CHECK (
            status NOT IN ('resolved', 'rejected')
            OR resolution IS NOT NULL
        ),

    CONSTRAINT customer_complaints_resolution_metadata_check
        CHECK (
            (
                status IN ('resolved', 'rejected')
                AND resolved_by IS NOT NULL
                AND resolved_at IS NOT NULL
            )
            OR (
                status IN ('open', 'under_review')
                AND resolved_by IS NULL
                AND resolved_at IS NULL
            )
        )
);

CREATE INDEX IF NOT EXISTS customer_complaints_order_idx
    ON public.customer_complaints (order_id, created_at DESC);

CREATE INDEX IF NOT EXISTS customer_complaints_vendor_status_idx
    ON public.customer_complaints (vendor_id, status, created_at DESC);

CREATE INDEX IF NOT EXISTS customer_complaints_customer_idx
    ON public.customer_complaints (customer_id, created_at DESC);

CREATE OR REPLACE FUNCTION public.guard_customer_complaint()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Şikâyet kaydı silinemez.';
    END IF;

    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'open'
           OR NEW.resolved_by IS NOT NULL
           OR NEW.resolved_at IS NOT NULL THEN
            RAISE EXCEPTION 'Yeni şikâyet open durumunda oluşturulmalıdır.';
        END IF;

        NEW.created_at := clock_timestamp();
        NEW.updated_at := NEW.created_at;
        RETURN NEW;
    END IF;

    IF (NEW.order_id, NEW.customer_id, NEW.vendor_id, NEW.category, NEW.description, NEW.created_at)
       IS DISTINCT FROM
       (OLD.order_id, OLD.customer_id, OLD.vendor_id, OLD.category, OLD.description, OLD.created_at) THEN
        RAISE EXCEPTION 'Şikâyetin siparişi ve ilk açıklaması değiştirilemez.';
    END IF;

    IF OLD.status IN ('resolved', 'rejected')
       AND (to_jsonb(NEW) - 'updated_at')
           IS DISTINCT FROM (to_jsonb(OLD) - 'updated_at') THEN
        RAISE EXCEPTION 'Sonuçlandırılmış şikâyet değiştirilemez.';
    END IF;

    IF NEW.status IS DISTINCT FROM OLD.status
       AND NOT (
           (OLD.status = 'open' AND NEW.status IN ('under_review', 'resolved', 'rejected'))
           OR (OLD.status = 'under_review' AND NEW.status IN ('resolved', 'rejected'))
       ) THEN
        RAISE EXCEPTION 'Geçersiz şikâyet durum geçişi.';
    END IF;

    IF NEW.status IN ('resolved', 'rejected')
       AND OLD.status NOT IN ('resolved', 'rejected') THEN
        IF NEW.resolved_by IS NULL THEN
            RAISE EXCEPTION 'Şikâyeti sonuçlandıran kullanıcı belirtilmelidir.';
        END IF;
        NEW.resolved_at := clock_timestamp();
    ELSE
        NEW.resolved_by := OLD.resolved_by;
        NEW.resolved_at := OLD.resolved_at;
    END IF;

    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS customer_complaints_guard
    ON public.customer_complaints;

CREATE TRIGGER customer_complaints_guard
BEFORE INSERT OR UPDATE OR DELETE
ON public.customer_complaints
FOR EACH ROW
EXECUTE FUNCTION public.guard_customer_complaint();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'customer_complaints') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name = 'customer_complaints_guard') AS tetikleyici_sayisi;

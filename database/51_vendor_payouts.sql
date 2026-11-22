BEGIN;

CREATE TABLE IF NOT EXISTS public.vendor_payouts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    vendor_id BIGINT NOT NULL,
    provider VARCHAR(50) NOT NULL,
    provider_payout_id VARCHAR(255),
    idempotency_key UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    amount NUMERIC(20, 2) NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'TRY',
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    requested_by BIGINT NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    paid_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ,
    failure_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT vendor_payouts_vendor_fk
        FOREIGN KEY (vendor_id)
        REFERENCES public.vendors (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_payouts_requested_by_fk
        FOREIGN KEY (requested_by)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_payouts_provider_check
        CHECK (provider ~ '^[a-z][a-z0-9_]*$'),

    CONSTRAINT vendor_payouts_provider_id_check
        CHECK (
            provider_payout_id IS NULL
            OR CHAR_LENGTH(TRIM(provider_payout_id)) > 0
        ),

    CONSTRAINT vendor_payouts_amount_check
        CHECK (amount > 0 AND amount <> 'NaN'::NUMERIC),

    CONSTRAINT vendor_payouts_currency_check
        CHECK (currency = 'TRY'),

    CONSTRAINT vendor_payouts_status_check
        CHECK (
            status IN (
                'pending',
                'processing',
                'succeeded',
                'failed',
                'cancelled'
            )
        ),

    CONSTRAINT vendor_payouts_success_fields_check
        CHECK (
            (status = 'succeeded'
                AND provider_payout_id IS NOT NULL
                AND paid_at IS NOT NULL
                AND verified_at IS NOT NULL)
            OR
            (status <> 'succeeded'
                AND paid_at IS NULL
                AND verified_at IS NULL)
        ),

    CONSTRAINT vendor_payouts_failure_reason_check
        CHECK (
            status <> 'failed'
            OR (
                failure_reason IS NOT NULL
                AND CHAR_LENGTH(TRIM(failure_reason)) > 0
            )
        ),

    CONSTRAINT vendor_payouts_idempotency_unique
        UNIQUE (idempotency_key)
);

CREATE UNIQUE INDEX IF NOT EXISTS vendor_payouts_provider_id_unique
    ON public.vendor_payouts (provider, provider_payout_id)
    WHERE provider_payout_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS vendor_payouts_vendor_created_idx
    ON public.vendor_payouts (vendor_id, created_at DESC);

CREATE INDEX IF NOT EXISTS vendor_payouts_status_created_idx
    ON public.vendor_payouts (status, created_at DESC);

CREATE OR REPLACE FUNCTION public.guard_vendor_payout()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Firma ödeme geçmişi silinemez.';
    END IF;

    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'pending'
           OR NEW.provider_payout_id IS NOT NULL
           OR NEW.paid_at IS NOT NULL
           OR NEW.verified_at IS NOT NULL THEN
            RAISE EXCEPTION 'Yeni firma ödemesi pending durumunda oluşturulmalıdır.';
        END IF;

        NEW.requested_at := clock_timestamp();
        NEW.created_at := NEW.requested_at;
        NEW.updated_at := NEW.requested_at;
        RETURN NEW;
    END IF;

    IF (NEW.vendor_id, NEW.provider, NEW.idempotency_key, NEW.amount,
        NEW.currency, NEW.requested_by, NEW.requested_at, NEW.created_at)
       IS DISTINCT FROM
       (OLD.vendor_id, OLD.provider, OLD.idempotency_key, OLD.amount,
        OLD.currency, OLD.requested_by, OLD.requested_at, OLD.created_at) THEN
        RAISE EXCEPTION 'Ödeme talebinin firması, tutarı veya kimliği değiştirilemez.';
    END IF;

    IF OLD.provider_payout_id IS NOT NULL
       AND NEW.provider_payout_id IS DISTINCT FROM OLD.provider_payout_id THEN
        RAISE EXCEPTION 'Sağlayıcı ödeme kimliği değiştirilemez.';
    END IF;

    IF OLD.status IN ('succeeded', 'failed', 'cancelled')
       AND (to_jsonb(NEW) - 'updated_at')
           IS DISTINCT FROM (to_jsonb(OLD) - 'updated_at') THEN
        RAISE EXCEPTION 'Sonuçlanmış firma ödemesi değiştirilemez.';
    END IF;

    IF NEW.status IS DISTINCT FROM OLD.status
       AND NOT (
           (OLD.status = 'pending'
               AND NEW.status IN ('processing', 'failed', 'cancelled'))
           OR (OLD.status = 'processing'
               AND NEW.status IN ('succeeded', 'failed'))
       ) THEN
        RAISE EXCEPTION 'Geçersiz firma ödeme durumu geçişi.';
    END IF;

    IF NEW.status = 'succeeded' AND OLD.status <> 'succeeded' THEN
        IF NEW.provider_payout_id IS NULL THEN
            RAISE EXCEPTION 'Başarılı ödeme için sağlayıcı referansı gereklidir.';
        END IF;
        NEW.paid_at := clock_timestamp();
        NEW.verified_at := clock_timestamp();
    ELSE
        NEW.paid_at := OLD.paid_at;
        NEW.verified_at := OLD.verified_at;
    END IF;

    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS vendor_payouts_guard
    ON public.vendor_payouts;

CREATE TRIGGER vendor_payouts_guard
BEFORE INSERT OR UPDATE OR DELETE
ON public.vendor_payouts
FOR EACH ROW
EXECUTE FUNCTION public.guard_vendor_payout();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'vendor_payouts') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name = 'vendor_payouts_guard') AS tetikleyici_sayisi;

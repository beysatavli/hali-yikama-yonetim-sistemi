BEGIN;

CREATE TABLE refunds (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payment_id BIGINT NOT NULL,
    requested_by BIGINT NOT NULL,

    amount NUMERIC(20, 2) NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'TRY',
    reason TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',

    provider VARCHAR(50) NOT NULL,
    provider_refund_id VARCHAR(255),
    idempotency_key UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,

    refunded_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ,
    failure_reason TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (payment_id)
        REFERENCES payments (id) ON DELETE RESTRICT,
    FOREIGN KEY (requested_by)
        REFERENCES users (id) ON DELETE RESTRICT,

    UNIQUE (provider, provider_refund_id),

    CHECK (amount > 0 AND amount <> 'NaN'::NUMERIC),
    CHECK (currency = 'TRY'),
    CHECK (CHAR_LENGTH(TRIM(reason)) > 0),
    CHECK (status IN ('pending', 'processing', 'succeeded', 'failed', 'cancelled')),
    CHECK (
        provider_refund_id IS NULL
        OR CHAR_LENGTH(TRIM(provider_refund_id)) > 0
    ),
    CHECK (
        (status = 'succeeded' AND provider_refund_id IS NOT NULL
            AND refunded_at IS NOT NULL AND verified_at IS NOT NULL)
        OR (status <> 'succeeded' AND refunded_at IS NULL AND verified_at IS NULL)
    ),
    CHECK (
        status <> 'failed'
        OR (failure_reason IS NOT NULL AND CHAR_LENGTH(TRIM(failure_reason)) > 0)
    )
);

CREATE INDEX refunds_payment_idx ON refunds (payment_id);
CREATE INDEX refunds_requested_by_idx ON refunds (requested_by);
CREATE INDEX refunds_status_idx ON refunds (status);

CREATE FUNCTION guard_refund_record()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    original_payment public.payments%ROWTYPE;
    reserved_amount NUMERIC;
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'İade geçmişi silinemez.';
    END IF;

    IF TG_OP = 'UPDATE' THEN
        IF (NEW.payment_id, NEW.requested_by, NEW.amount, NEW.currency,
            NEW.provider, NEW.idempotency_key, NEW.reason, NEW.created_at)
           IS DISTINCT FROM
           (OLD.payment_id, OLD.requested_by, OLD.amount, OLD.currency,
            OLD.provider, OLD.idempotency_key, OLD.reason, OLD.created_at) THEN
            RAISE EXCEPTION 'İadenin ödemesi, tutarı veya talep bilgileri değiştirilemez.';
        END IF;

        IF OLD.provider_refund_id IS NOT NULL
           AND NEW.provider_refund_id IS DISTINCT FROM OLD.provider_refund_id THEN
            RAISE EXCEPTION 'Sağlayıcı iade kimliği değiştirilemez.';
        END IF;

        IF OLD.status IN ('succeeded', 'failed', 'cancelled')
           AND (to_jsonb(NEW) - 'updated_at')
               IS DISTINCT FROM (to_jsonb(OLD) - 'updated_at') THEN
            RAISE EXCEPTION 'Sonuçlanmış iade değiştirilemez; gerekiyorsa yeni deneme oluşturun.';
        END IF;
    END IF;

    -- Aynı ödemeye ait eşzamanlı iadeleri sıraya alır.
    SELECT * INTO original_payment FROM public.payments
    WHERE id = NEW.payment_id FOR UPDATE;

    IF NOT FOUND OR original_payment.status <> 'succeeded' THEN
        RAISE EXCEPTION 'Yalnızca başarılı bir ödeme için iade oluşturulabilir.';
    END IF;

    IF NEW.amount IS NULL OR NEW.amount <= 0 OR NEW.amount = 'NaN'::NUMERIC THEN
        RAISE EXCEPTION 'İade tutarı sıfırdan büyük olmalıdır.';
    END IF;

    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'pending' THEN
            RAISE EXCEPTION 'İade denemesi pending durumunda oluşturulmalıdır.';
        END IF;
        NEW.currency := original_payment.currency;
        NEW.provider := original_payment.provider;
    END IF;

    -- Bekleyen ve işlenen iadeler de kullanılabilir bakiyeden düşer.
    IF NEW.status IN ('pending', 'processing', 'succeeded') THEN
        SELECT COALESCE(SUM(amount), 0) INTO reserved_amount
        FROM public.refunds
        WHERE payment_id = NEW.payment_id
          AND status IN ('pending', 'processing', 'succeeded')
          AND id <> NEW.id;

        IF reserved_amount + NEW.amount > original_payment.amount THEN
            RAISE EXCEPTION 'Toplam iade ve bekleyen talepler ödeme tutarını aşamaz.';
        END IF;
    END IF;

    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER refunds_guard_trigger
BEFORE INSERT OR UPDATE OR DELETE ON refunds
FOR EACH ROW EXECUTE FUNCTION guard_refund_record();

COMMIT;

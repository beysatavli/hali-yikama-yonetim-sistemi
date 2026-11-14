BEGIN;

CREATE TABLE payments (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    quote_decision_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,

    provider VARCHAR(50) NOT NULL,
    provider_payment_id VARCHAR(255),
    idempotency_key UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,

    amount NUMERIC(20, 2) NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'TRY',
    status VARCHAR(20) NOT NULL DEFAULT 'pending',

    paid_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ,
    failure_reason TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (quote_decision_id)
        REFERENCES quote_decisions (id) ON DELETE RESTRICT,
    FOREIGN KEY (order_id)
        REFERENCES orders (id) ON DELETE RESTRICT,

    UNIQUE (provider, provider_payment_id),

    CHECK (provider ~ '^[a-z][a-z0-9_]*$'),
    CHECK (
        provider_payment_id IS NULL
        OR CHAR_LENGTH(TRIM(provider_payment_id)) > 0
    ),
    CHECK (amount >= 0 AND amount <> 'NaN'::NUMERIC),
    CHECK (currency = 'TRY'),
    CHECK (status IN ('pending', 'processing', 'succeeded', 'failed', 'cancelled')),
    CHECK (
        (status = 'succeeded' AND provider_payment_id IS NOT NULL
            AND paid_at IS NOT NULL AND verified_at IS NOT NULL)
        OR (status <> 'succeeded' AND paid_at IS NULL AND verified_at IS NULL)
    ),
    CHECK (
        status <> 'failed'
        OR (failure_reason IS NOT NULL AND CHAR_LENGTH(TRIM(failure_reason)) > 0)
    )
);

-- Aynı sipariş için iki başarılı ödeme kaydı tutulamaz.
CREATE UNIQUE INDEX payments_one_success_per_order
    ON payments (order_id) WHERE status = 'succeeded';

CREATE INDEX payments_decision_idx ON payments (quote_decision_id);
CREATE INDEX payments_order_status_idx ON payments (order_id, status);

CREATE FUNCTION guard_payment_record()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    approval public.quote_decisions%ROWTYPE;
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Ödeme geçmişi silinemez.';
    END IF;

    IF TG_OP = 'INSERT' THEN
        SELECT * INTO approval FROM public.quote_decisions
        WHERE id = NEW.quote_decision_id FOR UPDATE;

        IF NOT FOUND OR approval.decision <> 'accepted' THEN
            RAISE EXCEPTION 'Ödeme için kabul edilmiş kesin teklif gereklidir.';
        END IF;

        IF NEW.order_id <> approval.order_id THEN
            RAISE EXCEPTION 'Ödeme ve kabul kararı aynı siparişe ait olmalıdır.';
        END IF;

        IF NEW.status <> 'pending' THEN
            RAISE EXCEPTION 'Ödeme denemesi pending durumunda oluşturulmalıdır.';
        END IF;

        IF EXISTS (
            SELECT 1 FROM public.payments
            WHERE order_id = NEW.order_id AND status = 'succeeded'
        ) THEN
            RAISE EXCEPTION 'Bu siparişin başarılı ödemesi zaten var.';
        END IF;

        NEW.amount := approval.total_amount;
        NEW.currency := approval.currency;
    ELSE
        IF (NEW.quote_decision_id, NEW.order_id, NEW.provider,
            NEW.idempotency_key, NEW.amount, NEW.currency, NEW.created_at)
           IS DISTINCT FROM
           (OLD.quote_decision_id, OLD.order_id, OLD.provider,
            OLD.idempotency_key, OLD.amount, OLD.currency, OLD.created_at) THEN
            RAISE EXCEPTION 'Ödemenin siparişi, tutarı veya işlem kimliği değiştirilemez.';
        END IF;

        IF OLD.provider_payment_id IS NOT NULL
           AND NEW.provider_payment_id IS DISTINCT FROM OLD.provider_payment_id THEN
            RAISE EXCEPTION 'Sağlayıcı ödeme kimliği değiştirilemez.';
        END IF;

        IF OLD.status = 'succeeded'
           AND (to_jsonb(NEW) - 'updated_at')
               IS DISTINCT FROM (to_jsonb(OLD) - 'updated_at') THEN
            RAISE EXCEPTION 'Başarılı ödeme kaydı değiştirilemez; iadeyi ayrı kaydedin.';
        END IF;
    END IF;

    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER payments_guard_trigger
BEFORE INSERT OR UPDATE OR DELETE ON payments
FOR EACH ROW EXECUTE FUNCTION guard_payment_record();

COMMIT;

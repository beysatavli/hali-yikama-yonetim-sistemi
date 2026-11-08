BEGIN;

CREATE TABLE payment_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payment_id BIGINT NOT NULL,
    provider VARCHAR(50) NOT NULL,
    provider_event_id VARCHAR(255) NOT NULL,
    event_type VARCHAR(100) NOT NULL,

    -- Backend tarafından hassas bilgilerden arındırılmış bildirim içeriği.
    payload JSONB NOT NULL DEFAULT '{}'::JSONB,
    signature_verified BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(20) NOT NULL DEFAULT 'received',
    processing_error TEXT,

    received_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    verified_at TIMESTAMPTZ,
    handled_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (payment_id)
        REFERENCES payments (id) ON DELETE RESTRICT,

    UNIQUE (provider, provider_event_id),

    CHECK (CHAR_LENGTH(TRIM(provider_event_id)) > 0),
    CHECK (CHAR_LENGTH(TRIM(event_type)) > 0),
    CHECK (jsonb_typeof(payload) = 'object'),

    CHECK (
        (signature_verified = TRUE AND verified_at IS NOT NULL)
        OR (signature_verified = FALSE AND verified_at IS NULL)
    ),

    CHECK (
        (status = 'received' AND handled_at IS NULL AND processing_error IS NULL)
        OR (
            status = 'processed' AND signature_verified = TRUE
            AND handled_at IS NOT NULL AND processing_error IS NULL
        )
        OR (
            status = 'failed' AND signature_verified = TRUE
            AND handled_at IS NOT NULL AND processing_error IS NOT NULL
            AND CHAR_LENGTH(TRIM(processing_error)) > 0
        )
        OR (
            status = 'rejected' AND signature_verified = FALSE
            AND handled_at IS NOT NULL AND processing_error IS NOT NULL
            AND CHAR_LENGTH(TRIM(processing_error)) > 0
        )
    )
);

CREATE INDEX payment_events_payment_idx ON payment_events (payment_id);
CREATE INDEX payment_events_status_idx ON payment_events (status);

CREATE FUNCTION guard_payment_event()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Ödeme bildirimi kaydı silinemez.';
    END IF;

    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'received' OR NEW.signature_verified THEN
            RAISE EXCEPTION 'Bildirim önce doğrulanmamış received durumunda kaydedilmelidir.';
        END IF;

        SELECT provider INTO NEW.provider FROM public.payments
        WHERE id = NEW.payment_id;
        IF NOT FOUND THEN RAISE EXCEPTION 'Ödeme kaydı bulunamadı.'; END IF;

        NEW.received_at := clock_timestamp();
        NEW.verified_at := NULL;
        NEW.handled_at := NULL;
    ELSE
        IF (NEW.payment_id, NEW.provider, NEW.provider_event_id,
            NEW.event_type, NEW.payload, NEW.received_at)
           IS DISTINCT FROM
           (OLD.payment_id, OLD.provider, OLD.provider_event_id,
            OLD.event_type, OLD.payload, OLD.received_at) THEN
            RAISE EXCEPTION 'Bildirimin kimliği veya özgün içeriği değiştirilemez.';
        END IF;

        IF OLD.status IN ('processed', 'rejected')
           AND (to_jsonb(NEW) - 'updated_at')
               IS DISTINCT FROM (to_jsonb(OLD) - 'updated_at') THEN
            RAISE EXCEPTION 'Tamamlanmış veya reddedilmiş bildirim değiştirilemez.';
        END IF;

        IF OLD.signature_verified AND NOT NEW.signature_verified THEN
            RAISE EXCEPTION 'Doğrulanmış bildirim doğrulanmamış duruma döndürülemez.';
        END IF;

        IF NOT OLD.signature_verified AND NEW.signature_verified THEN
            NEW.verified_at := clock_timestamp();
        ELSE
            NEW.verified_at := OLD.verified_at;
        END IF;

        IF OLD.status NOT IN ('processed', 'rejected') THEN
            IF NEW.status = 'received' THEN
                NEW.handled_at := NULL;
            ELSE
                NEW.handled_at := clock_timestamp();
            END IF;
        END IF;
    END IF;

    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER payment_events_guard_trigger
BEFORE INSERT OR UPDATE OR DELETE ON payment_events
FOR EACH ROW EXECUTE FUNCTION guard_payment_event();

COMMIT;

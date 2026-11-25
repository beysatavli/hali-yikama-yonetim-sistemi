BEGIN;

CREATE TABLE IF NOT EXISTS public.payment_status_history (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payment_id BIGINT NOT NULL,
    old_status VARCHAR(20),
    new_status VARCHAR(20) NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT payment_status_history_payment_fk
        FOREIGN KEY (payment_id)
        REFERENCES public.payments (id)
        ON DELETE RESTRICT,

    CONSTRAINT payment_status_history_old_check
        CHECK (
            old_status IS NULL
            OR old_status IN (
                'pending',
                'processing',
                'succeeded',
                'failed',
                'cancelled'
            )
        ),

    CONSTRAINT payment_status_history_new_check
        CHECK (
            new_status IN (
                'pending',
                'processing',
                'succeeded',
                'failed',
                'cancelled'
            )
        ),

    CONSTRAINT payment_status_history_initial_check
        CHECK (old_status IS NOT NULL OR new_status = 'pending'),

    CONSTRAINT payment_status_history_change_check
        CHECK (old_status IS NULL OR old_status <> new_status)
);

CREATE INDEX IF NOT EXISTS payment_status_history_payment_idx
    ON public.payment_status_history (payment_id, changed_at, id);

CREATE OR REPLACE FUNCTION public.log_payment_status()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO public.payment_status_history
            (payment_id, old_status, new_status)
        VALUES
            (NEW.id, NULL, NEW.status);
    ELSIF NEW.status IS DISTINCT FROM OLD.status THEN
        INSERT INTO public.payment_status_history
            (payment_id, old_status, new_status)
        VALUES
            (NEW.id, OLD.status, NEW.status);
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.protect_payment_status_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Ödeme durum geçmişi değiştirilemez veya silinemez.';
END;
$$;

DROP TRIGGER IF EXISTS payments_status_history_log
    ON public.payments;

CREATE TRIGGER payments_status_history_log
AFTER INSERT OR UPDATE OF status
ON public.payments
FOR EACH ROW
EXECUTE FUNCTION public.log_payment_status();

DROP TRIGGER IF EXISTS payment_status_history_immutable
    ON public.payment_status_history;

CREATE TRIGGER payment_status_history_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE
ON public.payment_status_history
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_payment_status_history();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'payment_status_history') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name IN (
           'payments_status_history_log',
           'payment_status_history_immutable'
       )) AS tetikleyici_sayisi;

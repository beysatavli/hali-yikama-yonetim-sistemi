BEGIN;

CREATE TABLE IF NOT EXISTS public.vendor_payout_status_history (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payout_id BIGINT NOT NULL,
    old_status VARCHAR(20),
    new_status VARCHAR(20) NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT vendor_payout_status_history_payout_fk
        FOREIGN KEY (payout_id)
        REFERENCES public.vendor_payouts (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_payout_status_history_old_check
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

    CONSTRAINT vendor_payout_status_history_new_check
        CHECK (
            new_status IN (
                'pending',
                'processing',
                'succeeded',
                'failed',
                'cancelled'
            )
        ),

    CONSTRAINT vendor_payout_status_history_initial_check
        CHECK (old_status IS NOT NULL OR new_status = 'pending'),

    CONSTRAINT vendor_payout_status_history_change_check
        CHECK (old_status IS NULL OR old_status <> new_status)
);

CREATE INDEX IF NOT EXISTS vendor_payout_status_history_payout_idx
    ON public.vendor_payout_status_history (payout_id, changed_at, id);

CREATE OR REPLACE FUNCTION public.log_vendor_payout_status()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO public.vendor_payout_status_history
            (payout_id, old_status, new_status)
        VALUES
            (NEW.id, NULL, NEW.status);
    ELSIF NEW.status IS DISTINCT FROM OLD.status THEN
        INSERT INTO public.vendor_payout_status_history
            (payout_id, old_status, new_status)
        VALUES
            (NEW.id, OLD.status, NEW.status);
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.protect_vendor_payout_status_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Firma ödeme durum geçmişi değiştirilemez veya silinemez.';
END;
$$;

DROP TRIGGER IF EXISTS vendor_payouts_status_history_log
    ON public.vendor_payouts;

CREATE TRIGGER vendor_payouts_status_history_log
AFTER INSERT OR UPDATE OF status
ON public.vendor_payouts
FOR EACH ROW
EXECUTE FUNCTION public.log_vendor_payout_status();

DROP TRIGGER IF EXISTS vendor_payout_status_history_immutable
    ON public.vendor_payout_status_history;

CREATE TRIGGER vendor_payout_status_history_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE
ON public.vendor_payout_status_history
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_vendor_payout_status_history();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'vendor_payout_status_history') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name IN (
           'vendor_payouts_status_history_log',
           'vendor_payout_status_history_immutable'
       )) AS tetikleyici_sayisi;

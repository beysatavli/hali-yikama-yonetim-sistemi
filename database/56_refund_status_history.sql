BEGIN;

CREATE TABLE IF NOT EXISTS public.refund_status_history (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    refund_id BIGINT NOT NULL,
    old_status VARCHAR(20),
    new_status VARCHAR(20) NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT refund_status_history_refund_fk
        FOREIGN KEY (refund_id)
        REFERENCES public.refunds (id)
        ON DELETE RESTRICT,

    CONSTRAINT refund_status_history_old_check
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

    CONSTRAINT refund_status_history_new_check
        CHECK (
            new_status IN (
                'pending',
                'processing',
                'succeeded',
                'failed',
                'cancelled'
            )
        ),

    CONSTRAINT refund_status_history_initial_check
        CHECK (old_status IS NOT NULL OR new_status = 'pending'),

    CONSTRAINT refund_status_history_change_check
        CHECK (old_status IS NULL OR old_status <> new_status)
);

CREATE INDEX IF NOT EXISTS refund_status_history_refund_idx
    ON public.refund_status_history (refund_id, changed_at, id);

CREATE OR REPLACE FUNCTION public.log_refund_status()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO public.refund_status_history
            (refund_id, old_status, new_status)
        VALUES
            (NEW.id, NULL, NEW.status);
    ELSIF NEW.status IS DISTINCT FROM OLD.status THEN
        INSERT INTO public.refund_status_history
            (refund_id, old_status, new_status)
        VALUES
            (NEW.id, OLD.status, NEW.status);
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.protect_refund_status_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'İade durum geçmişi değiştirilemez veya silinemez.';
END;
$$;

DROP TRIGGER IF EXISTS refunds_status_history_log
    ON public.refunds;

CREATE TRIGGER refunds_status_history_log
AFTER INSERT OR UPDATE OF status
ON public.refunds
FOR EACH ROW
EXECUTE FUNCTION public.log_refund_status();

DROP TRIGGER IF EXISTS refund_status_history_immutable
    ON public.refund_status_history;

CREATE TRIGGER refund_status_history_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE
ON public.refund_status_history
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_refund_status_history();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'refund_status_history') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name IN (
           'refunds_status_history_log',
           'refund_status_history_immutable'
       )) AS tetikleyici_sayisi;

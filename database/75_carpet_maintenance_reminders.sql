BEGIN;

-- Her halı için sonraki bakım/yıkama hatırlatma zamanını saklar.
-- Gönderilen bildirim user_notifications tablosuna bağlanabilir.
CREATE TABLE IF NOT EXISTS public.carpet_maintenance_reminders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    carpet_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    interval_months INTEGER NOT NULL,
    next_reminder_at TIMESTAMPTZ NOT NULL,
    last_notification_id BIGINT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT carpet_maintenance_reminders_carpet_customer_fk
        FOREIGN KEY (carpet_id, customer_id)
        REFERENCES public.carpets (id, customer_id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_maintenance_reminders_notification_fk
        FOREIGN KEY (last_notification_id)
        REFERENCES public.user_notifications (id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_maintenance_reminders_interval_check
        CHECK (interval_months BETWEEN 1 AND 60),

    CONSTRAINT carpet_maintenance_reminders_carpet_unique
        UNIQUE (carpet_id)
);

CREATE INDEX IF NOT EXISTS carpet_maintenance_reminders_due_idx
    ON public.carpet_maintenance_reminders (next_reminder_at)
    WHERE is_active IS TRUE;

-- Hatırlatma planı güncellendiğinde zaman damgasını yeniler.
CREATE OR REPLACE FUNCTION public.set_carpet_maintenance_reminder_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS carpet_maintenance_reminders_updated_at
    ON public.carpet_maintenance_reminders;

CREATE TRIGGER carpet_maintenance_reminders_updated_at
BEFORE UPDATE ON public.carpet_maintenance_reminders
FOR EACH ROW
EXECUTE FUNCTION public.set_carpet_maintenance_reminder_updated_at();

COMMIT;

-- Beklenen sonuç: 1 tablo ve 1 tetikleyici.
SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'carpet_maintenance_reminders') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name = 'carpet_maintenance_reminders_updated_at')
       AS tetikleyici_sayisi;

BEGIN;

CREATE TABLE IF NOT EXISTS public.user_notifications (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL,
    order_id BIGINT,
    notification_type VARCHAR(30) NOT NULL,
    title VARCHAR(160) NOT NULL,
    message TEXT NOT NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    read_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT user_notifications_user_fk
        FOREIGN KEY (user_id)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CONSTRAINT user_notifications_order_fk
        FOREIGN KEY (order_id)
        REFERENCES public.orders (id)
        ON DELETE RESTRICT,

    CONSTRAINT user_notifications_type_check
        CHECK (
            notification_type IN (
                'order_status',
                'appointment',
                'quote',
                'payment',
                'refund',
                'complaint',
                'review',
                'system'
            )
        ),

    CONSTRAINT user_notifications_title_check
        CHECK (CHAR_LENGTH(TRIM(title)) > 0),

    CONSTRAINT user_notifications_message_check
        CHECK (CHAR_LENGTH(TRIM(message)) > 0),

    CONSTRAINT user_notifications_read_check
        CHECK (
            (is_read = FALSE AND read_at IS NULL)
            OR (is_read = TRUE AND read_at IS NOT NULL)
        )
);

CREATE INDEX IF NOT EXISTS user_notifications_user_created_idx
    ON public.user_notifications (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS user_notifications_unread_idx
    ON public.user_notifications (user_id, created_at DESC)
    WHERE is_read = FALSE;

CREATE OR REPLACE FUNCTION public.guard_user_notification()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Bildirim kaydı silinemez.';
    END IF;

    IF TG_OP = 'INSERT' THEN
        IF NEW.is_read OR NEW.read_at IS NOT NULL THEN
            RAISE EXCEPTION 'Yeni bildirim okunmamış olarak oluşturulmalıdır.';
        END IF;

        NEW.created_at := clock_timestamp();
        RETURN NEW;
    END IF;

    IF (NEW.user_id, NEW.order_id, NEW.notification_type,
        NEW.title, NEW.message, NEW.created_at)
       IS DISTINCT FROM
       (OLD.user_id, OLD.order_id, OLD.notification_type,
        OLD.title, OLD.message, OLD.created_at) THEN
        RAISE EXCEPTION 'Bildirimin içeriği veya alıcısı değiştirilemez.';
    END IF;

    IF OLD.is_read THEN
        RAISE EXCEPTION 'Okunmuş bildirim değiştirilemez.';
    END IF;

    IF NEW.is_read THEN
        NEW.read_at := clock_timestamp();
    ELSE
        NEW.read_at := NULL;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS user_notifications_guard
    ON public.user_notifications;

CREATE TRIGGER user_notifications_guard
BEFORE INSERT OR UPDATE OR DELETE
ON public.user_notifications
FOR EACH ROW
EXECUTE FUNCTION public.guard_user_notification();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'user_notifications') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name = 'user_notifications_guard') AS tetikleyici_sayisi;

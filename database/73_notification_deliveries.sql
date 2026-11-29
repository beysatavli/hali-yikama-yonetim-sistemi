BEGIN;

-- E-posta, SMS ve push sağlayıcısı için her gönderim denemesini kaydeder.
-- Backend, bildirim ve kanal başına teslimat kuyruğunu notification_deliveries tablosunda tutar.
-- Yeniden deneme için aynı bildirime yeni bir attempt_number ile satır eklenir.
CREATE TABLE public.notification_delivery_attempts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_notification_id BIGINT NOT NULL,
    template_id BIGINT,
    channel VARCHAR(20) NOT NULL,
    provider VARCHAR(60) NOT NULL,
    attempt_number INTEGER NOT NULL DEFAULT 1,
    idempotency_key UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    provider_message_id VARCHAR(255),
    status VARCHAR(20) NOT NULL DEFAULT 'queued',
    failure_reason TEXT,
    attempted_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    sent_at TIMESTAMPTZ,
    delivered_at TIMESTAMPTZ,
    failed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT notification_delivery_attempts_notification_fk
        FOREIGN KEY (user_notification_id)
        REFERENCES public.user_notifications (id)
        ON DELETE RESTRICT,

    CONSTRAINT notification_delivery_attempts_template_fk
        FOREIGN KEY (template_id)
        REFERENCES public.notification_templates (id)
        ON DELETE RESTRICT,

    CONSTRAINT notification_delivery_attempts_channel_check
        CHECK (channel IN ('email', 'sms', 'push')),

    CONSTRAINT notification_delivery_attempts_provider_check
        CHECK (provider ~ '^[a-z][a-z0-9_]{1,59}$'),

    CONSTRAINT notification_delivery_attempts_attempt_check
        CHECK (attempt_number > 0),

    CONSTRAINT notification_delivery_attempts_status_check
        CHECK (status IN ('queued', 'sent', 'delivered', 'failed')),

    CONSTRAINT notification_delivery_attempts_provider_message_check
        CHECK (
            provider_message_id IS NULL
            OR CHAR_LENGTH(TRIM(provider_message_id)) > 0
        ),

    CONSTRAINT notification_delivery_attempts_failure_reason_check
        CHECK (
            failure_reason IS NULL
            OR CHAR_LENGTH(TRIM(failure_reason)) > 0
        ),

    CONSTRAINT notification_delivery_attempts_status_dates_check
        CHECK (
            (status = 'queued'
                AND sent_at IS NULL AND delivered_at IS NULL
                AND failed_at IS NULL AND failure_reason IS NULL)
            OR
            (status = 'sent'
                AND sent_at IS NOT NULL AND delivered_at IS NULL
                AND failed_at IS NULL AND failure_reason IS NULL)
            OR
            (status = 'delivered'
                AND sent_at IS NOT NULL AND delivered_at IS NOT NULL
                AND failed_at IS NULL AND failure_reason IS NULL)
            OR
            (status = 'failed'
                AND delivered_at IS NULL AND failed_at IS NOT NULL
                AND failure_reason IS NOT NULL)
        ),

    CONSTRAINT notification_delivery_attempts_attempt_unique
        UNIQUE (user_notification_id, channel, attempt_number)
);

CREATE UNIQUE INDEX notification_delivery_attempts_provider_message_unique
    ON public.notification_delivery_attempts (provider, provider_message_id)
    WHERE provider_message_id IS NOT NULL;

CREATE INDEX notification_delivery_attempts_status_attempted_idx
    ON public.notification_delivery_attempts (status, attempted_at DESC);

CREATE INDEX notification_delivery_attempts_notification_idx
    ON public.notification_delivery_attempts (user_notification_id, channel, attempt_number);

-- Şablon kullanılıyorsa bildirim türü ve kanalıyla eşleşmesini doğrular.
CREATE OR REPLACE FUNCTION public.validate_notification_delivery()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    notification_type_value VARCHAR(30);
    template_type_value VARCHAR(30);
    template_channel_value VARCHAR(20);
BEGIN
    SELECT notification_type
      INTO notification_type_value
      FROM public.user_notifications
     WHERE id = NEW.user_notification_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Bildirim kaydı bulunamadı.';
    END IF;

    IF NEW.template_id IS NOT NULL THEN
        SELECT notification_type, channel
          INTO template_type_value, template_channel_value
          FROM public.notification_templates
         WHERE id = NEW.template_id
           AND is_active IS TRUE;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Etkin bildirim şablonu bulunamadı.';
        END IF;

        IF template_type_value <> notification_type_value
           OR template_channel_value <> NEW.channel THEN
            RAISE EXCEPTION 'Bildirim şablonu, bildirim türü ve kanalıyla eşleşmiyor.';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS notification_delivery_attempts_validate ON public.notification_delivery_attempts;

CREATE TRIGGER notification_delivery_attempts_validate
BEFORE INSERT ON public.notification_delivery_attempts
FOR EACH ROW
EXECUTE FUNCTION public.validate_notification_delivery();

-- Her satır bir gönderim denemesidir; tekrar deneme yeni satır olarak eklenir.
-- Deneme kimliği değiştirilemez, durum geçişleri ve zamanları denetlenir.
CREATE OR REPLACE FUNCTION public.guard_notification_delivery_attempt()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Bildirim gönderim geçmişi silinemez.';
    END IF;

    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'queued' THEN
            RAISE EXCEPTION 'Yeni bildirim denemesi queued durumunda oluşturulmalıdır.';
        END IF;
        NEW.attempted_at := clock_timestamp();
        NEW.updated_at := NEW.attempted_at;
        RETURN NEW;
    END IF;

    IF (NEW.user_notification_id, NEW.template_id, NEW.channel, NEW.provider,
        NEW.attempt_number, NEW.idempotency_key, NEW.attempted_at)
       IS DISTINCT FROM
       (OLD.user_notification_id, OLD.template_id, OLD.channel, OLD.provider,
        OLD.attempt_number, OLD.idempotency_key, OLD.attempted_at) THEN
        RAISE EXCEPTION 'Gönderim denemesinin temel bilgileri değiştirilemez.';
    END IF;

    IF NOT (
        (OLD.status = 'queued' AND NEW.status IN ('sent', 'failed'))
        OR
        (OLD.status = 'sent' AND NEW.status IN ('delivered', 'failed'))
    ) THEN
        RAISE EXCEPTION 'Geçersiz bildirim gönderim durumu geçişi.';
    END IF;

    IF NEW.status = 'sent' THEN
        NEW.sent_at := clock_timestamp();
        NEW.delivered_at := NULL;
        NEW.failed_at := NULL;
        NEW.failure_reason := NULL;
    ELSIF NEW.status = 'delivered' THEN
        NEW.delivered_at := clock_timestamp();
        NEW.failed_at := NULL;
        NEW.failure_reason := NULL;
    ELSIF NEW.status = 'failed' THEN
        NEW.failed_at := clock_timestamp();
        NEW.delivered_at := NULL;
        IF NEW.failure_reason IS NULL
           OR CHAR_LENGTH(TRIM(NEW.failure_reason)) = 0 THEN
            RAISE EXCEPTION 'Başarısız gönderim için hata nedeni girilmelidir.';
        END IF;
    END IF;

    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS notification_delivery_attempts_history_guard ON public.notification_delivery_attempts;

CREATE TRIGGER notification_delivery_attempts_history_guard
BEFORE INSERT OR UPDATE OR DELETE
ON public.notification_delivery_attempts
FOR EACH ROW
EXECUTE FUNCTION public.guard_notification_delivery_attempt();

CREATE OR REPLACE FUNCTION public.protect_notification_delivery_attempts_truncate()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Bildirim gönderim geçmişi topluca silinemez.';
END;
$$;

DROP TRIGGER IF EXISTS notification_delivery_attempts_no_truncate ON public.notification_delivery_attempts;

CREATE TRIGGER notification_delivery_attempts_no_truncate
BEFORE TRUNCATE ON public.notification_delivery_attempts
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_notification_delivery_attempts_truncate();

COMMIT;

-- Beklenen sonuç: 1 tablo ve 3 tetikleyici.
SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'notification_delivery_attempts') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name IN (
           'notification_delivery_attempts_validate',
           'notification_delivery_attempts_history_guard',
           'notification_delivery_attempts_no_truncate'
       )) AS tetikleyici_sayisi;

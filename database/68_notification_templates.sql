BEGIN;

-- Uygulama içi, e-posta, SMS ve push bildirimleri için mesaj şablonları.
CREATE TABLE public.notification_templates (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    template_key VARCHAR(80) NOT NULL,
    notification_type VARCHAR(30) NOT NULL,
    channel VARCHAR(20) NOT NULL,
    locale VARCHAR(10) NOT NULL DEFAULT 'tr-TR',

    title_template VARCHAR(200),
    body_template TEXT NOT NULL,
    provider_template_reference VARCHAR(255),

    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT notification_templates_key_check
        CHECK (template_key ~ '^[a-z][a-z0-9_]{1,79}$'),

    CONSTRAINT notification_templates_type_check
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

    CONSTRAINT notification_templates_channel_check
        CHECK (channel IN ('in_app', 'email', 'sms', 'push')),

    CONSTRAINT notification_templates_locale_check
        CHECK (locale ~ '^[a-z]{2}(-[A-Z]{2})?$'),

    CONSTRAINT notification_templates_title_check
        CHECK (
            channel = 'sms'
            OR (
                title_template IS NOT NULL
                AND CHAR_LENGTH(TRIM(title_template)) > 0
            )
        ),

    CONSTRAINT notification_templates_body_check
        CHECK (CHAR_LENGTH(TRIM(body_template)) > 0),

    CONSTRAINT notification_templates_provider_reference_check
        CHECK (
            provider_template_reference IS NULL
            OR CHAR_LENGTH(TRIM(provider_template_reference)) > 0
        ),

    CONSTRAINT notification_templates_key_channel_locale_unique
        UNIQUE (template_key, channel, locale)
);

CREATE INDEX notification_templates_active_type_idx
    ON public.notification_templates (notification_type, channel)
    WHERE is_active = TRUE;

CREATE OR REPLACE FUNCTION public.set_notification_templates_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$$;

CREATE TRIGGER notification_templates_updated_at
BEFORE UPDATE ON public.notification_templates
FOR EACH ROW
EXECUTE FUNCTION public.set_notification_templates_updated_at();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'notification_templates') AS tablo_sayisi,
    (SELECT COUNT(*)
     FROM pg_trigger
     WHERE tgrelid = 'public.notification_templates'::regclass
       AND NOT tgisinternal) AS tetikleyici_sayisi;

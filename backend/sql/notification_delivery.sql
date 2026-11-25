BEGIN;

CREATE TABLE IF NOT EXISTS public.user_notification_channels (
    user_id BIGINT NOT NULL REFERENCES public.users (id) ON DELETE RESTRICT,
    channel VARCHAR(20) NOT NULL CHECK (channel IN ('email', 'sms', 'push')),
    destination VARCHAR(2048) CHECK (char_length(trim(destination)) > 0),
    revision UUID NOT NULL DEFAULT gen_random_uuid(),
    PRIMARY KEY (user_id, channel)
);

CREATE UNIQUE INDEX IF NOT EXISTS user_notification_channels_push_destination_idx
    ON public.user_notification_channels (destination)
    WHERE channel = 'push' AND destination IS NOT NULL;

CREATE TABLE IF NOT EXISTS public.notification_deliveries (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    notification_id BIGINT NOT NULL REFERENCES public.user_notifications (id) ON DELETE RESTRICT,
    channel VARCHAR(20) NOT NULL CHECK (channel IN ('email', 'sms', 'push')),
    channel_revision UUID NOT NULL,
    delivery_key UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    title_template VARCHAR(200),
    body_template TEXT,
    provider_template_reference VARCHAR(255),
    status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'submitted', 'delivered', 'failed', 'cancelled')),
    send_attempts INTEGER NOT NULL DEFAULT 0 CHECK (send_attempts >= 0),
    receipt_attempts INTEGER NOT NULL DEFAULT 0 CHECK (receipt_attempts >= 0),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    lease_token UUID,
    lease_until TIMESTAMPTZ,
    submitted_at TIMESTAMPTZ,
    delivered_at TIMESTAMPTZ,
    error_code VARCHAR(40),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (notification_id, channel),
    CHECK ((lease_token IS NULL) = (lease_until IS NULL)),
    CHECK (status NOT IN ('submitted', 'delivered') OR submitted_at IS NOT NULL),
    CHECK ((status = 'delivered') = (delivered_at IS NOT NULL))
);

CREATE INDEX IF NOT EXISTS notification_deliveries_ready_idx
    ON public.notification_deliveries (next_attempt_at, id)
    WHERE status IN ('pending', 'submitted');

CREATE OR REPLACE FUNCTION public.enqueue_external_notification_deliveries()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO public.notification_deliveries (
        notification_id, channel, channel_revision, title_template, body_template, provider_template_reference
    )
    SELECT NEW.id, settings.channel, settings.revision, template.title_template, template.body_template,
           template.provider_template_reference
    FROM public.user_notification_channels AS settings
    LEFT JOIN public.notification_templates AS template
        ON template.template_key = NEW.notification_type
        AND template.notification_type = NEW.notification_type
        AND template.channel = settings.channel
        AND template.locale = 'tr-TR'
        AND template.is_active
    WHERE settings.user_id = NEW.user_id AND settings.destination IS NOT NULL
    ON CONFLICT (notification_id, channel) DO NOTHING;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS user_notifications_enqueue_external ON public.user_notifications;
CREATE TRIGGER user_notifications_enqueue_external
AFTER INSERT ON public.user_notifications
FOR EACH ROW EXECUTE FUNCTION public.enqueue_external_notification_deliveries();

COMMIT;

BEGIN;

-- Platform yöneticilerinin kritik işlemleri için eklemeli denetim kaydı.
CREATE TABLE public.admin_audit_logs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_user_id BIGINT NOT NULL,

    action_type VARCHAR(60) NOT NULL,
    resource_type VARCHAR(60) NOT NULL,
    resource_id BIGINT NOT NULL,
    summary TEXT NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::JSONB,
    request_id UUID,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT admin_audit_logs_actor_fk
        FOREIGN KEY (actor_user_id)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CONSTRAINT admin_audit_logs_action_check
        CHECK (action_type ~ '^[a-z][a-z0-9_]{1,59}$'),

    CONSTRAINT admin_audit_logs_resource_type_check
        CHECK (resource_type ~ '^[a-z][a-z0-9_]{1,59}$'),

    CONSTRAINT admin_audit_logs_resource_id_check
        CHECK (resource_id > 0),

    CONSTRAINT admin_audit_logs_summary_check
        CHECK (CHAR_LENGTH(TRIM(summary)) > 0),

    CONSTRAINT admin_audit_logs_details_object_check
        CHECK (JSONB_TYPEOF(details) = 'object'),

    CONSTRAINT admin_audit_logs_occurred_at_check
        CHECK (isfinite(occurred_at))
);

CREATE INDEX admin_audit_logs_actor_time_idx
    ON public.admin_audit_logs (actor_user_id, occurred_at DESC, id);

CREATE INDEX admin_audit_logs_resource_time_idx
    ON public.admin_audit_logs (resource_type, resource_id, occurred_at DESC, id);

CREATE OR REPLACE FUNCTION public.protect_admin_audit_logs()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'Yönetici denetim kayıtları değiştirilemez veya silinemez.';
END;
$$;

CREATE TRIGGER admin_audit_logs_no_update_delete
BEFORE UPDATE OR DELETE
ON public.admin_audit_logs
FOR EACH ROW
EXECUTE FUNCTION public.protect_admin_audit_logs();

CREATE TRIGGER admin_audit_logs_no_truncate
BEFORE TRUNCATE
ON public.admin_audit_logs
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_admin_audit_logs();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'admin_audit_logs') AS tablo_sayisi,
    (SELECT COUNT(*)
     FROM pg_trigger
     WHERE tgrelid = 'public.admin_audit_logs'::regclass
       AND NOT tgisinternal) AS tetikleyici_sayisi;

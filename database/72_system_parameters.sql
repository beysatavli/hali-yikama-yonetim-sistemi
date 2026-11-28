BEGIN;

-- Platform yöneticisinin uygulama genelindeki değiştirilebilir ayarlarını saklar.
-- Değer JSONB tutulur; value_type alanı beklenen değeri denetler.
CREATE TABLE IF NOT EXISTS public.system_parameters (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    parameter_key VARCHAR(100) NOT NULL UNIQUE,
    parameter_value JSONB NOT NULL,
    value_type VARCHAR(20) NOT NULL,
    category VARCHAR(60) NOT NULL DEFAULT 'general',
    description TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    updated_by BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT system_parameters_updated_by_fk
        FOREIGN KEY (updated_by)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CONSTRAINT system_parameters_key_check
        CHECK (parameter_key ~ '^[a-z][a-z0-9_.]{1,99}$'),

    CONSTRAINT system_parameters_type_check
        CHECK (value_type IN ('string', 'number', 'boolean', 'json')),

    CONSTRAINT system_parameters_value_type_check
        CHECK (
            (value_type = 'string' AND jsonb_typeof(parameter_value) = 'string')
            OR (value_type = 'number' AND jsonb_typeof(parameter_value) = 'number')
            OR (value_type = 'boolean' AND jsonb_typeof(parameter_value) = 'boolean')
            OR value_type = 'json'
        ),

    CONSTRAINT system_parameters_category_check
        CHECK (category ~ '^[a-z][a-z0-9_]{1,59}$'),

    CONSTRAINT system_parameters_description_check
        CHECK (description IS NULL OR CHAR_LENGTH(TRIM(description)) > 0)
);

CREATE INDEX IF NOT EXISTS system_parameters_active_category_idx
    ON public.system_parameters (category, parameter_key)
    WHERE is_active = TRUE;

-- Ayar güncellendiğinde değişiklik zamanını otomatik yeniler.
CREATE OR REPLACE FUNCTION public.set_system_parameters_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS system_parameters_updated_at
    ON public.system_parameters;

CREATE TRIGGER system_parameters_updated_at
BEFORE UPDATE ON public.system_parameters
FOR EACH ROW
EXECUTE FUNCTION public.set_system_parameters_updated_at();

-- Ekleme ve güncellemeleri değiştirilemez yönetici denetim tablosuna kaydeder.
CREATE OR REPLACE FUNCTION public.audit_system_parameter_change()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO public.admin_audit_logs (
        actor_user_id,
        action_type,
        resource_type,
        resource_id,
        summary,
        details
    )
    VALUES (
        NEW.updated_by,
        CASE WHEN TG_OP = 'INSERT' THEN 'system_parameter_created'
             ELSE 'system_parameter_updated'
        END,
        'system_parameter',
        NEW.id,
        CASE WHEN TG_OP = 'INSERT' THEN 'Sistem parametresi oluşturuldu.'
             ELSE 'Sistem parametresi güncellendi.'
        END,
        jsonb_build_object(
            'parameter_key', NEW.parameter_key,
            'value_type', NEW.value_type,
            'category', NEW.category,
            'old_value', CASE WHEN TG_OP = 'UPDATE' THEN OLD.parameter_value ELSE NULL END,
            'new_value', NEW.parameter_value
        )
    );

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS system_parameters_audit
    ON public.system_parameters;

CREATE TRIGGER system_parameters_audit
AFTER INSERT OR UPDATE ON public.system_parameters
FOR EACH ROW
EXECUTE FUNCTION public.audit_system_parameter_change();

COMMIT;

-- Beklenen sonuç: 1 tablo ve 2 tetikleyici.
SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'system_parameters') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name IN (
           'system_parameters_updated_at',
           'system_parameters_audit'
       )) AS tetikleyici_sayisi;

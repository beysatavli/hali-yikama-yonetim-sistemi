BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_catalog.pg_trigger
        WHERE tgrelid = to_regclass('public.transport_tasks')
          AND tgname = 'transport_tasks_update_guard'
          AND tgenabled IN ('O', 'A')
          AND NOT tgisinternal
    ) THEN
        RAISE EXCEPTION 'Önce 39. adımı çalıştırın; görev güncelleme koruması etkin olmalıdır.';
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION public.validate_transport_task_start()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM public.appointments
        WHERE id = NEW.appointment_id
          AND vendor_id = NEW.vendor_id
          AND status = 'confirmed'
        FOR SHARE
    ) THEN
        RAISE EXCEPTION 'Görevi başlatmak için randevu onaylanmış olmalıdır.';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM public.vendor_staff AS s
        JOIN public.users AS u ON u.id = s.user_id
        WHERE s.id = NEW.staff_id
          AND s.vendor_id = NEW.vendor_id
          AND s.is_active = TRUE
          AND s.left_at IS NULL
          AND s.joined_at <= clock_timestamp()
          AND u.is_active = TRUE
          AND u.deleted_at IS NULL
        FOR SHARE OF s, u
    ) THEN
        RAISE EXCEPTION 'Görevi başlatmak için personel ve kullanıcı hesabı aktif olmalıdır.';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM public.vehicles
        WHERE id = NEW.vehicle_id
          AND vendor_id = NEW.vendor_id
          AND status = 'active'
          AND deleted_at IS NULL
        FOR SHARE
    ) THEN
        RAISE EXCEPTION 'Görevi başlatmak için araç aktif olmalıdır.';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS transport_tasks_start_guard
ON public.transport_tasks;

CREATE TRIGGER transport_tasks_start_guard
BEFORE UPDATE OF status ON public.transport_tasks
FOR EACH ROW
WHEN (OLD.status = 'assigned' AND NEW.status = 'in_progress')
EXECUTE FUNCTION public.validate_transport_task_start();

COMMIT;

SELECT COUNT(DISTINCT trigger_name) AS kurulan_trigger_sayisi
FROM information_schema.triggers
WHERE event_object_schema = 'public'
  AND event_object_table = 'transport_tasks'
  AND trigger_name = 'transport_tasks_start_guard';

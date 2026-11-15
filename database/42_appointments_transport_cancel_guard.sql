BEGIN;

DO $$
BEGIN
    IF (
        SELECT COUNT(DISTINCT tgname)
        FROM pg_catalog.pg_trigger
        WHERE tgrelid = to_regclass('public.transport_tasks')
          AND tgname IN (
              'transport_tasks_update_guard',
              'transport_tasks_finish_guard'
          )
          AND tgenabled IN ('O', 'A')
          AND NOT tgisinternal
    ) <> 2 THEN
        RAISE EXCEPTION 'Önce 39 ve 41. adımları çalıştırın; görev korumaları etkin olmalıdır.';
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION public.guard_appointment_transport_cancel()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    open_task_status VARCHAR(20);
BEGIN
    SELECT status INTO open_task_status
    FROM public.transport_tasks
    WHERE appointment_id = NEW.id
      AND vendor_id = NEW.vendor_id
      AND status <> 'cancelled'
    FOR UPDATE;

    IF FOUND AND open_task_status <> 'assigned' THEN
        RAISE EXCEPTION 'Başlamış veya tamamlanmış görevin randevusu iptal edilemez.';
    END IF;

    UPDATE public.transport_tasks
    SET status = 'cancelled'
    WHERE appointment_id = NEW.id
      AND vendor_id = NEW.vendor_id
      AND status = 'assigned';

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS appointments_transport_cancel_guard
ON public.appointments;

CREATE TRIGGER appointments_transport_cancel_guard
BEFORE UPDATE OF status ON public.appointments
FOR EACH ROW
WHEN (
    OLD.status IN ('requested', 'confirmed')
    AND NEW.status = 'cancelled'
)
EXECUTE FUNCTION public.guard_appointment_transport_cancel();

COMMIT;

SELECT COUNT(DISTINCT trigger_name) AS kurulan_trigger_sayisi
FROM information_schema.triggers
WHERE event_object_schema = 'public'
  AND event_object_table = 'appointments'
  AND trigger_name = 'appointments_transport_cancel_guard';

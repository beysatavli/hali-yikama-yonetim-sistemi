BEGIN;

DO $$
BEGIN
    IF (
        SELECT COUNT(DISTINCT tgname)
        FROM pg_catalog.pg_trigger
        WHERE tgrelid = to_regclass('public.transport_tasks')
          AND tgname IN (
              'transport_tasks_update_guard',
              'transport_tasks_start_guard'
          )
          AND tgenabled IN ('O', 'A')
          AND NOT tgisinternal
    ) <> 2 THEN
        RAISE EXCEPTION 'Önce 39 ve 40. adımları çalıştırın; görev korumaları etkin olmalıdır.';
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION public.finish_transport_task_appointment()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    PERFORM 1
    FROM public.appointments
    WHERE id = NEW.appointment_id
      AND vendor_id = NEW.vendor_id
      AND status IN ('confirmed', 'completed')
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Görev tamamlanamadı; randevu onaylanmış veya tamamlanmış olmalıdır.';
    END IF;

    UPDATE public.appointments
    SET status = 'completed'
    WHERE id = NEW.appointment_id
      AND vendor_id = NEW.vendor_id
      AND status = 'confirmed';

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS transport_tasks_finish_guard
ON public.transport_tasks;

CREATE TRIGGER transport_tasks_finish_guard
AFTER UPDATE OF status ON public.transport_tasks
FOR EACH ROW
WHEN (OLD.status = 'in_progress' AND NEW.status = 'completed')
EXECUTE FUNCTION public.finish_transport_task_appointment();

COMMIT;

SELECT COUNT(DISTINCT trigger_name) AS kurulan_trigger_sayisi
FROM information_schema.triggers
WHERE event_object_schema = 'public'
  AND event_object_table = 'transport_tasks'
  AND trigger_name = 'transport_tasks_finish_guard';

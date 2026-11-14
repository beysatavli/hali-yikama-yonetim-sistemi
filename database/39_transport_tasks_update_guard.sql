BEGIN;

CREATE OR REPLACE FUNCTION public.guard_transport_task_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Görev kaydı silinemez; iptal durumunu kullanın.';
    END IF;

    IF (
        NEW.id, NEW.appointment_id, NEW.vendor_id,
        NEW.staff_id, NEW.vehicle_id,
        NEW.assigned_by, NEW.assigned_at
    ) IS DISTINCT FROM (
        OLD.id, OLD.appointment_id, OLD.vendor_id,
        OLD.staff_id, OLD.vehicle_id,
        OLD.assigned_by, OLD.assigned_at
    ) THEN
        RAISE EXCEPTION 'Atama bilgileri değiştirilemez; görevi iptal edip yeni görev oluşturun.';
    END IF;

    IF OLD.status IN ('completed', 'cancelled')
       AND NEW IS DISTINCT FROM OLD THEN
        RAISE EXCEPTION 'Tamamlanmış veya iptal edilmiş görev değiştirilemez.';
    END IF;

    IF NEW.status IS DISTINCT FROM OLD.status AND NOT (
        (
            OLD.status = 'assigned'
            AND NEW.status IN ('in_progress', 'cancelled')
        )
        OR
        (
            OLD.status = 'in_progress'
            AND NEW.status IN ('completed', 'cancelled')
        )
    ) THEN
        RAISE EXCEPTION 'Geçersiz görev durum geçişi.';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS transport_tasks_update_guard
ON public.transport_tasks;

CREATE TRIGGER transport_tasks_update_guard
BEFORE UPDATE OR DELETE ON public.transport_tasks
FOR EACH ROW
EXECUTE FUNCTION public.guard_transport_task_history();

COMMIT;

SELECT COUNT(DISTINCT trigger_name) AS kurulan_trigger_sayisi
FROM information_schema.triggers
WHERE event_object_schema = 'public'
  AND event_object_table = 'transport_tasks'
  AND trigger_name = 'transport_tasks_update_guard';

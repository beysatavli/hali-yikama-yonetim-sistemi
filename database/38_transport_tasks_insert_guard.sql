BEGIN;

CREATE OR REPLACE FUNCTION public.validate_transport_task_insert()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.status <> 'assigned' THEN
        RAISE EXCEPTION 'Yeni görev assigned durumunda oluşturulmalıdır.';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM public.appointments
        WHERE id = NEW.appointment_id
          AND vendor_id = NEW.vendor_id
          AND status = 'confirmed'
        FOR SHARE
    ) THEN
        RAISE EXCEPTION 'Bu firmaya ait onaylanmış bir randevu seçin.';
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
        RAISE EXCEPTION 'Bu firmaya ait aktif bir personel seçin.';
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
        RAISE EXCEPTION 'Bu firmaya ait aktif bir araç seçin.';
    END IF;

    NEW.assigned_at := clock_timestamp();

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS transport_tasks_insert_guard ON public.transport_tasks;

CREATE TRIGGER transport_tasks_insert_guard
BEFORE INSERT ON public.transport_tasks
FOR EACH ROW
EXECUTE FUNCTION public.validate_transport_task_insert();

COMMIT;

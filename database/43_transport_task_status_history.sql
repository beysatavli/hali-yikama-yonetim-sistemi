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

CREATE TABLE IF NOT EXISTS public.transport_task_status_history (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    task_id BIGINT NOT NULL,
    old_status VARCHAR(20),
    new_status VARCHAR(20) NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    FOREIGN KEY (task_id)
        REFERENCES public.transport_tasks (id)
        ON DELETE RESTRICT,

    CHECK (
        old_status IS NULL
        OR old_status IN ('assigned', 'in_progress', 'completed', 'cancelled')
    ),
    CHECK (
        new_status IN ('assigned', 'in_progress', 'completed', 'cancelled')
    ),
    CHECK (old_status IS NOT NULL OR new_status = 'assigned'),
    CHECK (old_status IS NULL OR old_status <> new_status)
);

CREATE INDEX IF NOT EXISTS transport_task_status_history_task_idx
ON public.transport_task_status_history (task_id, id);

CREATE OR REPLACE FUNCTION public.log_transport_task_status()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO public.transport_task_status_history
            (task_id, old_status, new_status)
        VALUES
            (NEW.id, NULL, NEW.status);
    ELSIF NEW.status IS DISTINCT FROM OLD.status THEN
        INSERT INTO public.transport_task_status_history
            (task_id, old_status, new_status)
        VALUES
            (NEW.id, OLD.status, NEW.status);
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.guard_transport_task_status_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Görev durum geçmişi değiştirilemez veya silinemez.';
END;
$$;

DROP TRIGGER IF EXISTS transport_tasks_status_history_log
ON public.transport_tasks;

CREATE TRIGGER transport_tasks_status_history_log
AFTER INSERT OR UPDATE OF status ON public.transport_tasks
FOR EACH ROW
EXECUTE FUNCTION public.log_transport_task_status();

DROP TRIGGER IF EXISTS transport_task_status_history_guard
ON public.transport_task_status_history;

CREATE TRIGGER transport_task_status_history_guard
BEFORE UPDATE OR DELETE OR TRUNCATE
ON public.transport_task_status_history
FOR EACH STATEMENT
EXECUTE FUNCTION public.guard_transport_task_status_history();

COMMIT;

SELECT COUNT(DISTINCT trigger_name) AS kurulan_trigger_sayisi
FROM information_schema.triggers
WHERE event_object_schema = 'public'
  AND (
      (event_object_table = 'transport_tasks'
       AND trigger_name = 'transport_tasks_status_history_log')
      OR
      (event_object_table = 'transport_task_status_history'
       AND trigger_name = 'transport_task_status_history_guard')
  );

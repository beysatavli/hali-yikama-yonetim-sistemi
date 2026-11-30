BEGIN;

CREATE TABLE IF NOT EXISTS public.pickup_item_counts (
    task_id BIGINT PRIMARY KEY REFERENCES public.transport_tasks (id) ON DELETE RESTRICT,
    picked_up_count INTEGER NOT NULL CHECK (picked_up_count > 0),
    recorded_by BIGINT NOT NULL REFERENCES public.users (id) ON DELETE RESTRICT,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

COMMIT;

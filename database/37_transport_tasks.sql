BEGIN;

CREATE TABLE public.transport_tasks (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    appointment_id BIGINT NOT NULL,
    vendor_id BIGINT NOT NULL,
    staff_id BIGINT NOT NULL,
    vehicle_id BIGINT NOT NULL,
    assigned_by BIGINT NOT NULL,

    status VARCHAR(20) NOT NULL DEFAULT 'assigned',

    assigned_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    notes TEXT,

    FOREIGN KEY (appointment_id, vendor_id)
        REFERENCES public.appointments (id, vendor_id)
        ON DELETE RESTRICT,

    FOREIGN KEY (staff_id, vendor_id)
        REFERENCES public.vendor_staff (id, vendor_id)
        ON DELETE RESTRICT,

    FOREIGN KEY (vehicle_id, vendor_id)
        REFERENCES public.vehicles (id, vendor_id)
        ON DELETE RESTRICT,

    FOREIGN KEY (assigned_by)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CHECK (
        status IN (
            'assigned',
            'in_progress',
            'completed',
            'cancelled'
        )
    )
);

CREATE UNIQUE INDEX transport_tasks_one_per_appointment
    ON public.transport_tasks (appointment_id)
    WHERE status <> 'cancelled';

COMMIT;

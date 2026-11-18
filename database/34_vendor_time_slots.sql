BEGIN;

CREATE TABLE vendor_time_slots (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    vendor_id BIGINT NOT NULL,
    slot_type VARCHAR(20) NOT NULL,

    starts_at TIMESTAMPTZ NOT NULL,
    ends_at TIMESTAMPTZ NOT NULL,

    max_appointments INTEGER NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    notes TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT vendor_time_slots_vendor_fk
        FOREIGN KEY (vendor_id)
        REFERENCES vendors (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_time_slots_id_vendor_type_unique
        UNIQUE (id, vendor_id, slot_type),

    CONSTRAINT vendor_time_slots_window_unique
        UNIQUE (vendor_id, slot_type, starts_at, ends_at),

    CONSTRAINT vendor_time_slots_type_check
        CHECK (slot_type IN ('pickup', 'delivery', 'return')),

    CONSTRAINT vendor_time_slots_dates_check
        CHECK (
            isfinite(starts_at)
            AND isfinite(ends_at)
            AND ends_at > starts_at
        ),

    CONSTRAINT vendor_time_slots_capacity_check
        CHECK (max_appointments > 0)
);

CREATE INDEX vendor_time_slots_vendor_type_start_idx
    ON vendor_time_slots (vendor_id, slot_type, starts_at);

CREATE FUNCTION set_vendor_time_slots_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER vendor_time_slots_updated_at_trigger
BEFORE UPDATE ON vendor_time_slots
FOR EACH ROW
EXECUTE FUNCTION set_vendor_time_slots_updated_at();

COMMIT;

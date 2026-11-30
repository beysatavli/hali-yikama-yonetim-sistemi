BEGIN;

CREATE TABLE vendor_staff (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    vendor_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    joined_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    left_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT vendor_staff_vendor_fk
        FOREIGN KEY (vendor_id)
        REFERENCES vendors (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_staff_user_fk
        FOREIGN KEY (user_id)
        REFERENCES users (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_staff_vendor_user_unique
        UNIQUE (vendor_id, user_id),

    -- Görev atamalarında personelin doğru firmaya bağlanmasını sağlar.
    CONSTRAINT vendor_staff_id_vendor_unique
        UNIQUE (id, vendor_id),

    CONSTRAINT vendor_staff_departure_check
        CHECK (
            left_at IS NULL
            OR (
                left_at >= joined_at
                AND is_active = FALSE
            )
        )
);

CREATE INDEX vendor_staff_user_id_idx
    ON vendor_staff (user_id);

CREATE FUNCTION set_vendor_staff_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER vendor_staff_updated_at_trigger
BEFORE UPDATE ON vendor_staff
FOR EACH ROW
EXECUTE FUNCTION set_vendor_staff_updated_at();

COMMIT;

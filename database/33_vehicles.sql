BEGIN;

CREATE TABLE vehicles (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    vendor_id BIGINT NOT NULL,

    license_plate VARCHAR(20) NOT NULL UNIQUE,
    brand VARCHAR(60),
    model VARCHAR(60),
    capacity_sqm NUMERIC(10, 3),

    status VARCHAR(20) NOT NULL DEFAULT 'active',
    notes TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ,

    CONSTRAINT vehicles_vendor_fk
        FOREIGN KEY (vendor_id)
        REFERENCES vendors (id)
        ON DELETE RESTRICT,

    CONSTRAINT vehicles_id_vendor_unique
        UNIQUE (id, vendor_id),

    -- Plaka boşluksuz, büyük harf ve rakamlarla kaydedilir.
    CONSTRAINT vehicles_plate_format_check
        CHECK (
            license_plate ~ '^[A-Z0-9]{4,20}$'
        ),

    CONSTRAINT vehicles_brand_check
        CHECK (brand IS NULL OR CHAR_LENGTH(TRIM(brand)) > 0),

    CONSTRAINT vehicles_model_check
        CHECK (model IS NULL OR CHAR_LENGTH(TRIM(model)) > 0),

    CONSTRAINT vehicles_capacity_check
        CHECK (
            capacity_sqm IS NULL
            OR (
                capacity_sqm > 0
                AND capacity_sqm <> 'NaN'::NUMERIC
            )
        ),

    CONSTRAINT vehicles_status_check
        CHECK (status IN ('active', 'maintenance', 'inactive')),

    CONSTRAINT vehicles_deleted_check
        CHECK (deleted_at IS NULL OR status = 'inactive')
);

CREATE INDEX vehicles_vendor_status_idx
    ON vehicles (vendor_id, status);

CREATE FUNCTION set_vehicles_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER vehicles_updated_at_trigger
BEFORE UPDATE ON vehicles
FOR EACH ROW
EXECUTE FUNCTION set_vehicles_updated_at();

COMMIT;

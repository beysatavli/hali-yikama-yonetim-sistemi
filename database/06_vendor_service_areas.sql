BEGIN;

CREATE TABLE vendor_service_areas (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    vendor_id BIGINT NOT NULL,
    district_id BIGINT NOT NULL,

    -- Ücretler TL cinsindendir.
    pickup_fee NUMERIC(12, 2) NOT NULL DEFAULT 0,
    delivery_fee NUMERIC(12, 2) NOT NULL DEFAULT 0,
    return_fee NUMERIC(12, 2) NOT NULL DEFAULT 0,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT vendor_service_areas_vendor_fk
        FOREIGN KEY (vendor_id)
        REFERENCES vendors (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_service_areas_district_fk
        FOREIGN KEY (district_id)
        REFERENCES districts (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_service_areas_unique
        UNIQUE (vendor_id, district_id),

    CONSTRAINT vendor_service_areas_fees_check
        CHECK (
            pickup_fee >= 0
            AND delivery_fee >= 0
            AND return_fee >= 0
        )
);

-- İlçeye hizmet veren firmaları bulmayı hızlandırır.
CREATE INDEX vendor_service_areas_district_id_idx
    ON vendor_service_areas (district_id);

CREATE FUNCTION set_vendor_service_areas_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER vendor_service_areas_updated_at_trigger
BEFORE UPDATE ON vendor_service_areas
FOR EACH ROW
EXECUTE FUNCTION set_vendor_service_areas_updated_at();

COMMIT;

BEGIN;

-- Firmaların ek hizmetler için güncel tarifeleri.
CREATE TABLE vendor_extra_service_prices (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    vendor_id BIGINT NOT NULL,
    extra_service_id BIGINT NOT NULL,

    -- Seçilen ücretlendirme birimi için TL tutarı.
    unit_price NUMERIC(12, 2) NOT NULL,
    pricing_unit VARCHAR(20) NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT vendor_extra_service_prices_vendor_fk
        FOREIGN KEY (vendor_id)
        REFERENCES vendors (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_extra_service_prices_service_fk
        FOREIGN KEY (extra_service_id)
        REFERENCES extra_services (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_extra_service_prices_unique
        UNIQUE (vendor_id, extra_service_id),

    CONSTRAINT vendor_extra_service_prices_amount_check
        CHECK (unit_price >= 0),

    CONSTRAINT vendor_extra_service_prices_unit_check
        CHECK (
            pricing_unit IN (
                'per_carpet',
                'per_sqm',
                'per_stain',
                'fixed'
            )
        )
);

CREATE INDEX vendor_extra_service_prices_service_id_idx
    ON vendor_extra_service_prices (extra_service_id);

CREATE FUNCTION set_vendor_extra_service_prices_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER vendor_extra_service_prices_updated_at_trigger
BEFORE UPDATE ON vendor_extra_service_prices
FOR EACH ROW
EXECUTE FUNCTION set_vendor_extra_service_prices_updated_at();

COMMIT;

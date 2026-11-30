BEGIN;

-- Firmaların leke türüne göre güncel işlem tarifeleri.
CREATE TABLE vendor_stain_prices (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    vendor_id BIGINT NOT NULL,
    stain_type_id BIGINT NOT NULL,

    -- Seçilen ücretlendirme birimi için TL tutarı.
    unit_price NUMERIC(12, 2) NOT NULL,
    pricing_unit VARCHAR(20) NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT vendor_stain_prices_vendor_fk
        FOREIGN KEY (vendor_id)
        REFERENCES vendors (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_stain_prices_stain_type_fk
        FOREIGN KEY (stain_type_id)
        REFERENCES stain_types (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_stain_prices_unique
        UNIQUE (vendor_id, stain_type_id),

    CONSTRAINT vendor_stain_prices_amount_check
        CHECK (unit_price >= 0),

    CONSTRAINT vendor_stain_prices_unit_check
        CHECK (
            pricing_unit IN (
                'per_stain',
                'per_sqm',
                'per_carpet',
                'fixed'
            )
        )
);

CREATE INDEX vendor_stain_prices_stain_type_id_idx
    ON vendor_stain_prices (stain_type_id);

CREATE FUNCTION set_vendor_stain_prices_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER vendor_stain_prices_updated_at_trigger
BEFORE UPDATE ON vendor_stain_prices
FOR EACH ROW
EXECUTE FUNCTION set_vendor_stain_prices_updated_at();

COMMIT;

BEGIN;

-- Firmaların halı türüne göre güncel yıkama tarifeleri.
CREATE TABLE vendor_carpet_prices (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    vendor_id BIGINT NOT NULL,
    carpet_type_id BIGINT NOT NULL,

    -- TL / m².
    price_per_sqm NUMERIC(12, 2) NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT vendor_carpet_prices_vendor_fk
        FOREIGN KEY (vendor_id)
        REFERENCES vendors (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_carpet_prices_carpet_type_fk
        FOREIGN KEY (carpet_type_id)
        REFERENCES carpet_types (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_carpet_prices_unique
        UNIQUE (vendor_id, carpet_type_id),

    CONSTRAINT vendor_carpet_prices_amount_check
        CHECK (price_per_sqm >= 0)
);

-- Bir halı türüne hizmet veren firmaları bulmayı hızlandırır.
CREATE INDEX vendor_carpet_prices_carpet_type_id_idx
    ON vendor_carpet_prices (carpet_type_id);

CREATE FUNCTION set_vendor_carpet_prices_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER vendor_carpet_prices_updated_at_trigger
BEFORE UPDATE ON vendor_carpet_prices
FOR EACH ROW
EXECUTE FUNCTION set_vendor_carpet_prices_updated_at();

COMMIT;

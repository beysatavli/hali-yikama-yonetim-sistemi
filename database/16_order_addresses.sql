BEGIN;

-- Siparişte kullanılan adres bilgilerinin bağımsız kopyaları.
CREATE TABLE order_addresses (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_id BIGINT NOT NULL,
    address_type VARCHAR(20) NOT NULL,

    recipient_name VARCHAR(100) NOT NULL,
    recipient_phone VARCHAR(20) NOT NULL,

    city_name VARCHAR(100) NOT NULL,
    district_name VARCHAR(100) NOT NULL,
    neighborhood VARCHAR(100) NOT NULL,
    address_line TEXT NOT NULL,
    postal_code VARCHAR(5),
    directions TEXT,

    latitude NUMERIC(10, 8),
    longitude NUMERIC(11, 8),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT order_addresses_order_fk
        FOREIGN KEY (order_id)
        REFERENCES orders (id)
        ON DELETE RESTRICT,

    CONSTRAINT order_addresses_type_check
        CHECK (address_type IN ('pickup', 'delivery', 'return')),

    CONSTRAINT order_addresses_order_type_unique
        UNIQUE (order_id, address_type),

    CONSTRAINT order_addresses_recipient_name_check
        CHECK (CHAR_LENGTH(TRIM(recipient_name)) >= 2),

    CONSTRAINT order_addresses_phone_check
        CHECK (
            recipient_phone = TRIM(recipient_phone)
            AND CHAR_LENGTH(recipient_phone) > 0
        ),

    CONSTRAINT order_addresses_location_names_check
        CHECK (
            CHAR_LENGTH(TRIM(city_name)) >= 2
            AND CHAR_LENGTH(TRIM(district_name)) >= 2
            AND CHAR_LENGTH(TRIM(neighborhood)) > 0
        ),

    CONSTRAINT order_addresses_line_check
        CHECK (CHAR_LENGTH(TRIM(address_line)) >= 5),

    CONSTRAINT order_addresses_postal_code_check
        CHECK (
            postal_code IS NULL
            OR postal_code ~ '^[0-9]{5}$'
        ),

    CONSTRAINT order_addresses_coordinates_check
        CHECK (
            (latitude IS NULL AND longitude IS NULL)
            OR
            (
                latitude IS NOT NULL AND longitude IS NOT NULL
                AND latitude BETWEEN -90 AND 90
                AND longitude BETWEEN -180 AND 180
            )
        )
);

CREATE FUNCTION set_order_addresses_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER order_addresses_updated_at_trigger
BEFORE UPDATE ON order_addresses
FOR EACH ROW
EXECUTE FUNCTION set_order_addresses_updated_at();

COMMIT;

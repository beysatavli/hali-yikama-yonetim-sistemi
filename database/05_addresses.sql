BEGIN;

CREATE TABLE addresses (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    user_id BIGINT NOT NULL,
    district_id BIGINT NOT NULL,

    title VARCHAR(50) NOT NULL,
    recipient_name VARCHAR(100) NOT NULL,
    recipient_phone VARCHAR(20) NOT NULL,

    neighborhood VARCHAR(100) NOT NULL,
    address_line TEXT NOT NULL,
    postal_code VARCHAR(5),
    directions TEXT,

    latitude NUMERIC(10, 8),
    longitude NUMERIC(11, 8),

    is_default BOOLEAN NOT NULL DEFAULT FALSE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ,

    CONSTRAINT addresses_user_fk
        FOREIGN KEY (user_id)
        REFERENCES users (id)
        ON DELETE RESTRICT,

    CONSTRAINT addresses_district_fk
        FOREIGN KEY (district_id)
        REFERENCES districts (id)
        ON DELETE RESTRICT,

    CONSTRAINT addresses_title_check
        CHECK (CHAR_LENGTH(TRIM(title)) > 0),

    CONSTRAINT addresses_recipient_name_check
        CHECK (CHAR_LENGTH(TRIM(recipient_name)) >= 2),

    CONSTRAINT addresses_recipient_phone_check
        CHECK (
            recipient_phone = TRIM(recipient_phone)
            AND CHAR_LENGTH(recipient_phone) > 0
        ),

    CONSTRAINT addresses_neighborhood_check
        CHECK (CHAR_LENGTH(TRIM(neighborhood)) > 0),

    CONSTRAINT addresses_line_check
        CHECK (CHAR_LENGTH(TRIM(address_line)) >= 5),

    CONSTRAINT addresses_postal_code_check
        CHECK (
            postal_code IS NULL
            OR postal_code ~ '^[0-9]{5}$'
        ),

    CONSTRAINT addresses_coordinates_check
        CHECK (
            (latitude IS NULL AND longitude IS NULL)
            OR
            (
                latitude IS NOT NULL
                AND longitude IS NOT NULL
                AND latitude BETWEEN -90 AND 90
                AND longitude BETWEEN -180 AND 180
            )
        ),

    CONSTRAINT addresses_deleted_default_check
        CHECK (
            deleted_at IS NULL
            OR is_default = FALSE
        )
);

-- Kullanıcının adreslerini bulmayı hızlandırır.
CREATE INDEX addresses_user_id_idx
    ON addresses (user_id);

CREATE INDEX addresses_district_id_idx
    ON addresses (district_id);

-- Her kullanıcının en fazla bir aktif varsayılan adresi olabilir.
CREATE UNIQUE INDEX addresses_one_default_per_user
    ON addresses (user_id)
    WHERE is_default = TRUE AND deleted_at IS NULL;

-- Adres değiştiğinde güncelleme tarihini yeniler.
CREATE FUNCTION set_addresses_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER addresses_updated_at_trigger
BEFORE UPDATE ON addresses
FOR EACH ROW
EXECUTE FUNCTION set_addresses_updated_at();

COMMIT;

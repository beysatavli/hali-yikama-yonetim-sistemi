BEGIN;

-- Her kayıt tek bir fiziksel halıyı temsil eder.
CREATE TABLE carpets (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    customer_id BIGINT NOT NULL,
    carpet_type_id BIGINT,

    name VARCHAR(100) NOT NULL,
    color VARCHAR(100),
    description TEXT,

    -- Müşterinin kayıtlı ölçüleri, metre cinsindendir.
    length_m NUMERIC(8, 3),
    width_m NUMERIC(8, 3),

    sqm NUMERIC(16, 6)
        GENERATED ALWAYS AS (length_m * width_m) STORED,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT carpets_customer_fk
        FOREIGN KEY (customer_id)
        REFERENCES users (id)
        ON DELETE RESTRICT,

    CONSTRAINT carpets_type_fk
        FOREIGN KEY (carpet_type_id)
        REFERENCES carpet_types (id)
        ON DELETE RESTRICT,

    CONSTRAINT carpets_name_check
        CHECK (CHAR_LENGTH(TRIM(name)) > 0),

    CONSTRAINT carpets_dimensions_check
        CHECK (
            (length_m IS NULL AND width_m IS NULL)
            OR
            (
                length_m IS NOT NULL AND width_m IS NOT NULL
                AND length_m > 0 AND width_m > 0
            )
        )
);

CREATE INDEX carpets_customer_id_idx ON carpets (customer_id);
CREATE INDEX carpets_carpet_type_id_idx ON carpets (carpet_type_id);

CREATE FUNCTION set_carpets_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER carpets_updated_at_trigger
BEFORE UPDATE ON carpets
FOR EACH ROW
EXECUTE FUNCTION set_carpets_updated_at();

COMMIT;

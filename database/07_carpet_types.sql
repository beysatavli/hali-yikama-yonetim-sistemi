BEGIN;

-- Platform genelinde kullanılan halı türleri.
CREATE TABLE carpet_types (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    description TEXT,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT carpet_types_code_check
        CHECK (code ~ '^[a-z][a-z0-9_]*$'),

    CONSTRAINT carpet_types_name_check
        CHECK (
            name = TRIM(name)
            AND CHAR_LENGTH(name) >= 2
        )
);

CREATE UNIQUE INDEX carpet_types_name_unique
    ON carpet_types (LOWER(name));

CREATE FUNCTION set_carpet_types_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER carpet_types_updated_at_trigger
BEFORE UPDATE ON carpet_types
FOR EACH ROW
EXECUTE FUNCTION set_carpet_types_updated_at();

COMMIT;

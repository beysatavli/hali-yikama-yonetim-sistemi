BEGIN;

-- Platform genelinde kullanılan leke türleri.
CREATE TABLE stain_types (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    description TEXT,

    requires_description BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT stain_types_code_check
        CHECK (code ~ '^[a-z][a-z0-9_]*$'),

    CONSTRAINT stain_types_name_check
        CHECK (
            name = TRIM(name)
            AND CHAR_LENGTH(name) >= 2
        )
);

CREATE UNIQUE INDEX stain_types_name_unique
    ON stain_types (LOWER(name));

CREATE FUNCTION set_stain_types_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER stain_types_updated_at_trigger
BEFORE UPDATE ON stain_types
FOR EACH ROW
EXECUTE FUNCTION set_stain_types_updated_at();

-- Proje taslağında belirtilen leke türleri.
INSERT INTO stain_types (code, name, requires_description)
VALUES
    ('tea', 'Çay', FALSE),
    ('coffee', 'Kahve', FALSE),
    ('oil', 'Yağ', FALSE),
    ('food', 'Yemek', FALSE),
    ('fruit_juice', 'Meyve suyu', FALSE),
    ('ink', 'Mürekkep', FALSE),
    ('paint', 'Boya', FALSE),
    ('mud', 'Çamur', FALSE),
    ('gum', 'Sakız', FALSE),
    ('wax', 'Mum', FALSE),
    ('pet', 'Evcil hayvan kaynaklı leke', FALSE),
    ('urine', 'İdrar', FALSE),
    ('blood', 'Kan', FALSE),
    ('cosmetics', 'Kozmetik', FALSE),
    ('unknown', 'Bilinmeyen leke', FALSE),
    ('other', 'Diğer / Manuel Gir', TRUE);

COMMIT;

SELECT id, code, name, requires_description
FROM stain_types
ORDER BY id;

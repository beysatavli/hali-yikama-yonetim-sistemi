BEGIN;

-- Platform genelinde sunulabilecek ek hizmetler.
CREATE TABLE extra_services (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    description TEXT,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT extra_services_code_check
        CHECK (code ~ '^[a-z][a-z0-9_]*$'),

    CONSTRAINT extra_services_name_check
        CHECK (
            name = TRIM(name)
            AND CHAR_LENGTH(name) >= 2
        )
);

CREATE UNIQUE INDEX extra_services_name_unique
    ON extra_services (LOWER(name));

CREATE FUNCTION set_extra_services_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER extra_services_updated_at_trigger
BEFORE UPDATE ON extra_services
FOR EACH ROW
EXECUTE FUNCTION set_extra_services_updated_at();

-- Proje taslağında belirtilen ek hizmetler.
INSERT INTO extra_services (code, name)
VALUES
    ('professional_stain_removal', 'Profesyonel leke çıkarma'),
    ('intensive_stain_treatment', 'Yoğun leke işlemi'),
    ('antibacterial_wash', 'Antibakteriyel yıkama'),
    ('anti_allergen_treatment', 'Anti-alerjen işlem'),
    ('disinfection', 'Dezenfeksiyon'),
    ('odor_removal', 'Koku giderme'),
    ('pet_odor_hair_treatment', 'Evcil hayvan kokusu/tüyü işlemi'),
    ('fringe_care', 'Saçak temizliği ve düzeltme'),
    ('delicate_wash', 'Hassas yıkama'),
    ('handwoven_care', 'Özel el dokuması işlemi'),
    ('extra_rinse', 'Ek durulama'),
    ('protective_treatment', 'Koruyucu uygulama'),
    ('special_packaging', 'Özel paketleme');

COMMIT;

SELECT id, code, name
FROM extra_services
ORDER BY id;

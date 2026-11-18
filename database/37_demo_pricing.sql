-- Demo fiyat yönetimi hazırlığı. Mevcut fiyatlar/kullanıcılar değiştirilmez.
-- Aynı dosya tekrar çalıştırılabilir. Önkoşul: mevcut users ve vendors tabloları.
BEGIN;

-- Kaynak şema: 04_cities_districts.sql


-- Türkiye'deki iller.
CREATE TABLE IF NOT EXISTS cities (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    plate_code VARCHAR(2) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    CONSTRAINT cities_plate_code_check
        CHECK (
            plate_code ~ '^[0-9]{2}$'
            AND plate_code BETWEEN '01' AND '81'
        ),
    CONSTRAINT cities_name_check
        CHECK (
            name = TRIM(name)
            AND CHAR_LENGTH(name) >= 2
        )
);

-- Aynı il adının tekrar eklenmesini engeller.
CREATE UNIQUE INDEX IF NOT EXISTS cities_name_unique
    ON cities (LOWER(name));

-- Her ilçe bir ile bağlıdır.
CREATE TABLE IF NOT EXISTS districts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    city_id BIGINT NOT NULL,
    name VARCHAR(100) NOT NULL,
    CONSTRAINT districts_city_fk
        FOREIGN KEY (city_id)
        REFERENCES cities (id)
        ON DELETE RESTRICT,
    CONSTRAINT districts_name_check
        CHECK (
            name = TRIM(name)
            AND CHAR_LENGTH(name) >= 2
        )
);

-- Aynı il içinde aynı ilçe adının tekrarını engeller.
-- Farklı illerde aynı isimli ilçeler bulunabilir.
CREATE UNIQUE INDEX IF NOT EXISTS districts_city_name_unique
    ON districts (city_id, LOWER(name));



-- Kaynak şema: 06_vendor_service_areas.sql


CREATE TABLE IF NOT EXISTS vendor_service_areas (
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
CREATE INDEX IF NOT EXISTS vendor_service_areas_district_id_idx
    ON vendor_service_areas (district_id);

CREATE OR REPLACE FUNCTION set_vendor_service_areas_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

DO $$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'vendor_service_areas_updated_at_trigger' AND tgrelid = 'vendor_service_areas'::regclass) THEN
  CREATE TRIGGER vendor_service_areas_updated_at_trigger BEFORE UPDATE ON vendor_service_areas FOR EACH ROW EXECUTE FUNCTION set_vendor_service_areas_updated_at();
 END IF;
END $$;



-- Kaynak şema: 08_stain_types.sql


-- Platform genelinde kullanılan leke türleri.
CREATE TABLE IF NOT EXISTS stain_types (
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

CREATE UNIQUE INDEX IF NOT EXISTS stain_types_name_unique
    ON stain_types (LOWER(name));

CREATE OR REPLACE FUNCTION set_stain_types_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

DO $$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'stain_types_updated_at_trigger' AND tgrelid = 'stain_types'::regclass) THEN
  CREATE TRIGGER stain_types_updated_at_trigger BEFORE UPDATE ON stain_types FOR EACH ROW EXECUTE FUNCTION set_stain_types_updated_at();
 END IF;
END $$;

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
    ('other', 'Diğer / Manuel Gir', TRUE)
ON CONFLICT DO NOTHING;



-- Kaynak şema: 09_extra_services.sql


-- Platform genelinde sunulabilecek ek hizmetler.
CREATE TABLE IF NOT EXISTS extra_services (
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

CREATE UNIQUE INDEX IF NOT EXISTS extra_services_name_unique
    ON extra_services (LOWER(name));

CREATE OR REPLACE FUNCTION set_extra_services_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

DO $$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'extra_services_updated_at_trigger' AND tgrelid = 'extra_services'::regclass) THEN
  CREATE TRIGGER extra_services_updated_at_trigger BEFORE UPDATE ON extra_services FOR EACH ROW EXECUTE FUNCTION set_extra_services_updated_at();
 END IF;
END $$;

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
    ('special_packaging', 'Özel paketleme')
ON CONFLICT DO NOTHING;



-- Kaynak şema: 11_vendor_stain_prices.sql


-- Firmaların leke türüne göre güncel işlem tarifeleri.
CREATE TABLE IF NOT EXISTS vendor_stain_prices (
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

CREATE INDEX IF NOT EXISTS vendor_stain_prices_stain_type_id_idx
    ON vendor_stain_prices (stain_type_id);

CREATE OR REPLACE FUNCTION set_vendor_stain_prices_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

DO $$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'vendor_stain_prices_updated_at_trigger' AND tgrelid = 'vendor_stain_prices'::regclass) THEN
  CREATE TRIGGER vendor_stain_prices_updated_at_trigger BEFORE UPDATE ON vendor_stain_prices FOR EACH ROW EXECUTE FUNCTION set_vendor_stain_prices_updated_at();
 END IF;
END $$;



-- Kaynak şema: 12_vendor_extra_service_prices.sql


-- Firmaların ek hizmetler için güncel tarifeleri.
CREATE TABLE IF NOT EXISTS vendor_extra_service_prices (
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

CREATE INDEX IF NOT EXISTS vendor_extra_service_prices_service_id_idx
    ON vendor_extra_service_prices (extra_service_id);

CREATE OR REPLACE FUNCTION set_vendor_extra_service_prices_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

DO $$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'vendor_extra_service_prices_updated_at_trigger' AND tgrelid = 'vendor_extra_service_prices'::regclass) THEN
  CREATE TRIGGER vendor_extra_service_prices_updated_at_trigger BEFORE UPDATE ON vendor_extra_service_prices FOR EACH ROW EXECUTE FUNCTION set_vendor_extra_service_prices_updated_at();
 END IF;
END $$;




-- Servis ücretleri için il/ilçe seçenekleri. Ücret kaydı veya firma eklemez.
INSERT INTO cities (plate_code, name) VALUES ('34', 'İstanbul') ON CONFLICT DO NOTHING;
INSERT INTO districts (city_id, name)
SELECT c.id, d.name FROM cities c
CROSS JOIN (VALUES ('Ataşehir'), ('Kadıköy'), ('Üsküdar')) AS d(name)
WHERE c.plate_code = '34'
ON CONFLICT DO NOTHING;
COMMIT;

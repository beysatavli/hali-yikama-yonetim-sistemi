BEGIN;

-- Türkiye'deki iller.
CREATE TABLE cities (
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
CREATE UNIQUE INDEX cities_name_unique
    ON cities (LOWER(name));

-- Her ilçe bir ile bağlıdır.
CREATE TABLE districts (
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
CREATE UNIQUE INDEX districts_city_name_unique
    ON districts (city_id, LOWER(name));

COMMIT;

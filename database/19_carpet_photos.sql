-- Tek tek kurulum: 18_media_files.sql dosyasından sonra çalıştırın.
-- Eski 19_photo_ai_stain_damage.sql toplu paketiyle birlikte çalıştırmayın.
BEGIN;

-- Kontrol kaydının doğru sipariş halısına bağlanması için.
ALTER TABLE carpet_inspections
ADD CONSTRAINT carpet_inspections_id_item_unique
    UNIQUE (id, order_item_id);

CREATE TABLE carpet_photos (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_item_id BIGINT NOT NULL,
    media_file_id BIGINT NOT NULL,
    inspection_id BIGINT,

    phase VARCHAR(20) NOT NULL,
    caption TEXT,
    captured_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT carpet_photos_item_fk
        FOREIGN KEY (order_item_id)
        REFERENCES order_items (id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_photos_media_fk
        FOREIGN KEY (media_file_id)
        REFERENCES media_files (id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_photos_inspection_fk
        FOREIGN KEY (inspection_id, order_item_id)
        REFERENCES carpet_inspections (id, order_item_id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_photos_id_item_unique
        UNIQUE (id, order_item_id),

    CONSTRAINT carpet_photos_file_phase_unique
        UNIQUE (order_item_id, media_file_id, phase),

    CONSTRAINT carpet_photos_phase_check
        CHECK (phase IN ('customer', 'inspection', 'before', 'after')),

    CONSTRAINT carpet_photos_inspection_context_check
        CHECK (
            (phase <> 'inspection' OR inspection_id IS NOT NULL)
            AND (phase <> 'customer' OR inspection_id IS NULL)
        )
);

CREATE INDEX carpet_photos_media_file_idx
    ON carpet_photos (media_file_id);

CREATE INDEX carpet_photos_inspection_idx
    ON carpet_photos (inspection_id, order_item_id);

-- Dosya kaydının görsel türünde olmasını kontrol eder.
CREATE FUNCTION validate_carpet_photo_file()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    file_mime TEXT;
BEGIN
    SELECT mime_type INTO file_mime
    FROM public.media_files
    WHERE id = NEW.media_file_id;

    IF file_mime IS NULL OR file_mime NOT LIKE 'image/%' THEN
        RAISE EXCEPTION 'Halı fotoğrafı için görsel türünde dosya seçilmelidir.';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER carpet_photos_file_check_trigger
BEFORE INSERT OR UPDATE ON carpet_photos
FOR EACH ROW
EXECUTE FUNCTION validate_carpet_photo_file();

COMMIT;

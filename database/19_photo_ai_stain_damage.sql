-- PAKET 19: FOTOĞRAF, AI ÖN ANALİZİ, LEKE VE HASAR KAYITLARI
-- hali_yikama_yeni veritabanında kodun tamamını tek seferde çalıştırın.
-- 01-17 dosyalarının daha önce başarıyla çalıştırılmış olması gerekir.
-- 18_media_files.sql eksikse bu paket onu da oluşturur.
-- Aynı paket tekrar çalıştırılırsa verileri değiştirmeden atlanır.

BEGIN;
SET LOCAL search_path = public, pg_temp;
SELECT pg_advisory_xact_lock(190018001);

DO $install$
DECLARE
    required_table TEXT;
BEGIN
    FOREACH required_table IN ARRAY ARRAY[
        'users', 'orders', 'order_items', 'carpet_types',
        'stain_types', 'carpet_inspections'
    ] LOOP
        IF to_regclass('public.' || required_table) IS NULL THEN
            RAISE EXCEPTION 'Önceki tablo eksik: %. Önce 01-17 dosyalarını tamamlayın.', required_table;
        END IF;
    END LOOP;

    -- Bu teknik tablo, hangi SQL paketlerinin uygulandığını tutar.
    CREATE TABLE IF NOT EXISTS schema_migrations (
        version VARCHAR(100) PRIMARY KEY,
        applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    IF EXISTS (
        SELECT 1 FROM schema_migrations
        WHERE version = '19_photo_ai_stain_damage'
    ) THEN
        RAISE NOTICE 'Paket 19 zaten uygulanmış; tekrar çalıştırılmadı.';
        RETURN;
    END IF;

    -- 18. dosya daha önce çalıştırıldıysa mevcut tablo korunur.
    -- Fotoğraf ve belgelerin depolama bilgileri.
CREATE TABLE IF NOT EXISTS media_files (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    uploaded_by BIGINT NOT NULL,

    storage_bucket VARCHAR(100) NOT NULL,
    storage_key TEXT NOT NULL,

    original_name VARCHAR(255) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    size_bytes BIGINT NOT NULL,

    -- Yalnızca görsellerde, biliniyorsa doldurulur.
    width_px INTEGER,
    height_px INTEGER,

    -- Dosya bütünlüğü için isteğe bağlı SHA-256 özeti.
    sha256 VARCHAR(64),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT media_files_uploader_fk
        FOREIGN KEY (uploaded_by)
        REFERENCES users (id)
        ON DELETE RESTRICT,

    CONSTRAINT media_files_storage_unique
        UNIQUE (storage_bucket, storage_key),

    CONSTRAINT media_files_bucket_check
        CHECK (
            storage_bucket = TRIM(storage_bucket)
            AND CHAR_LENGTH(storage_bucket) > 0
        ),

    CONSTRAINT media_files_key_check
        CHECK (CHAR_LENGTH(TRIM(storage_key)) > 0),

    CONSTRAINT media_files_name_check
        CHECK (CHAR_LENGTH(TRIM(original_name)) > 0),

    CONSTRAINT media_files_mime_check
        CHECK (
            mime_type = LOWER(TRIM(mime_type))
            AND mime_type ~ '^[a-z0-9.+-]+/[a-z0-9.+-]+$'
        ),

    CONSTRAINT media_files_size_check
        CHECK (size_bytes > 0),

    CONSTRAINT media_files_dimensions_check
        CHECK (
            (width_px IS NULL AND height_px IS NULL)
            OR
            (
                width_px IS NOT NULL AND height_px IS NOT NULL
                AND width_px > 0 AND height_px > 0
                AND mime_type LIKE 'image/%'
            )
        ),

    CONSTRAINT media_files_sha256_check
        CHECK (
            sha256 IS NULL
            OR sha256 ~ '^[0-9a-f]{64}$'
        )
);

CREATE INDEX IF NOT EXISTS media_files_uploaded_by_idx
    ON media_files (uploaded_by);


    -- Kontrolün doğru sipariş halısına bağlanması için bileşik anahtar.
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.carpet_inspections'::regclass
          AND conname = 'carpet_inspections_id_item_unique'
    ) THEN
        ALTER TABLE carpet_inspections
        ADD CONSTRAINT carpet_inspections_id_item_unique
            UNIQUE (id, order_item_id);
    END IF;

    -- Müşterinin leke beyanı ve firmanın leke tespiti ayrı satırlardır.
    -- AI tahminleri bu tabloya kesin tespit olarak yazılmaz.
    CREATE TABLE carpet_stains (
        id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        order_item_id BIGINT NOT NULL REFERENCES order_items (id) ON DELETE RESTRICT,
        source VARCHAR(20) NOT NULL CHECK (source IN ('customer', 'facility')),
        inspection_id BIGINT,
        reported_by BIGINT NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
        stain_type_id BIGINT NOT NULL REFERENCES stain_types (id) ON DELETE RESTRICT,
        custom_type_name VARCHAR(150),
        quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
        severity VARCHAR(20) CHECK (severity IN ('light', 'medium', 'heavy', 'unknown')),
        position_description TEXT,
        age_description TEXT,
        previous_treatment TEXT,
        description TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT carpet_stains_id_item_unique UNIQUE (id, order_item_id),
        CONSTRAINT carpet_stains_inspection_fk
            FOREIGN KEY (inspection_id, order_item_id)
            REFERENCES carpet_inspections (id, order_item_id) ON DELETE RESTRICT,
        CONSTRAINT carpet_stains_source_context_check CHECK (
            (source = 'customer' AND inspection_id IS NULL)
            OR (source = 'facility' AND inspection_id IS NOT NULL)
        ),
        CONSTRAINT carpet_stains_custom_name_check CHECK (
            custom_type_name IS NULL OR CHAR_LENGTH(TRIM(custom_type_name)) > 0
        )
    );

    CREATE INDEX carpet_stains_order_item_idx ON carpet_stains (order_item_id);
    CREATE INDEX carpet_stains_inspection_idx ON carpet_stains (inspection_id, order_item_id);
    CREATE INDEX carpet_stains_reporter_idx ON carpet_stains (reported_by);
    CREATE INDEX carpet_stains_type_idx ON carpet_stains (stain_type_id);

    CREATE TABLE carpet_damages (
        id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        order_item_id BIGINT NOT NULL REFERENCES order_items (id) ON DELETE RESTRICT,
        source VARCHAR(20) NOT NULL CHECK (source IN ('customer', 'facility')),
        inspection_id BIGINT,
        reported_by BIGINT NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
        damage_type VARCHAR(30) NOT NULL CHECK (damage_type IN (
            'tear', 'unravelling', 'burn', 'color_fading',
            'fringe_problem', 'deformation', 'other'
        )),
        description TEXT NOT NULL CHECK (CHAR_LENGTH(TRIM(description)) > 0),
        position_description TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT carpet_damages_id_item_unique UNIQUE (id, order_item_id),
        CONSTRAINT carpet_damages_inspection_fk
            FOREIGN KEY (inspection_id, order_item_id)
            REFERENCES carpet_inspections (id, order_item_id) ON DELETE RESTRICT,
        CONSTRAINT carpet_damages_source_context_check CHECK (
            (source = 'customer' AND inspection_id IS NULL)
            OR (source = 'facility' AND inspection_id IS NOT NULL)
        )
    );

    CREATE INDEX carpet_damages_order_item_idx ON carpet_damages (order_item_id);
    CREATE INDEX carpet_damages_inspection_idx ON carpet_damages (inspection_id, order_item_id);
    CREATE INDEX carpet_damages_reporter_idx ON carpet_damages (reported_by);

    -- Fotoğraflar halıya; gerekiyorsa belirli bir leke veya hasara bağlanır.
    CREATE TABLE carpet_photos (
        id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        order_item_id BIGINT NOT NULL REFERENCES order_items (id) ON DELETE RESTRICT,
        media_file_id BIGINT NOT NULL REFERENCES media_files (id) ON DELETE RESTRICT,
        phase VARCHAR(20) NOT NULL CHECK (phase IN ('customer', 'inspection', 'before', 'after')),
        inspection_id BIGINT,
        stain_id BIGINT,
        damage_id BIGINT,
        caption TEXT,
        marked_region JSONB,
        captured_at TIMESTAMPTZ,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT carpet_photos_id_item_unique UNIQUE (id, order_item_id),
        CONSTRAINT carpet_photos_file_phase_unique UNIQUE (order_item_id, media_file_id, phase),
        CONSTRAINT carpet_photos_inspection_fk
            FOREIGN KEY (inspection_id, order_item_id)
            REFERENCES carpet_inspections (id, order_item_id) ON DELETE RESTRICT,
        CONSTRAINT carpet_photos_stain_fk
            FOREIGN KEY (stain_id, order_item_id)
            REFERENCES carpet_stains (id, order_item_id) ON DELETE RESTRICT,
        CONSTRAINT carpet_photos_damage_fk
            FOREIGN KEY (damage_id, order_item_id)
            REFERENCES carpet_damages (id, order_item_id) ON DELETE RESTRICT,
        CONSTRAINT carpet_photos_observation_check CHECK (num_nonnulls(stain_id, damage_id) <= 1),
        CONSTRAINT carpet_photos_inspection_phase_check CHECK (
            (phase <> 'inspection' OR inspection_id IS NOT NULL)
            AND (phase <> 'customer' OR inspection_id IS NULL)
        ),
        -- İsteğe bağlı kutu: sol üst köşe x/y ve genişlik/yükseklik, 0-1 arası.
        CONSTRAINT carpet_photos_region_check CHECK (
            marked_region IS NULL OR (
                jsonb_typeof(marked_region) = 'object'
                AND marked_region ?& ARRAY['x', 'y', 'width', 'height']
                AND jsonb_typeof(marked_region->'x') = 'number'
                AND jsonb_typeof(marked_region->'y') = 'number'
                AND jsonb_typeof(marked_region->'width') = 'number'
                AND jsonb_typeof(marked_region->'height') = 'number'
            )
        )
    );

    CREATE INDEX carpet_photos_media_file_idx ON carpet_photos (media_file_id);
    CREATE INDEX carpet_photos_inspection_idx ON carpet_photos (inspection_id, order_item_id);
    CREATE INDEX carpet_photos_stain_idx ON carpet_photos (stain_id, order_item_id);
    CREATE INDEX carpet_photos_damage_idx ON carpet_photos (damage_id, order_item_id);

    -- AI çıktıları kesin ölçüm değil, ayrı ön analiz kayıtlarıdır.
    CREATE TABLE ai_analyses (
        id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        order_item_id BIGINT NOT NULL REFERENCES order_items (id) ON DELETE RESTRICT,
        photo_id BIGINT NOT NULL,
        requested_by BIGINT NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
        model_name VARCHAR(100) NOT NULL CHECK (CHAR_LENGTH(TRIM(model_name)) > 0),
        model_version VARCHAR(100) NOT NULL CHECK (CHAR_LENGTH(TRIM(model_version)) > 0),
        status VARCHAR(20) NOT NULL CHECK (status IN ('succeeded', 'failed')),
        predicted_carpet_type_id BIGINT REFERENCES carpet_types (id) ON DELETE RESTRICT,
        type_confidence NUMERIC(5, 4) CHECK (type_confidence BETWEEN 0 AND 1),
        predicted_length_m NUMERIC(8, 3),
        predicted_width_m NUMERIC(8, 3),
        predicted_sqm NUMERIC(16, 6)
            GENERATED ALWAYS AS (predicted_length_m * predicted_width_m) STORED,
        measurement_confidence NUMERIC(5, 4) CHECK (measurement_confidence BETWEEN 0 AND 1),
        -- Doku, tahmini leke/hasar türleri, bölgeleri ve ayrı güven skorları.
        raw_result JSONB NOT NULL DEFAULT '{}'::JSONB CHECK (jsonb_typeof(raw_result) = 'object'),
        error_message TEXT,
        analysed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT ai_analyses_photo_fk
            FOREIGN KEY (photo_id, order_item_id)
            REFERENCES carpet_photos (id, order_item_id) ON DELETE RESTRICT,
        CONSTRAINT ai_analyses_dimensions_check CHECK (
            (predicted_length_m IS NULL AND predicted_width_m IS NULL)
            OR (predicted_length_m IS NOT NULL AND predicted_width_m IS NOT NULL
                AND predicted_length_m > 0 AND predicted_width_m > 0)
        ),
        CONSTRAINT ai_analyses_type_confidence_context_check CHECK (
            type_confidence IS NULL OR predicted_carpet_type_id IS NOT NULL
        ),
        CONSTRAINT ai_analyses_measurement_confidence_context_check CHECK (
            measurement_confidence IS NULL
            OR (predicted_length_m IS NOT NULL AND predicted_width_m IS NOT NULL)
        ),
        CONSTRAINT ai_analyses_error_check CHECK (
            (status = 'succeeded' AND error_message IS NULL)
            OR (status = 'failed' AND error_message IS NOT NULL
                AND CHAR_LENGTH(TRIM(error_message)) > 0
                AND predicted_carpet_type_id IS NULL AND type_confidence IS NULL
                AND predicted_length_m IS NULL AND predicted_width_m IS NULL
                AND measurement_confidence IS NULL AND raw_result = '{}'::JSONB)
        )
    );

    CREATE INDEX ai_analyses_order_item_idx ON ai_analyses (order_item_id);
    CREATE INDEX ai_analyses_photo_idx ON ai_analyses (photo_id, order_item_id);
    CREATE INDEX ai_analyses_requested_by_idx ON ai_analyses (requested_by);
    CREATE INDEX ai_analyses_predicted_type_idx ON ai_analyses (predicted_carpet_type_id);

    -- Beyan sahibini ve tesis kontrolünün yazarını doğrular.
    CREATE FUNCTION validate_carpet_observation()
    RETURNS TRIGGER LANGUAGE plpgsql AS $fn$
    DECLARE
        expected_author BIGINT;
        type_code TEXT;
    BEGIN
        IF NEW.source = 'customer' THEN
            SELECT customer_id INTO expected_author
            FROM public.order_items WHERE id = NEW.order_item_id;
        ELSE
            SELECT inspected_by INTO expected_author
            FROM public.carpet_inspections
            WHERE id = NEW.inspection_id AND order_item_id = NEW.order_item_id;
        END IF;
        IF expected_author IS NULL OR expected_author <> NEW.reported_by THEN
            RAISE EXCEPTION 'Beyan sahibi veya kontrolü yapan kullanıcı bu kayıtla eşleşmiyor.';
        END IF;
        IF TG_TABLE_NAME = 'carpet_stains' THEN
            SELECT code INTO type_code FROM public.stain_types WHERE id = NEW.stain_type_id;
            IF type_code = 'other' AND (
                NEW.custom_type_name IS NULL OR CHAR_LENGTH(TRIM(NEW.custom_type_name)) = 0
            ) THEN
                RAISE EXCEPTION 'Diğer leke türü için manuel leke adı girilmelidir.';
            END IF;
        END IF;
        RETURN NEW;
    END;
    $fn$;

    CREATE TRIGGER carpet_stains_validate_trigger
    BEFORE INSERT ON carpet_stains FOR EACH ROW EXECUTE FUNCTION validate_carpet_observation();
    CREATE TRIGGER carpet_damages_validate_trigger
    BEFORE INSERT ON carpet_damages FOR EACH ROW EXECUTE FUNCTION validate_carpet_observation();

    CREATE FUNCTION validate_carpet_photo()
    RETURNS TRIGGER LANGUAGE plpgsql AS $fn$
    DECLARE
        file_mime TEXT;
        linked_inspection BIGINT;
        x NUMERIC; y NUMERIC; w NUMERIC; h NUMERIC;
    BEGIN
        SELECT mime_type INTO file_mime FROM public.media_files WHERE id = NEW.media_file_id;
        IF file_mime IS NULL OR file_mime NOT LIKE 'image/%' THEN
            RAISE EXCEPTION 'Halı fotoğrafı için görsel türünde dosya seçilmelidir.';
        END IF;
        IF NEW.stain_id IS NOT NULL THEN
            SELECT inspection_id INTO linked_inspection FROM public.carpet_stains
            WHERE id = NEW.stain_id AND order_item_id = NEW.order_item_id;
            IF NOT FOUND THEN RAISE EXCEPTION 'Leke bu sipariş halısına ait değil.'; END IF;
            IF linked_inspection IS DISTINCT FROM NEW.inspection_id THEN
                RAISE EXCEPTION 'Fotoğraf ve leke aynı kontrol kaydına ait olmalıdır.';
            END IF;
        END IF;
        IF NEW.damage_id IS NOT NULL THEN
            SELECT inspection_id INTO linked_inspection FROM public.carpet_damages
            WHERE id = NEW.damage_id AND order_item_id = NEW.order_item_id;
            IF NOT FOUND THEN RAISE EXCEPTION 'Hasar bu sipariş halısına ait değil.'; END IF;
            IF linked_inspection IS DISTINCT FROM NEW.inspection_id THEN
                RAISE EXCEPTION 'Fotoğraf ve hasar aynı kontrol kaydına ait olmalıdır.';
            END IF;
        END IF;
        IF NEW.marked_region IS NOT NULL THEN
            IF jsonb_typeof(NEW.marked_region) <> 'object'
               OR NOT (NEW.marked_region ?& ARRAY['x', 'y', 'width', 'height'])
               OR jsonb_typeof(NEW.marked_region->'x') <> 'number'
               OR jsonb_typeof(NEW.marked_region->'y') <> 'number'
               OR jsonb_typeof(NEW.marked_region->'width') <> 'number'
               OR jsonb_typeof(NEW.marked_region->'height') <> 'number' THEN
                RAISE EXCEPTION 'Fotoğraf bölgesi sayısal x, y, width, height alanlarını içermelidir.';
            END IF;
            x := (NEW.marked_region->>'x')::NUMERIC;
            y := (NEW.marked_region->>'y')::NUMERIC;
            w := (NEW.marked_region->>'width')::NUMERIC;
            h := (NEW.marked_region->>'height')::NUMERIC;
            IF x < 0 OR y < 0 OR w <= 0 OR h <= 0 OR x + w > 1 OR y + h > 1 THEN
                RAISE EXCEPTION 'İşaretli bölge fotoğraf sınırları içinde olmalıdır (0-1).';
            END IF;
        END IF;
        RETURN NEW;
    END;
    $fn$;

    CREATE TRIGGER carpet_photos_validate_trigger
    BEFORE INSERT ON carpet_photos FOR EACH ROW EXECUTE FUNCTION validate_carpet_photo();

    -- Kanıt geçmişine eklenen kayıtlar değiştirilmez; düzeltmeler yeni kayıt olur.
    CREATE FUNCTION protect_carpet_evidence_history()
    RETURNS TRIGGER LANGUAGE plpgsql AS $fn$
    BEGIN
        RAISE EXCEPTION 'Kanıt kaydı değiştirilemez veya silinemez; yeni kayıt ekleyin.';
    END;
    $fn$;

    CREATE TRIGGER carpet_stains_history_trigger
    BEFORE UPDATE OR DELETE ON carpet_stains FOR EACH ROW EXECUTE FUNCTION protect_carpet_evidence_history();
    CREATE TRIGGER carpet_damages_history_trigger
    BEFORE UPDATE OR DELETE ON carpet_damages FOR EACH ROW EXECUTE FUNCTION protect_carpet_evidence_history();
    CREATE TRIGGER carpet_photos_history_trigger
    BEFORE UPDATE OR DELETE ON carpet_photos FOR EACH ROW EXECUTE FUNCTION protect_carpet_evidence_history();
    CREATE TRIGGER ai_analyses_history_trigger
    BEFORE UPDATE OR DELETE ON ai_analyses FOR EACH ROW EXECUTE FUNCTION protect_carpet_evidence_history();

    INSERT INTO schema_migrations (version) VALUES ('19_photo_ai_stain_damage');
    RAISE NOTICE 'Paket 19 başarıyla kuruldu.';
END;
$install$;

COMMIT;

-- Başarılı kurulumda bu listede 6 tablo görünür.
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_type = 'BASE TABLE'
  AND table_name IN (
      'media_files', 'carpet_stains', 'carpet_damages',
      'carpet_photos', 'ai_analyses', 'schema_migrations'
  )
ORDER BY table_name;

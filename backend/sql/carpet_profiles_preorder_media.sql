BEGIN;

-- Siparişten bağımsız Halılarım fotoğrafları ve analizleri için halı ilişkisi.
-- Sipariş/tesis kanıtları order_item_id üzerinden çalışmaya devam eder.
ALTER TABLE public.order_items
    ADD CONSTRAINT order_items_id_carpet_unique
    UNIQUE (id, carpet_id);

ALTER TABLE public.carpet_photos
    ADD COLUMN carpet_id BIGINT;

-- SQL 71 kabul edilmiş kontrol fotoğraflarının değişmesini önler.
-- Yeni yabancı anahtar doldurulurken koruma yalnızca bu işlem içinde duraklatılır.
DO $$
DECLARE
    guard_enabled BOOLEAN;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM pg_trigger
        WHERE tgrelid = 'public.carpet_photos'::regclass
          AND tgname = 'carpet_photos_accepted_evidence_guard'
          AND tgenabled = 'O'
    ) INTO guard_enabled;

    IF guard_enabled THEN
        ALTER TABLE public.carpet_photos DISABLE TRIGGER carpet_photos_accepted_evidence_guard;
    END IF;

    UPDATE public.carpet_photos AS cp
    SET carpet_id = oi.carpet_id
    FROM public.order_items AS oi
    WHERE oi.id = cp.order_item_id;

    IF guard_enabled THEN
        ALTER TABLE public.carpet_photos ENABLE TRIGGER carpet_photos_accepted_evidence_guard;
    END IF;
END;
$$;

ALTER TABLE public.carpet_photos
    ALTER COLUMN carpet_id SET NOT NULL,
    ALTER COLUMN order_item_id DROP NOT NULL,
    DROP CONSTRAINT carpet_photos_item_fk,
    ADD CONSTRAINT carpet_photos_carpet_fk
        FOREIGN KEY (carpet_id)
        REFERENCES public.carpets (id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT carpet_photos_item_carpet_fk
        FOREIGN KEY (order_item_id, carpet_id)
        REFERENCES public.order_items (id, carpet_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT carpet_photos_preorder_context_check
        CHECK (
            order_item_id IS NOT NULL
            OR (phase = 'customer' AND inspection_id IS NULL)
        ),
    ADD CONSTRAINT carpet_photos_id_carpet_unique
        UNIQUE (id, carpet_id);

-- Siparişsiz fotoğraflarda NULL order_item_id nedeniyle oluşabilecek tekrarları önler.
CREATE UNIQUE INDEX carpet_photos_preorder_file_phase_unique
    ON public.carpet_photos (carpet_id, media_file_id, phase)
    WHERE order_item_id IS NULL;

-- Eski sipariş fotoğrafı çağrıları carpet_id göndermiyorsa order_item_id'den tamamlar.
CREATE OR REPLACE FUNCTION public.resolve_carpet_photo_carpet_id()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    item_carpet_id BIGINT;
BEGIN
    IF NEW.order_item_id IS NOT NULL THEN
        SELECT oi.carpet_id
        INTO item_carpet_id
        FROM public.order_items AS oi
        WHERE oi.id = NEW.order_item_id;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Fotoğraf için sipariş halısı bulunamadı.';
        END IF;

        IF NEW.carpet_id IS NULL THEN
            NEW.carpet_id := item_carpet_id;
        ELSIF NEW.carpet_id <> item_carpet_id THEN
            RAISE EXCEPTION 'Fotoğrafın halısı sipariş halısıyla eşleşmiyor.';
        END IF;
    ELSIF NEW.carpet_id IS NULL THEN
        RAISE EXCEPTION 'Siparişsiz fotoğraf için carpet_id gereklidir.';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER carpet_photos_resolve_carpet_id
BEFORE INSERT OR UPDATE OF order_item_id, carpet_id
ON public.carpet_photos
FOR EACH ROW
EXECUTE FUNCTION public.resolve_carpet_photo_carpet_id();

ALTER TABLE public.ai_analyses
    ADD COLUMN carpet_id BIGINT;

-- Backfill only the new relation. The history guard still protects the analysis itself.
DO $$
DECLARE
    guard_enabled BOOLEAN;
BEGIN
    SELECT tgenabled = 'O'
    INTO guard_enabled
    FROM pg_trigger
    WHERE tgrelid = 'public.ai_analyses'::regclass
      AND tgname = 'ai_analyses_history_trigger';

    IF guard_enabled THEN
        ALTER TABLE public.ai_analyses DISABLE TRIGGER ai_analyses_history_trigger;
    END IF;

    UPDATE public.ai_analyses AS aa
    SET carpet_id = oi.carpet_id
    FROM public.order_items AS oi
    WHERE oi.id = aa.order_item_id;

    IF guard_enabled THEN
        ALTER TABLE public.ai_analyses ENABLE TRIGGER ai_analyses_history_trigger;
    END IF;
END;
$$;

ALTER TABLE public.ai_analyses
    ALTER COLUMN carpet_id SET NOT NULL,
    ALTER COLUMN order_item_id DROP NOT NULL,
    ADD CONSTRAINT ai_analyses_carpet_fk
        FOREIGN KEY (carpet_id)
        REFERENCES public.carpets (id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT ai_analyses_photo_carpet_fk
        FOREIGN KEY (photo_id, carpet_id)
        REFERENCES public.carpet_photos (id, carpet_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT ai_analyses_id_carpet_unique
        UNIQUE (id, carpet_id);

CREATE INDEX ai_analyses_carpet_idx
    ON public.ai_analyses (carpet_id, analysed_at DESC, id DESC);

-- Eski sipariş analizleri için carpet_id'yi sipariş halısından tamamlar.
CREATE OR REPLACE FUNCTION public.resolve_ai_analysis_carpet_id()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    item_carpet_id BIGINT;
BEGIN
    IF NEW.order_item_id IS NOT NULL THEN
        SELECT oi.carpet_id
        INTO item_carpet_id
        FROM public.order_items AS oi
        WHERE oi.id = NEW.order_item_id;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'AI analizi için sipariş halısı bulunamadı.';
        END IF;

        IF NEW.carpet_id IS NULL THEN
            NEW.carpet_id := item_carpet_id;
        ELSIF NEW.carpet_id <> item_carpet_id THEN
            RAISE EXCEPTION 'AI analizinin halısı sipariş halısıyla eşleşmiyor.';
        END IF;
    ELSIF NEW.carpet_id IS NULL THEN
        RAISE EXCEPTION 'Siparişsiz AI analizi için carpet_id gereklidir.';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER ai_analyses_resolve_carpet_id
BEFORE INSERT OR UPDATE OF order_item_id, carpet_id
ON public.ai_analyses
FOR EACH ROW
EXECUTE FUNCTION public.resolve_ai_analysis_carpet_id();

-- Sipariş öncesi izinler halı kartına bağlanır; her karar ayrı ve değiştirilemez.
CREATE TABLE public.carpet_media_consents (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    carpet_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    consent_type VARCHAR(30) NOT NULL,
    decision VARCHAR(20) NOT NULL,
    consent_version VARCHAR(30) NOT NULL,
    consent_text TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT carpet_media_consents_carpet_customer_fk
        FOREIGN KEY (carpet_id, customer_id)
        REFERENCES public.carpets (id, customer_id)
        ON DELETE RESTRICT,
    CONSTRAINT carpet_media_consents_type_check
        CHECK (consent_type IN ('photo_storage', 'ai_analysis')),
    CONSTRAINT carpet_media_consents_decision_check
        CHECK (decision IN ('granted', 'withdrawn')),
    CONSTRAINT carpet_media_consents_version_check
        CHECK (char_length(trim(consent_version)) > 0),
    CONSTRAINT carpet_media_consents_text_check
        CHECK (char_length(trim(consent_text)) > 0)
);

CREATE INDEX carpet_media_consents_latest_idx
    ON public.carpet_media_consents
       (carpet_id, consent_type, recorded_at DESC, id DESC);

CREATE OR REPLACE FUNCTION public.protect_carpet_media_consent_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'Halı medya izin geçmişi değiştirilemez veya silinemez; yeni karar kaydı ekleyin.';
END;
$$;

CREATE TRIGGER carpet_media_consents_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE
ON public.carpet_media_consents
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_carpet_media_consent_history();

-- Müşterinin kabul ettiği/düzelttiği kart bilgilerini sürüm geçmişinde saklar.
ALTER TABLE public.carpets
    ADD COLUMN has_stains BOOLEAN;

CREATE TABLE public.carpet_profile_versions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    carpet_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    version_number INTEGER NOT NULL,
    source_ai_analysis_id BIGINT,
    saved_by BIGINT NOT NULL,
    name VARCHAR(100) NOT NULL,
    carpet_type_id BIGINT,
    color VARCHAR(100),
    description TEXT,
    length_m NUMERIC(8, 3),
    width_m NUMERIC(8, 3),
    has_stains BOOLEAN,
    saved_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT carpet_profile_versions_carpet_customer_fk
        FOREIGN KEY (carpet_id, customer_id)
        REFERENCES public.carpets (id, customer_id)
        ON DELETE RESTRICT,
    CONSTRAINT carpet_profile_versions_saved_by_fk
        FOREIGN KEY (saved_by)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,
    CONSTRAINT carpet_profile_versions_type_fk
        FOREIGN KEY (carpet_type_id)
        REFERENCES public.carpet_types (id)
        ON DELETE RESTRICT,
    CONSTRAINT carpet_profile_versions_analysis_fk
        FOREIGN KEY (source_ai_analysis_id, carpet_id)
        REFERENCES public.ai_analyses (id, carpet_id)
        ON DELETE RESTRICT,
    CONSTRAINT carpet_profile_versions_number_unique
        UNIQUE (carpet_id, version_number),
    CONSTRAINT carpet_profile_versions_number_check
        CHECK (version_number > 0),
    CONSTRAINT carpet_profile_versions_owner_check
        CHECK (saved_by = customer_id),
    CONSTRAINT carpet_profile_versions_name_check
        CHECK (char_length(trim(name)) > 0),
    CONSTRAINT carpet_profile_versions_dimensions_check
        CHECK (
            (length_m IS NULL AND width_m IS NULL)
            OR (
                length_m IS NOT NULL AND width_m IS NOT NULL
                AND length_m > 0 AND width_m > 0
                AND length_m < 'Infinity'::NUMERIC
                AND width_m < 'Infinity'::NUMERIC
            )
        )
);

CREATE INDEX carpet_profile_versions_history_idx
    ON public.carpet_profile_versions (carpet_id, version_number DESC);

CREATE OR REPLACE FUNCTION public.protect_carpet_profile_version_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'Halı kartı sürüm geçmişi değiştirilemez veya silinemez; yeni sürüm ekleyin.';
END;
$$;

CREATE TRIGGER carpet_profile_versions_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE
ON public.carpet_profile_versions
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_carpet_profile_version_history();

-- Her yeni kart sürümü, carpets tablosundaki güncel kart bilgisini de yeniler.
CREATE OR REPLACE FUNCTION public.apply_carpet_profile_version()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    current_customer_id BIGINT;
    expected_version INTEGER;
    source_status VARCHAR(20);
BEGIN
    SELECT c.customer_id
    INTO current_customer_id
    FROM public.carpets AS c
    WHERE c.id = NEW.carpet_id
    FOR UPDATE;

    IF NOT FOUND OR current_customer_id <> NEW.customer_id THEN
        RAISE EXCEPTION 'Halı kartı bu müşteriye ait değil.';
    END IF;

    SELECT COALESCE(MAX(v.version_number), 0) + 1
    INTO expected_version
    FROM public.carpet_profile_versions AS v
    WHERE v.carpet_id = NEW.carpet_id;

    IF NEW.version_number <> expected_version THEN
        RAISE EXCEPTION 'Yeni halı kartı sürüm numarası % olmalıdır.', expected_version;
    END IF;

    IF NEW.source_ai_analysis_id IS NOT NULL THEN
        SELECT aa.status
        INTO source_status
        FROM public.ai_analyses AS aa
        WHERE aa.id = NEW.source_ai_analysis_id
          AND aa.carpet_id = NEW.carpet_id;

        IF source_status IS DISTINCT FROM 'succeeded' THEN
            RAISE EXCEPTION 'Kart sürümü yalnızca başarılı bir AI analizine bağlanabilir.';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER carpet_profile_versions_validate
BEFORE INSERT ON public.carpet_profile_versions
FOR EACH ROW
EXECUTE FUNCTION public.apply_carpet_profile_version();

CREATE OR REPLACE FUNCTION public.update_carpet_from_profile_version()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE public.carpets
    SET name = NEW.name,
        carpet_type_id = NEW.carpet_type_id,
        color = NEW.color,
        description = NEW.description,
        length_m = NEW.length_m,
        width_m = NEW.width_m,
        has_stains = NEW.has_stains
    WHERE id = NEW.carpet_id;

    RETURN NEW;
END;
$$;

CREATE TRIGGER carpet_profile_versions_update_carpet
AFTER INSERT ON public.carpet_profile_versions
FOR EACH ROW
EXECUTE FUNCTION public.update_carpet_from_profile_version();

-- Halı kartı fotoğrafı için sipariş yoksa halı kartındaki güncel fotoğraf izni gerekir.
CREATE OR REPLACE FUNCTION public.guard_carpet_photo_storage_consent()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    related_order_id BIGINT;
    related_customer_id BIGINT;
    latest_decision VARCHAR(20);
    file_uploader BIGINT;
BEGIN
    IF NEW.order_item_id IS NULL THEN
        SELECT c.customer_id, mf.uploaded_by
        INTO related_customer_id, file_uploader
        FROM public.carpets AS c
        JOIN public.media_files AS mf ON mf.id = NEW.media_file_id
        WHERE c.id = NEW.carpet_id
        FOR UPDATE OF c;

        IF NOT FOUND OR file_uploader <> related_customer_id THEN
            RAISE EXCEPTION 'Siparişsiz fotoğrafı halı sahibi yüklemelidir.';
        END IF;

        SELECT c.decision
        INTO latest_decision
        FROM public.carpet_media_consents AS c
        WHERE c.carpet_id = NEW.carpet_id
          AND c.customer_id = related_customer_id
          AND c.consent_type = 'photo_storage'
        ORDER BY c.recorded_at DESC, c.id DESC
        LIMIT 1;

        IF latest_decision IS DISTINCT FROM 'granted' THEN
            RAISE EXCEPTION 'Fotoğraf saklamak için halı sahibinin izni gerekir.';
        END IF;

        RETURN NEW;
    END IF;

    SELECT o.id, o.customer_id
    INTO related_order_id, related_customer_id
    FROM public.order_items AS oi
    JOIN public.orders AS o ON o.id = oi.order_id
    WHERE oi.id = NEW.order_item_id
    FOR UPDATE OF o;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Fotoğraf için sipariş ve müşteri bulunamadı.';
    END IF;

    SELECT c.decision
    INTO latest_decision
    FROM public.order_media_consents AS c
    WHERE c.order_id = related_order_id
      AND c.customer_id = related_customer_id
      AND c.consent_type = 'photo_storage'
    ORDER BY c.recorded_at DESC, c.id DESC
    LIMIT 1;

    IF latest_decision IS DISTINCT FROM 'granted' THEN
        RAISE EXCEPTION 'Fotoğraf yüklemek için müşterinin fotoğraf saklama izni gereklidir.';
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.guard_ai_analysis_consent()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    related_order_id BIGINT;
    related_customer_id BIGINT;
    latest_decision VARCHAR(20);
BEGIN
    IF NEW.order_item_id IS NULL THEN
        SELECT c.customer_id
        INTO related_customer_id
        FROM public.carpets AS c
        WHERE c.id = NEW.carpet_id
        FOR UPDATE;

        IF NOT FOUND OR NEW.requested_by <> related_customer_id THEN
            RAISE EXCEPTION 'Siparişsiz AI analizini yalnızca halı sahibi başlatabilir.';
        END IF;

        SELECT c.decision
        INTO latest_decision
        FROM public.carpet_media_consents AS c
        WHERE c.carpet_id = NEW.carpet_id
          AND c.customer_id = related_customer_id
          AND c.consent_type = 'ai_analysis'
        ORDER BY c.recorded_at DESC, c.id DESC
        LIMIT 1;

        IF latest_decision IS DISTINCT FROM 'granted' THEN
            RAISE EXCEPTION 'AI analizi için halı sahibinin izni gerekir.';
        END IF;

        RETURN NEW;
    END IF;

    SELECT o.id, o.customer_id
    INTO related_order_id, related_customer_id
    FROM public.order_items AS oi
    JOIN public.orders AS o ON o.id = oi.order_id
    WHERE oi.id = NEW.order_item_id
    FOR UPDATE OF o;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'AI analizi için sipariş ve müşteri bulunamadı.';
    END IF;

    SELECT c.decision
    INTO latest_decision
    FROM public.order_media_consents AS c
    WHERE c.order_id = related_order_id
      AND c.customer_id = related_customer_id
      AND c.consent_type = 'ai_analysis'
    ORDER BY c.recorded_at DESC, c.id DESC
    LIMIT 1;

    IF latest_decision IS DISTINCT FROM 'granted' THEN
        RAISE EXCEPTION 'AI analizi için müşterinin AI analiz izni gereklidir.';
    END IF;

    RETURN NEW;
END;
$$;

COMMIT;

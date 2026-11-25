BEGIN;

-- Kabul edilmiş kesin teklifin dayandığı fiziksel kontrol kanıtlarını sabitler.
-- Kapsam: kontrol sürümü, o sürüme bağlı fotoğraf/leke/hasar kayıtları ve
-- bu kanıtlar arasındaki fotoğraf bağlantıları. Düzeltme gerekiyorsa yeni
-- kontrol sürümü ve yeni kanıt kayıtları kullanılmalıdır.
CREATE OR REPLACE FUNCTION public.guard_accepted_inspection_evidence()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    old_inspection_id BIGINT;
    new_inspection_id BIGINT;
BEGIN
    IF TG_OP <> 'INSERT' THEN
        old_inspection_id := NULLIF(to_jsonb(OLD) ->> 'inspection_id', '')::BIGINT;
    END IF;
    IF TG_OP <> 'DELETE' THEN
        new_inspection_id := NULLIF(to_jsonb(NEW) ->> 'inspection_id', '')::BIGINT;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM public.quote_items qi
        JOIN public.quote_decisions qd
          ON qd.quote_id = qi.quote_id
         AND qd.order_id = qi.order_id
         AND qd.decision = 'accepted'
        WHERE qi.inspection_id IN (old_inspection_id, new_inspection_id)
    ) THEN
        RAISE EXCEPTION
            'Kabul edilmiş teklifte kullanılan kontrol kanıtı değiştirilemez veya silinemez.';
    END IF;

    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS carpet_photos_accepted_evidence_guard
    ON public.carpet_photos;
CREATE TRIGGER carpet_photos_accepted_evidence_guard
BEFORE INSERT OR UPDATE OR DELETE ON public.carpet_photos
FOR EACH ROW EXECUTE FUNCTION public.guard_accepted_inspection_evidence();

DROP TRIGGER IF EXISTS carpet_stains_accepted_evidence_guard
    ON public.carpet_stains;
CREATE TRIGGER carpet_stains_accepted_evidence_guard
BEFORE INSERT OR UPDATE OR DELETE ON public.carpet_stains
FOR EACH ROW EXECUTE FUNCTION public.guard_accepted_inspection_evidence();

DROP TRIGGER IF EXISTS carpet_damages_accepted_evidence_guard
    ON public.carpet_damages;
CREATE TRIGGER carpet_damages_accepted_evidence_guard
BEFORE INSERT OR UPDATE OR DELETE ON public.carpet_damages
FOR EACH ROW EXECUTE FUNCTION public.guard_accepted_inspection_evidence();

-- Kabul edilmiş kontrol fotoğrafının bağlı dosya kaydı da değiştirilemez.
CREATE OR REPLACE FUNCTION public.guard_accepted_evidence_media_file()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    old_media_file_id BIGINT;
    new_media_file_id BIGINT;
BEGIN
    IF TG_OP <> 'INSERT' THEN old_media_file_id := OLD.id; END IF;
    IF TG_OP <> 'DELETE' THEN new_media_file_id := NEW.id; END IF;

    IF EXISTS (
        SELECT 1
        FROM public.carpet_photos cp
        JOIN public.quote_items qi
          ON qi.inspection_id = cp.inspection_id
         AND qi.order_item_id = cp.order_item_id
        JOIN public.quote_decisions qd
          ON qd.quote_id = qi.quote_id
         AND qd.order_id = qi.order_id
         AND qd.decision = 'accepted'
        WHERE cp.media_file_id IN (old_media_file_id, new_media_file_id)
    ) THEN
        RAISE EXCEPTION
            'Kabul edilmiş teklifte kullanılan kanıt dosyasının kaydı değiştirilemez veya silinemez.';
    END IF;

    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS media_files_accepted_evidence_guard
    ON public.media_files;
CREATE TRIGGER media_files_accepted_evidence_guard
BEFORE UPDATE OR DELETE ON public.media_files
FOR EACH ROW EXECUTE FUNCTION public.guard_accepted_evidence_media_file();

-- Fotoğrafın leke/hasar kaydıyla bağlantısı kabul sonrasında eklenemez,
-- değiştirilemez veya kaldırılamaz.
CREATE OR REPLACE FUNCTION public.guard_accepted_evidence_photo_links()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    old_photo_id BIGINT;
    new_photo_id BIGINT;
    old_stain_id BIGINT;
    new_stain_id BIGINT;
    old_damage_id BIGINT;
    new_damage_id BIGINT;
    evidence_is_accepted BOOLEAN := FALSE;
BEGIN
    IF TG_OP <> 'INSERT' THEN
        old_photo_id := OLD.photo_id;
        old_stain_id := OLD.stain_id;
        old_damage_id := OLD.damage_id;
    END IF;
    IF TG_OP <> 'DELETE' THEN
        new_photo_id := NEW.photo_id;
        new_stain_id := NEW.stain_id;
        new_damage_id := NEW.damage_id;
    END IF;

    SELECT EXISTS (
        SELECT 1
        FROM public.carpet_photos cp
        JOIN public.quote_items qi
          ON qi.inspection_id = cp.inspection_id
         AND qi.order_item_id = cp.order_item_id
        JOIN public.quote_decisions qd
          ON qd.quote_id = qi.quote_id
         AND qd.order_id = qi.order_id
         AND qd.decision = 'accepted'
        WHERE cp.id IN (old_photo_id, new_photo_id)
    ) OR EXISTS (
        SELECT 1
        FROM public.carpet_stains cs
        JOIN public.quote_items qi
          ON qi.inspection_id = cs.inspection_id
         AND qi.order_item_id = cs.order_item_id
        JOIN public.quote_decisions qd
          ON qd.quote_id = qi.quote_id
         AND qd.order_id = qi.order_id
         AND qd.decision = 'accepted'
        WHERE cs.id IN (old_stain_id, new_stain_id)
    ) OR EXISTS (
        SELECT 1
        FROM public.carpet_damages cd
        JOIN public.quote_items qi
          ON qi.inspection_id = cd.inspection_id
         AND qi.order_item_id = cd.order_item_id
        JOIN public.quote_decisions qd
          ON qd.quote_id = qi.quote_id
         AND qd.order_id = qi.order_id
         AND qd.decision = 'accepted'
        WHERE cd.id IN (old_damage_id, new_damage_id)
    ) INTO evidence_is_accepted;

    IF evidence_is_accepted THEN
        RAISE EXCEPTION
            'Kabul edilmiş teklifte kullanılan fotoğraf/leke/hasar bağlantısı değiştirilemez.';
    END IF;

    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS carpet_observation_photos_accepted_evidence_guard
    ON public.carpet_observation_photos;
CREATE TRIGGER carpet_observation_photos_accepted_evidence_guard
BEFORE INSERT OR UPDATE OR DELETE ON public.carpet_observation_photos
FOR EACH ROW EXECUTE FUNCTION public.guard_accepted_evidence_photo_links();

COMMIT;

SELECT event_object_table AS tablo, trigger_name AS tetikleyici
FROM information_schema.triggers
WHERE event_object_schema = 'public'
  AND trigger_name IN (
      'carpet_photos_accepted_evidence_guard',
      'carpet_stains_accepted_evidence_guard',
      'carpet_damages_accepted_evidence_guard',
      'media_files_accepted_evidence_guard',
      'carpet_observation_photos_accepted_evidence_guard'
  )
ORDER BY event_object_table, trigger_name;

BEGIN;

CREATE OR REPLACE FUNCTION public.guard_carpet_photo_storage_consent()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    related_order_id BIGINT;
    related_customer_id BIGINT;
    latest_decision VARCHAR(20);
BEGIN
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

DROP TRIGGER IF EXISTS carpet_photos_storage_consent_guard
    ON public.carpet_photos;

CREATE TRIGGER carpet_photos_storage_consent_guard
BEFORE INSERT
ON public.carpet_photos
FOR EACH ROW
EXECUTE FUNCTION public.guard_carpet_photo_storage_consent();

DROP TRIGGER IF EXISTS ai_analyses_consent_guard
    ON public.ai_analyses;

CREATE TRIGGER ai_analyses_consent_guard
BEFORE INSERT
ON public.ai_analyses
FOR EACH ROW
EXECUTE FUNCTION public.guard_ai_analysis_consent();

COMMIT;

SELECT COUNT(DISTINCT trigger_name) AS tetikleyici_sayisi
FROM information_schema.triggers
WHERE event_object_schema = 'public'
  AND trigger_name IN (
      'carpet_photos_storage_consent_guard',
      'ai_analyses_consent_guard'
  );

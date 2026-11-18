BEGIN;

ALTER TABLE order_items
ADD CONSTRAINT order_items_id_order_unique UNIQUE (id, order_id);

CREATE TABLE quote_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    quote_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    order_item_id BIGINT,
    inspection_id BIGINT,
    extra_service_id BIGINT,

    line_type VARCHAR(30) NOT NULL,
    description TEXT NOT NULL,
    pricing_unit VARCHAR(20) NOT NULL,
    quantity NUMERIC(12, 6) NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    line_total NUMERIC(18, 2)
        GENERATED ALWAYS AS (ROUND(quantity * unit_price, 2)) STORED,

    -- Teklif anındaki halı bilgileri.
    carpet_type_name VARCHAR(100),
    length_m NUMERIC(8, 3),
    width_m NUMERIC(8, 3),
    sqm NUMERIC(16, 6)
        GENERATED ALWAYS AS (length_m * width_m) STORED,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (quote_id, order_id)
        REFERENCES quotes (id, order_id) ON DELETE RESTRICT,
    FOREIGN KEY (order_item_id, order_id)
        REFERENCES order_items (id, order_id) ON DELETE RESTRICT,
    FOREIGN KEY (inspection_id, order_item_id)
        REFERENCES carpet_inspections (id, order_item_id) ON DELETE RESTRICT,
    FOREIGN KEY (extra_service_id)
        REFERENCES extra_services (id) ON DELETE RESTRICT,

    CHECK (CHAR_LENGTH(TRIM(description)) > 0),
    CHECK (quantity > 0 AND quantity <> 'NaN'::NUMERIC),
    CHECK (unit_price >= 0 AND unit_price <> 'NaN'::NUMERIC),
    CHECK (pricing_unit IN ('per_sqm', 'per_carpet', 'per_stain', 'fixed')),
    CHECK (pricing_unit NOT IN ('per_carpet', 'fixed') OR quantity = 1),
    CHECK (
        (length_m IS NULL AND width_m IS NULL)
        OR (length_m IS NOT NULL AND width_m IS NOT NULL
            AND length_m > 0 AND width_m > 0
            AND length_m <> 'NaN'::NUMERIC AND width_m <> 'NaN'::NUMERIC)
    ),
    CHECK (
        (line_type = 'washing' AND order_item_id IS NOT NULL
            AND extra_service_id IS NULL AND pricing_unit = 'per_sqm')
        OR (line_type = 'stain_treatment' AND order_item_id IS NOT NULL
            AND extra_service_id IS NULL)
        OR (line_type = 'extra_service' AND order_item_id IS NOT NULL
            AND extra_service_id IS NOT NULL)
        OR (line_type IN ('pickup_fee', 'delivery_fee', 'return_fee', 'minimum_adjustment')
            AND order_item_id IS NULL AND inspection_id IS NULL
            AND extra_service_id IS NULL AND pricing_unit = 'fixed')
    )
);

CREATE INDEX quote_items_quote_idx ON quote_items (quote_id, order_id);
CREATE INDEX quote_items_order_item_idx ON quote_items (order_item_id, order_id);
CREATE INDEX quote_items_inspection_idx ON quote_items (inspection_id, order_item_id);
CREATE INDEX quote_items_service_idx ON quote_items (extra_service_id);

CREATE UNIQUE INDEX quote_items_washing_unique
    ON quote_items (quote_id, order_item_id) WHERE line_type = 'washing';

CREATE UNIQUE INDEX quote_items_extra_service_unique
    ON quote_items (quote_id, order_item_id, extra_service_id)
    WHERE line_type = 'extra_service';

CREATE UNIQUE INDEX quote_items_order_fee_unique
    ON quote_items (quote_id, line_type) WHERE order_item_id IS NULL;

-- Kalem düzenleme ve teklifi gönderme işlemleri aynı teklif kilidini kullanır.
CREATE FUNCTION guard_quote_items()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    parent_status TEXT;
    parent_type TEXT;
    target_quote_id BIGINT;
BEGIN
    IF TG_OP = 'UPDATE' AND NEW.quote_id <> OLD.quote_id THEN
        RAISE EXCEPTION 'Kalem başka teklife taşınamaz.';
    END IF;

    IF TG_OP = 'DELETE' THEN
        target_quote_id := OLD.quote_id;
    ELSE
        target_quote_id := NEW.quote_id;
    END IF;

    SELECT status, quote_type INTO parent_status, parent_type
    FROM public.quotes WHERE id = target_quote_id FOR UPDATE;

    IF parent_status IS DISTINCT FROM 'draft' THEN
        RAISE EXCEPTION 'Kalemler yalnızca taslak teklifte düzenlenebilir.';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;

    IF NEW.order_item_id IS NOT NULL THEN
        IF parent_type = 'final' THEN
            IF NEW.inspection_id IS NULL THEN
                RAISE EXCEPTION 'Kesin teklif kalemi fiziksel kontrole bağlanmalıdır.';
            END IF;
            SELECT t.name, i.length_m, i.width_m
            INTO NEW.carpet_type_name, NEW.length_m, NEW.width_m
            FROM public.carpet_inspections i
            JOIN public.carpet_types t ON t.id = i.carpet_type_id
            WHERE i.id = NEW.inspection_id AND i.order_item_id = NEW.order_item_id;
            IF NOT FOUND THEN RAISE EXCEPTION 'Fiziksel kontrol halıyla eşleşmiyor.'; END IF;
        ELSE
            IF NEW.inspection_id IS NOT NULL THEN
                RAISE EXCEPTION 'Ön fiyat müşteri beyanına dayanmalıdır.';
            END IF;
            SELECT t.name, oi.declared_length_m, oi.declared_width_m
            INTO NEW.carpet_type_name, NEW.length_m, NEW.width_m
            FROM public.order_items oi
            LEFT JOIN public.carpet_types t ON t.id = oi.declared_carpet_type_id
            WHERE oi.id = NEW.order_item_id;
        END IF;
    ELSE
        NEW.carpet_type_name := NULL;
        NEW.length_m := NULL;
        NEW.width_m := NULL;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER quote_items_guard_trigger
BEFORE INSERT OR UPDATE OR DELETE ON quote_items
FOR EACH ROW EXECUTE FUNCTION guard_quote_items();

CREATE FUNCTION guard_published_quote()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'draft' THEN
            RAISE EXCEPTION 'Yeni teklif önce taslak olarak oluşturulmalıdır.';
        END IF;
        RETURN NEW;
    END IF;

    IF TG_OP = 'DELETE' THEN
        IF OLD.status <> 'draft' THEN
            RAISE EXCEPTION 'Gönderilmiş veya geri çekilmiş teklif silinemez.';
        END IF;
        RETURN OLD;
    END IF;

    IF OLD.status <> 'draft' THEN
        IF OLD.status = 'sent' AND NEW.status = 'withdrawn' THEN
            IF (to_jsonb(NEW) - ARRAY['status', 'withdrawn_at', 'updated_at'])
                IS DISTINCT FROM
               (to_jsonb(OLD) - ARRAY['status', 'withdrawn_at', 'updated_at']) THEN
                RAISE EXCEPTION 'Gönderilmiş teklifin içeriği değiştirilemez.';
            END IF;
        ELSIF (to_jsonb(NEW) - 'updated_at')
            IS DISTINCT FROM (to_jsonb(OLD) - 'updated_at') THEN
            RAISE EXCEPTION 'Gönderilmiş teklif değiştirilemez veya taslağa döndürülemez.';
        END IF;
    END IF;

    IF (NEW.quote_type, NEW.order_id) IS DISTINCT FROM (OLD.quote_type, OLD.order_id)
       AND EXISTS (SELECT 1 FROM public.quote_items WHERE quote_id = OLD.id) THEN
        RAISE EXCEPTION 'Kalemleri olan teklifin türü veya siparişi değiştirilemez.';
    END IF;

    IF NEW.status = 'sent' AND OLD.status = 'draft'
       AND NOT EXISTS (SELECT 1 FROM public.quote_items WHERE quote_id = OLD.id) THEN
        RAISE EXCEPTION 'Boş teklif gönderilemez.';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER quotes_protect_trigger
BEFORE INSERT OR UPDATE OR DELETE ON quotes
FOR EACH ROW EXECUTE FUNCTION guard_published_quote();

-- Kalemler değiştikçe toplam otomatik olarak sorgudan hesaplanır.
CREATE VIEW quote_totals AS
SELECT q.id AS quote_id, q.order_id, q.currency,
       COALESCE(SUM(qi.line_total), 0) AS total_amount
FROM quotes q
LEFT JOIN quote_items qi ON qi.quote_id = q.id
GROUP BY q.id, q.order_id, q.currency;

COMMIT;

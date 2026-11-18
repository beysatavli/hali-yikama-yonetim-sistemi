-- Tek tek kurulum: önce 01-20 dosyaları uygulanmış olmalıdır.
BEGIN;

CREATE TABLE carpet_stains (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_item_id BIGINT NOT NULL,
    stain_type_id BIGINT NOT NULL,
    reported_by BIGINT NOT NULL,

    source VARCHAR(20) NOT NULL,
    inspection_id BIGINT,
    supersedes_id BIGINT,

    custom_type_name VARCHAR(150),
    quantity INTEGER NOT NULL DEFAULT 1,
    severity VARCHAR(20),
    position_description TEXT,
    age_description TEXT,
    previous_treatment TEXT,
    description TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT carpet_stains_item_fk
        FOREIGN KEY (order_item_id)
        REFERENCES order_items (id) ON DELETE RESTRICT,

    CONSTRAINT carpet_stains_type_fk
        FOREIGN KEY (stain_type_id)
        REFERENCES stain_types (id) ON DELETE RESTRICT,

    CONSTRAINT carpet_stains_reporter_fk
        FOREIGN KEY (reported_by)
        REFERENCES users (id) ON DELETE RESTRICT,

    CONSTRAINT carpet_stains_inspection_fk
        FOREIGN KEY (inspection_id, order_item_id)
        REFERENCES carpet_inspections (id, order_item_id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_stains_id_item_unique
        UNIQUE (id, order_item_id),

    CONSTRAINT carpet_stains_supersedes_fk
        FOREIGN KEY (supersedes_id, order_item_id)
        REFERENCES carpet_stains (id, order_item_id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_stains_supersedes_unique UNIQUE (supersedes_id),

    CONSTRAINT carpet_stains_supersedes_check
        CHECK (supersedes_id IS NULL OR supersedes_id <> id),

    CONSTRAINT carpet_stains_source_check
        CHECK (
            (source = 'customer' AND inspection_id IS NULL)
            OR (source = 'facility' AND inspection_id IS NOT NULL)
        ),

    CONSTRAINT carpet_stains_quantity_check CHECK (quantity > 0),

    CONSTRAINT carpet_stains_severity_check
        CHECK (severity IN ('light', 'medium', 'heavy', 'unknown')),

    CONSTRAINT carpet_stains_custom_name_check
        CHECK (
            custom_type_name IS NULL
            OR CHAR_LENGTH(TRIM(custom_type_name)) > 0
        )
);

CREATE INDEX carpet_stains_item_idx ON carpet_stains (order_item_id);
CREATE INDEX carpet_stains_type_idx ON carpet_stains (stain_type_id);
CREATE INDEX carpet_stains_reporter_idx ON carpet_stains (reported_by);
CREATE INDEX carpet_stains_inspection_idx
    ON carpet_stains (inspection_id, order_item_id);

CREATE FUNCTION validate_carpet_stain()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    expected_author BIGINT;
    type_code TEXT;
    needs_description BOOLEAN;
    previous_source TEXT;
BEGIN
    IF NEW.source = 'customer' THEN
        SELECT customer_id INTO expected_author
        FROM public.order_items WHERE id = NEW.order_item_id;
    ELSIF NEW.source = 'facility' THEN
        SELECT inspected_by INTO expected_author
        FROM public.carpet_inspections
        WHERE id = NEW.inspection_id
          AND order_item_id = NEW.order_item_id;
    END IF;

    IF expected_author IS NULL OR expected_author <> NEW.reported_by THEN
        RAISE EXCEPTION 'Leke kaydının yazarı müşteri veya kontrol kaydıyla eşleşmiyor.';
    END IF;

    SELECT code, requires_description INTO type_code, needs_description
    FROM public.stain_types WHERE id = NEW.stain_type_id;

    IF type_code = 'other' AND NULLIF(TRIM(NEW.custom_type_name), '') IS NULL THEN
        RAISE EXCEPTION 'Diğer seçeneği için manuel leke adı girilmelidir.';
    END IF;

    IF needs_description AND
       COALESCE(NULLIF(TRIM(NEW.custom_type_name), ''),
                NULLIF(TRIM(NEW.description), '')) IS NULL THEN
        RAISE EXCEPTION 'Bu leke türü için açıklama girilmelidir.';
    END IF;

    IF NEW.supersedes_id IS NOT NULL THEN
        SELECT source INTO previous_source FROM public.carpet_stains
        WHERE id = NEW.supersedes_id AND order_item_id = NEW.order_item_id;

        IF previous_source IS NULL OR previous_source <> NEW.source THEN
            RAISE EXCEPTION 'Düzeltme aynı halıya ve aynı beyan kaynağına ait olmalıdır.';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER carpet_stains_validate_trigger
BEFORE INSERT ON carpet_stains
FOR EACH ROW EXECUTE FUNCTION validate_carpet_stain();

CREATE FUNCTION protect_carpet_stain_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'Leke kaydı değiştirilemez veya silinemez. Düzeltme için yeni kayıt ekleyin.';
END;
$$;

CREATE TRIGGER carpet_stains_history_trigger
BEFORE UPDATE OR DELETE ON carpet_stains
FOR EACH ROW EXECUTE FUNCTION protect_carpet_stain_history();

COMMIT;

-- Tek tek kurulum: önceki numaralı dosyalardan sonra çalıştırın.
BEGIN;

CREATE TABLE carpet_damages (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_item_id BIGINT NOT NULL,
    reported_by BIGINT NOT NULL,
    source VARCHAR(20) NOT NULL,
    inspection_id BIGINT,
    supersedes_id BIGINT,

    damage_type VARCHAR(30) NOT NULL,
    severity VARCHAR(20),
    position_description TEXT,
    description TEXT NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT carpet_damages_item_fk
        FOREIGN KEY (order_item_id)
        REFERENCES order_items (id) ON DELETE RESTRICT,

    CONSTRAINT carpet_damages_reporter_fk
        FOREIGN KEY (reported_by)
        REFERENCES users (id) ON DELETE RESTRICT,

    CONSTRAINT carpet_damages_inspection_fk
        FOREIGN KEY (inspection_id, order_item_id)
        REFERENCES carpet_inspections (id, order_item_id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_damages_id_item_unique
        UNIQUE (id, order_item_id),

    CONSTRAINT carpet_damages_supersedes_fk
        FOREIGN KEY (supersedes_id, order_item_id)
        REFERENCES carpet_damages (id, order_item_id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_damages_supersedes_unique UNIQUE (supersedes_id),

    CONSTRAINT carpet_damages_supersedes_check
        CHECK (supersedes_id IS NULL OR supersedes_id <> id),

    CONSTRAINT carpet_damages_source_check
        CHECK (
            (source = 'customer' AND inspection_id IS NULL)
            OR (source = 'facility' AND inspection_id IS NOT NULL)
        ),

    CONSTRAINT carpet_damages_type_check
        CHECK (
            damage_type IN (
                'tear', 'unravelling', 'burn', 'color_fading',
                'fringe_problem', 'deformation', 'other'
            )
        ),

    CONSTRAINT carpet_damages_severity_check
        CHECK (severity IN ('light', 'medium', 'heavy', 'unknown')),

    CONSTRAINT carpet_damages_description_check
        CHECK (CHAR_LENGTH(TRIM(description)) > 0)
);

CREATE INDEX carpet_damages_item_idx
    ON carpet_damages (order_item_id);

CREATE INDEX carpet_damages_reporter_idx
    ON carpet_damages (reported_by);

CREATE INDEX carpet_damages_inspection_idx
    ON carpet_damages (inspection_id, order_item_id);

CREATE FUNCTION validate_carpet_damage()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    expected_author BIGINT;
    previous_source TEXT;
BEGIN
    IF NEW.source = 'customer' THEN
        SELECT customer_id INTO expected_author
        FROM public.order_items
        WHERE id = NEW.order_item_id;

    ELSIF NEW.source = 'facility' THEN
        SELECT inspected_by INTO expected_author
        FROM public.carpet_inspections
        WHERE id = NEW.inspection_id
          AND order_item_id = NEW.order_item_id;
    END IF;

    IF expected_author IS NULL
       OR expected_author <> NEW.reported_by THEN
        RAISE EXCEPTION
            'Hasar kaydının yazarı müşteri veya kontrol kaydıyla eşleşmiyor.';
    END IF;

    IF NEW.supersedes_id IS NOT NULL THEN
        SELECT source INTO previous_source
        FROM public.carpet_damages
        WHERE id = NEW.supersedes_id
          AND order_item_id = NEW.order_item_id;

        IF previous_source IS NULL
           OR previous_source <> NEW.source THEN
            RAISE EXCEPTION
                'Düzeltme aynı halıya ve aynı beyan kaynağına ait olmalıdır.';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER carpet_damages_validate_trigger
BEFORE INSERT ON carpet_damages
FOR EACH ROW
EXECUTE FUNCTION validate_carpet_damage();

CREATE FUNCTION protect_carpet_damage_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'Hasar kaydı değiştirilemez veya silinemez. Düzeltme için yeni kayıt ekleyin.';
END;
$$;

CREATE TRIGGER carpet_damages_history_trigger
BEFORE UPDATE OR DELETE ON carpet_damages
FOR EACH ROW
EXECUTE FUNCTION protect_carpet_damage_history();

COMMIT;

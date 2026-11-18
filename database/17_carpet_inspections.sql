BEGIN;

-- Siparişteki bir halının tesis kontrolü.
CREATE TABLE carpet_inspections (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_item_id BIGINT NOT NULL,
    inspected_by BIGINT NOT NULL,

    version_number INTEGER NOT NULL DEFAULT 1,
    carpet_type_id BIGINT NOT NULL,

    length_m NUMERIC(8, 3) NOT NULL,
    width_m NUMERIC(8, 3) NOT NULL,

    sqm NUMERIC(16, 6)
        GENERATED ALWAYS AS (length_m * width_m) STORED,

    has_stains BOOLEAN NOT NULL,
    condition_description TEXT,
    inspection_note TEXT,

    inspected_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT carpet_inspections_item_fk
        FOREIGN KEY (order_item_id)
        REFERENCES order_items (id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_inspections_inspector_fk
        FOREIGN KEY (inspected_by)
        REFERENCES users (id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_inspections_type_fk
        FOREIGN KEY (carpet_type_id)
        REFERENCES carpet_types (id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_inspections_item_version_unique
        UNIQUE (order_item_id, version_number),

    CONSTRAINT carpet_inspections_version_check
        CHECK (version_number > 0),

    CONSTRAINT carpet_inspections_dimensions_check
        CHECK (length_m > 0 AND width_m > 0)
);

CREATE INDEX carpet_inspections_inspected_by_idx
    ON carpet_inspections (inspected_by);

CREATE INDEX carpet_inspections_carpet_type_id_idx
    ON carpet_inspections (carpet_type_id);

-- Kontrol geçmişini korur; düzeltmeler yeni sürüm olarak eklenir.
CREATE FUNCTION protect_carpet_inspection_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'Kontrol kaydı değiştirilemez veya silinemez. Yeni sürüm ekleyin.';
END;
$$;

CREATE TRIGGER carpet_inspections_history_trigger
BEFORE UPDATE OR DELETE ON carpet_inspections
FOR EACH ROW
EXECUTE FUNCTION protect_carpet_inspection_history();

COMMIT;

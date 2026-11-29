BEGIN;

-- Halının sahibiyle birlikte referans verilebilmesini sağlar.
ALTER TABLE carpets
ADD CONSTRAINT carpets_id_customer_unique
    UNIQUE (id, customer_id);

CREATE TABLE order_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_id BIGINT NOT NULL,
    carpet_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,

    -- Bu halının bu siparişteki QR/barkod kimliği.
    tracking_code UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,

    -- Müşterinin sipariş anındaki beyanı.
    declared_name VARCHAR(100) NOT NULL,
    declared_carpet_type_id BIGINT,
    declared_color VARCHAR(100),

    declared_length_m NUMERIC(8, 3),
    declared_width_m NUMERIC(8, 3),

    declared_sqm NUMERIC(16, 6)
        GENERATED ALWAYS AS (
            declared_length_m * declared_width_m
        ) STORED,

    -- NULL: henüz belirtilmedi, TRUE: var, FALSE: yok.
    declared_has_stains BOOLEAN,
    declared_condition_description TEXT,
    customer_note TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT order_items_order_customer_fk
        FOREIGN KEY (order_id, customer_id)
        REFERENCES orders (id, customer_id)
        ON DELETE RESTRICT,

    CONSTRAINT order_items_carpet_customer_fk
        FOREIGN KEY (carpet_id, customer_id)
        REFERENCES carpets (id, customer_id)
        ON DELETE RESTRICT,

    CONSTRAINT order_items_declared_type_fk
        FOREIGN KEY (declared_carpet_type_id)
        REFERENCES carpet_types (id)
        ON DELETE RESTRICT,

    CONSTRAINT order_items_order_carpet_unique
        UNIQUE (order_id, carpet_id),

    CONSTRAINT order_items_declared_name_check
        CHECK (CHAR_LENGTH(TRIM(declared_name)) > 0),

    CONSTRAINT order_items_declared_dimensions_check
        CHECK (
            (
                declared_length_m IS NULL
                AND declared_width_m IS NULL
            )
            OR
            (
                declared_length_m IS NOT NULL
                AND declared_width_m IS NOT NULL
                AND declared_length_m > 0
                AND declared_width_m > 0
            )
        )
);

CREATE INDEX order_items_carpet_customer_idx
    ON order_items (carpet_id, customer_id);

CREATE INDEX order_items_declared_type_idx
    ON order_items (declared_carpet_type_id);

CREATE FUNCTION set_order_items_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER order_items_updated_at_trigger
BEFORE UPDATE ON order_items
FOR EACH ROW
EXECUTE FUNCTION set_order_items_updated_at();

COMMIT;

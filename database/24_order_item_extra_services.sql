BEGIN;

-- Siparişteki her halı için müşterinin talep ettiği ek hizmetler.
CREATE TABLE order_item_extra_services (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_item_id BIGINT NOT NULL,
    extra_service_id BIGINT NOT NULL,
    customer_note TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT order_item_extra_services_item_fk
        FOREIGN KEY (order_item_id)
        REFERENCES order_items (id)
        ON DELETE RESTRICT,

    CONSTRAINT order_item_extra_services_service_fk
        FOREIGN KEY (extra_service_id)
        REFERENCES extra_services (id)
        ON DELETE RESTRICT,

    CONSTRAINT order_item_extra_services_unique
        UNIQUE (order_item_id, extra_service_id),

    CONSTRAINT order_item_extra_services_note_check
        CHECK (
            customer_note IS NULL
            OR CHAR_LENGTH(TRIM(customer_note)) > 0
        )
);

CREATE INDEX order_item_extra_services_service_idx
    ON order_item_extra_services (extra_service_id);

CREATE FUNCTION set_order_item_extra_services_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER order_item_extra_services_updated_at_trigger
BEFORE UPDATE ON order_item_extra_services
FOR EACH ROW
EXECUTE FUNCTION set_order_item_extra_services_updated_at();

COMMIT;

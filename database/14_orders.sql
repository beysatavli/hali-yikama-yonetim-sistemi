BEGIN;

CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_number VARCHAR(40) NOT NULL UNIQUE
        DEFAULT ('SIP-' || UPPER(REPLACE(gen_random_uuid()::TEXT, '-', ''))),

    customer_id BIGINT NOT NULL,
    vendor_id BIGINT NOT NULL,

    status VARCHAR(40) NOT NULL DEFAULT 'pending',
    customer_note TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT orders_customer_fk
        FOREIGN KEY (customer_id)
        REFERENCES users (id)
        ON DELETE RESTRICT,

    CONSTRAINT orders_vendor_fk
        FOREIGN KEY (vendor_id)
        REFERENCES vendors (id)
        ON DELETE RESTRICT,

    -- Sipariş kalemlerinde müşteri tutarlılığını kontrol etmek için.
    CONSTRAINT orders_id_customer_unique
        UNIQUE (id, customer_id),

    CONSTRAINT orders_status_check
        CHECK (
            status IN (
                'pending',
                'pickup_scheduled',
                'picked_up',
                'at_facility',
                'under_inspection',
                'awaiting_price_approval',
                'price_rejected',
                'return_scheduled',
                'returning',
                'returned',
                'awaiting_payment',
                'paid',
                'washing',
                'stain_treatment',
                'washed',
                'drying',
                'quality_control',
                'rework',
                'packaged',
                'ready_for_delivery',
                'out_for_delivery',
                'delivered',
                'cancelled'
            )
        )
);

CREATE INDEX orders_customer_id_idx
    ON orders (customer_id);

CREATE INDEX orders_vendor_status_idx
    ON orders (vendor_id, status);

CREATE INDEX orders_created_at_idx
    ON orders (created_at);

CREATE FUNCTION set_orders_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER orders_updated_at_trigger
BEFORE UPDATE ON orders
FOR EACH ROW
EXECUTE FUNCTION set_orders_updated_at();

COMMIT;

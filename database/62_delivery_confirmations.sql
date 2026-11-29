BEGIN;

-- Bir taşıma görevi kapsamında bir halının müşteriye veya yetkili alıcıya
-- teslim edildiğini ya da müşteriye geri bırakıldığını kaydeder.
CREATE TABLE public.delivery_confirmations (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    confirmation_code UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,

    transport_task_id BIGINT NOT NULL,
    order_item_id BIGINT NOT NULL,
    delivery_type VARCHAR(20) NOT NULL,
    confirmation_method VARCHAR(30) NOT NULL,

    recipient_name VARCHAR(150) NOT NULL,
    recipient_user_id BIGINT,
    proof_reference TEXT NOT NULL,
    notes TEXT,
    confirmed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT delivery_confirmations_task_fk
        FOREIGN KEY (transport_task_id)
        REFERENCES public.transport_tasks (id)
        ON DELETE RESTRICT,

    CONSTRAINT delivery_confirmations_item_fk
        FOREIGN KEY (order_item_id)
        REFERENCES public.order_items (id)
        ON DELETE RESTRICT,

    CONSTRAINT delivery_confirmations_recipient_fk
        FOREIGN KEY (recipient_user_id)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CONSTRAINT delivery_confirmations_type_check
        CHECK (delivery_type IN ('delivery', 'return')),

    CONSTRAINT delivery_confirmations_method_check
        CHECK (
            confirmation_method IN (
                'otp',
                'qr',
                'digital_signature'
            )
        ),

    CONSTRAINT delivery_confirmations_recipient_name_check
        CHECK (CHAR_LENGTH(TRIM(recipient_name)) > 0),

    CONSTRAINT delivery_confirmations_proof_reference_check
        CHECK (CHAR_LENGTH(TRIM(proof_reference)) > 0),

    CONSTRAINT delivery_confirmations_notes_check
        CHECK (notes IS NULL OR CHAR_LENGTH(TRIM(notes)) > 0),

    CONSTRAINT delivery_confirmations_task_item_unique
        UNIQUE (transport_task_id, order_item_id)
);

CREATE INDEX delivery_confirmations_item_date_idx
    ON public.delivery_confirmations (order_item_id, confirmed_at DESC);

CREATE OR REPLACE FUNCTION public.validate_delivery_confirmation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    task_status VARCHAR(20);
    appointment_order_id BIGINT;
    appointment_type VARCHAR(20);
    item_order_id BIGINT;
    order_customer_id BIGINT;
BEGIN
    SELECT t.status, a.order_id, a.appointment_type
      INTO task_status, appointment_order_id, appointment_type
    FROM public.transport_tasks AS t
    JOIN public.appointments AS a
      ON a.id = t.appointment_id
     AND a.vendor_id = t.vendor_id
    WHERE t.id = NEW.transport_task_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Taşıma görevi veya bağlı randevu bulunamadı.';
    END IF;

    SELECT oi.order_id
      INTO item_order_id
    FROM public.order_items AS oi
    WHERE oi.id = NEW.order_item_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Sipariş halısı bulunamadı.';
    END IF;

    IF appointment_order_id <> item_order_id THEN
        RAISE EXCEPTION 'Teslimat görevi ve halı aynı siparişe ait olmalıdır.';
    END IF;

    IF appointment_type <> NEW.delivery_type THEN
        RAISE EXCEPTION 'Teslimat türü, randevu türüyle eşleşmelidir.';
    END IF;

    IF task_status <> 'in_progress' THEN
        RAISE EXCEPTION 'Teslimat doğrulaması için taşıma görevi in_progress olmalıdır.';
    END IF;

    IF NEW.recipient_user_id IS NOT NULL THEN
        SELECT o.customer_id
          INTO order_customer_id
        FROM public.orders AS o
        WHERE o.id = item_order_id;

        IF NEW.recipient_user_id <> order_customer_id THEN
            RAISE EXCEPTION 'Alıcı kullanıcı bu siparişin müşterisi olmalıdır.';
        END IF;
    END IF;

    NEW.confirmed_at := clock_timestamp();
    RETURN NEW;
END;
$$;

CREATE TRIGGER delivery_confirmations_validate
BEFORE INSERT
ON public.delivery_confirmations
FOR EACH ROW
EXECUTE FUNCTION public.validate_delivery_confirmation();

-- Teslimat kanıtı değiştirilemez veya silinemez.
CREATE OR REPLACE FUNCTION public.protect_delivery_confirmation_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'Teslimat doğrulama kaydı değiştirilemez veya silinemez.';
END;
$$;

CREATE TRIGGER delivery_confirmations_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE
ON public.delivery_confirmations
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_delivery_confirmation_history();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'delivery_confirmations') AS tablo_sayisi,
    (SELECT COUNT(*)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND event_object_table = 'delivery_confirmations'
       AND trigger_name IN (
           'delivery_confirmations_validate',
           'delivery_confirmations_immutable'
       )) AS tetikleyici_sayisi;

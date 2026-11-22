BEGIN;

-- Sipariş durum değişikliklerini sonradan denetlenebilmesi için saklar.
CREATE TABLE IF NOT EXISTS public.order_status_history (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    old_status VARCHAR(40),
    new_status VARCHAR(40) NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT order_status_history_order_fk
        FOREIGN KEY (order_id)
        REFERENCES public.orders (id)
        ON DELETE RESTRICT,

    CONSTRAINT order_status_history_old_status_check
        CHECK (
            old_status IS NULL
            OR old_status IN (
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
        ),

    CONSTRAINT order_status_history_new_status_check
        CHECK (
            new_status IN (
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
        ),

    CONSTRAINT order_status_history_initial_status_check
        CHECK (old_status IS NOT NULL OR new_status = 'pending'),

    CONSTRAINT order_status_history_changed_status_check
        CHECK (old_status IS NULL OR old_status <> new_status)
);

CREATE INDEX IF NOT EXISTS order_status_history_order_idx
    ON public.order_status_history (order_id, changed_at, id);

-- Sipariş oluşturulurken ilk durumu, durum değiştikçe de yeni durumu kaydeder.
CREATE OR REPLACE FUNCTION public.log_order_status_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO public.order_status_history
            (order_id, old_status, new_status)
        VALUES
            (NEW.id, NULL, NEW.status);
    ELSIF NEW.status IS DISTINCT FROM OLD.status THEN
        INSERT INTO public.order_status_history
            (order_id, old_status, new_status)
        VALUES
            (NEW.id, OLD.status, NEW.status);
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.protect_order_status_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Sipariş durum geçmişi değiştirilemez veya silinemez.';
END;
$$;

DROP TRIGGER IF EXISTS orders_status_history_log
    ON public.orders;

CREATE TRIGGER orders_status_history_log
AFTER INSERT OR UPDATE OF status ON public.orders
FOR EACH ROW
EXECUTE FUNCTION public.log_order_status_history();

DROP TRIGGER IF EXISTS order_status_history_immutable
    ON public.order_status_history;

CREATE TRIGGER order_status_history_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE ON public.order_status_history
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_order_status_history();

COMMIT;

-- Kurulan tablo ve tetikleyici sayısını kontrol et.
SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'order_status_history') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name IN (
           'orders_status_history_log',
           'order_status_history_immutable'
       )) AS tetikleyici_sayisi;

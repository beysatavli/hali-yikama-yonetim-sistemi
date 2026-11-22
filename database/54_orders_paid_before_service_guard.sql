BEGIN;

CREATE OR REPLACE FUNCTION public.guard_order_paid_before_service()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    successful_payment_id BIGINT;
    successful_payment_amount NUMERIC(20, 2);
    successful_refund_total NUMERIC(20, 2);
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'pending' THEN
            RAISE EXCEPTION 'Yeni sipariş pending durumunda oluşturulmalıdır.';
        END IF;

        RETURN NEW;
    END IF;

    IF NEW.status IN (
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
        'delivered'
    ) THEN
        SELECT p.id, p.amount
        INTO successful_payment_id, successful_payment_amount
        FROM public.payments AS p
        JOIN public.quote_decisions AS qd
          ON qd.id = p.quote_decision_id
        WHERE p.order_id = NEW.id
          AND qd.order_id = NEW.id
          AND qd.decision = 'accepted'
          AND p.status = 'succeeded'
          AND p.verified_at IS NOT NULL
        FOR UPDATE OF p;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Bu aşamaya geçmek için kabul edilmiş teklif ve doğrulanmış başarılı ödeme gereklidir.';
        END IF;

        SELECT COALESCE(SUM(r.amount), 0)
        INTO successful_refund_total
        FROM public.refunds AS r
        WHERE r.payment_id = successful_payment_id
          AND r.status = 'succeeded';

        IF successful_refund_total >= successful_payment_amount THEN
            RAISE EXCEPTION 'Tamamı iade edilmiş sipariş işleme alınamaz.';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS orders_paid_before_service_guard
    ON public.orders;

CREATE TRIGGER orders_paid_before_service_guard
BEFORE INSERT OR UPDATE OF status
ON public.orders
FOR EACH ROW
EXECUTE FUNCTION public.guard_order_paid_before_service();

COMMIT;

SELECT COUNT(DISTINCT trigger_name) AS tetikleyici_sayisi
FROM information_schema.triggers
WHERE event_object_schema = 'public'
  AND event_object_table = 'orders'
  AND trigger_name = 'orders_paid_before_service_guard';

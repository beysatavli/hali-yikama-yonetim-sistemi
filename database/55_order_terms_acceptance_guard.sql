BEGIN;

CREATE OR REPLACE FUNCTION public.guard_order_terms_before_paid()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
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
    ) AND NOT EXISTS (
        SELECT 1
        FROM public.order_terms_acceptances AS a
        WHERE a.order_id = NEW.id
          AND a.customer_id = NEW.customer_id
    ) THEN
        RAISE EXCEPTION 'Sipariş bu aşamaya geçmeden önce müşteri hizmet koşullarını kabul etmelidir.';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS orders_terms_before_paid_guard
    ON public.orders;

CREATE TRIGGER orders_terms_before_paid_guard
BEFORE UPDATE OF status
ON public.orders
FOR EACH ROW
EXECUTE FUNCTION public.guard_order_terms_before_paid();

COMMIT;

SELECT COUNT(DISTINCT trigger_name) AS tetikleyici_sayisi
FROM information_schema.triggers
WHERE event_object_schema = 'public'
  AND event_object_table = 'orders'
  AND trigger_name = 'orders_terms_before_paid_guard';

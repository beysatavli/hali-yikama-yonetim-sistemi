BEGIN;

CREATE OR REPLACE FUNCTION public.notify_customer_of_order_status()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    notice_type VARCHAR(30) := 'order_status';
    notice_title VARCHAR(160);
BEGIN
    IF NEW.status IS NOT DISTINCT FROM OLD.status THEN
        RETURN NEW;
    END IF;

    CASE NEW.status
        WHEN 'awaiting_price_approval' THEN
            notice_type := 'quote';
            notice_title := 'Kesin teklif hazır';
        WHEN 'awaiting_payment' THEN
            notice_type := 'payment';
            notice_title := 'Sipariş ödeme bekliyor';
        WHEN 'paid' THEN
            notice_type := 'payment';
            notice_title := 'Ödeme doğrulandı';
        WHEN 'picked_up' THEN notice_title := 'Halılar teslim alındı';
        WHEN 'ready_for_delivery' THEN notice_title := 'Sipariş teslimata hazır';
        WHEN 'out_for_delivery' THEN notice_title := 'Sipariş dağıtıma çıktı';
        WHEN 'delivered' THEN notice_title := 'Teslim onayı kaydedildi';
        WHEN 'returning' THEN notice_title := 'Geri teslimat başladı';
        WHEN 'returned' THEN notice_title := 'Geri teslim onayı kaydedildi';
        WHEN 'cancelled' THEN notice_title := 'Sipariş iptal edildi';
        ELSE RETURN NEW;
    END CASE;

    INSERT INTO public.user_notifications (user_id, order_id, notification_type, title, message)
    VALUES (NEW.customer_id, NEW.id, notice_type, notice_title, 'Ayrıntıları sipariş ekranından inceleyebilirsiniz.');
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS orders_notify_customer ON public.orders;
CREATE TRIGGER orders_notify_customer
AFTER UPDATE OF status ON public.orders
FOR EACH ROW
EXECUTE FUNCTION public.notify_customer_of_order_status();

COMMIT;

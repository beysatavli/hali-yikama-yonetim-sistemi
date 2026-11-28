BEGIN;

CREATE OR REPLACE FUNCTION public.notify_customer_of_order_status()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    notice_type VARCHAR(30) := 'order_status';
    notice_title VARCHAR(160);
    notice_message TEXT := 'Ayrıntıları sipariş ekranından inceleyebilirsiniz.';
BEGIN
    IF NEW.status IS NOT DISTINCT FROM OLD.status THEN
        RETURN NEW;
    END IF;

    CASE NEW.status
        WHEN 'awaiting_price_approval' THEN
            notice_type := 'quote';
            notice_title := 'Kesin teklif hazır';
            notice_message := 'Fiziksel kontrol tamamlandı. Kesin teklifi sipariş ekranında inceleyebilirsiniz.';
        WHEN 'awaiting_payment' THEN
            notice_type := 'payment';
            notice_title := 'Sipariş ödeme bekliyor';
        WHEN 'paid' THEN
            notice_type := 'payment';
            notice_title := 'Ödeme doğrulandı';
        WHEN 'picked_up' THEN notice_title := 'Halılar teslim alındı';
        WHEN 'at_facility' THEN notice_title := 'Halılar tesise ulaştı';
        WHEN 'washing' THEN notice_title := 'Halılar yıkamaya alındı';
        WHEN 'stain_treatment' THEN notice_title := 'Leke işlemi başladı';
        WHEN 'drying' THEN notice_title := 'Halılar kurutma aşamasında';
        WHEN 'quality_control' THEN notice_title := 'Kalite kontrol başladı';
        WHEN 'packaged' THEN notice_title := 'Kalite kontrol tamamlandı';
        WHEN 'ready_for_delivery' THEN notice_title := 'Sipariş teslimata hazır';
        WHEN 'out_for_delivery' THEN notice_title := 'Sipariş dağıtıma çıktı';
        WHEN 'delivered' THEN notice_title := 'Teslim onayı kaydedildi';
        WHEN 'returning' THEN notice_title := 'Geri teslimat başladı';
        WHEN 'returned' THEN notice_title := 'Geri teslim onayı kaydedildi';
        WHEN 'cancelled' THEN notice_title := 'Sipariş iptal edildi';
        ELSE RETURN NEW;
    END CASE;

    INSERT INTO public.user_notifications (user_id, order_id, notification_type, title, message)
    VALUES (NEW.customer_id, NEW.id, notice_type, notice_title, notice_message);
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.notify_customer_of_appointment_confirmation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO public.user_notifications (user_id, order_id, notification_type, title, message)
    SELECT customer_id, id, 'appointment',
        CASE NEW.appointment_type
            WHEN 'pickup' THEN 'Alım randevusu onaylandı'
            WHEN 'delivery' THEN 'Teslimat randevusu onaylandı'
            WHEN 'return' THEN 'Geri teslim randevusu onaylandı'
        END,
        'Onaylanan saat aralığını sipariş ekranında inceleyebilirsiniz.'
    FROM public.orders
    WHERE id = NEW.order_id;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS appointments_notify_customer ON public.appointments;
CREATE TRIGGER appointments_notify_customer
AFTER UPDATE OF status ON public.appointments
FOR EACH ROW
WHEN (OLD.status IS DISTINCT FROM NEW.status AND NEW.status = 'confirmed')
EXECUTE FUNCTION public.notify_customer_of_appointment_confirmation();

CREATE OR REPLACE FUNCTION public.notify_customer_of_pickup_start()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO public.user_notifications (user_id, order_id, notification_type, title, message)
    SELECT orders.customer_id, orders.id, 'appointment', 'Firma personeli adresinize geliyor',
        'Alım görevi başladı. Randevu ayrıntılarını sipariş ekranında inceleyebilirsiniz.'
    FROM public.appointments AS appointment
    JOIN public.orders AS orders ON orders.id = appointment.order_id
    WHERE appointment.id = NEW.appointment_id AND appointment.appointment_type = 'pickup';
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS transport_tasks_notify_customer ON public.transport_tasks;
CREATE TRIGGER transport_tasks_notify_customer
AFTER UPDATE OF status ON public.transport_tasks
FOR EACH ROW
WHEN (OLD.status IS DISTINCT FROM NEW.status AND NEW.status = 'in_progress')
EXECUTE FUNCTION public.notify_customer_of_pickup_start();

COMMIT;

BEGIN;

CREATE OR REPLACE VIEW public.transport_task_history_view AS
SELECT
    h.id AS kayit_no,
    h.task_id AS gorev_no,
    t.vendor_id AS firma_no,
    o.order_number AS siparis_no,
    a.id AS randevu_no,

    CASE a.appointment_type
        WHEN 'pickup' THEN 'Alım'
        WHEN 'delivery' THEN 'Teslimat'
        WHEN 'return' THEN 'Geri teslimat'
        ELSE a.appointment_type
    END AS gorev_turu,

    CASE
        WHEN h.old_status IS NULL THEN 'İlk kayıt'
        WHEN h.old_status = 'assigned' THEN 'Atandı'
        WHEN h.old_status = 'in_progress' THEN 'Başladı'
        WHEN h.old_status = 'completed' THEN 'Tamamlandı'
        WHEN h.old_status = 'cancelled' THEN 'İptal edildi'
        ELSE h.old_status
    END AS onceki_durum,

    CASE h.new_status
        WHEN 'assigned' THEN 'Atandı'
        WHEN 'in_progress' THEN 'Başladı'
        WHEN 'completed' THEN 'Tamamlandı'
        WHEN 'cancelled' THEN 'İptal edildi'
        ELSE h.new_status
    END AS yeni_durum,

    h.changed_at AS degisiklik_zamani

FROM public.transport_task_status_history AS h
JOIN public.transport_tasks AS t ON t.id = h.task_id
JOIN public.appointments AS a ON a.id = t.appointment_id
JOIN public.orders AS o ON o.id = a.order_id;

COMMIT;

SELECT COUNT(*) AS gorunum_sayisi
FROM information_schema.views
WHERE table_schema = 'public'
  AND table_name = 'transport_task_history_view';

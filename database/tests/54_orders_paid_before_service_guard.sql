-- Gereksinim: database SQL dosyaları 01-69 sırayla kurulmuş olmalı.
-- Test kayıtları tek transaction içinde oluşturulur ve sonunda geri alınır.
BEGIN;

DO $paid_before_service_tests$
DECLARE
    transaction_tag TEXT := RIGHT(txid_current()::TEXT, 12);
    owner_id BIGINT;
    vendor_id BIGINT;
    order_id BIGINT;
    rejected BOOLEAN := FALSE;
    rejection_message TEXT;
BEGIN
    INSERT INTO public.users (full_name, phone_number, password_hash)
    VALUES ('Test Ödeme Kapısı', 't' || transaction_tag || 'o', 'test-hash')
    RETURNING id INTO owner_id;

    INSERT INTO public.vendors (
        owner_user_id, company_name, phone_number, status, submitted_at,
        reviewed_at, reviewed_by
    )
    VALUES (
        owner_id, 'Test Ödeme Firması ' || transaction_tag,
        'v' || transaction_tag, 'approved',
        clock_timestamp(), clock_timestamp(), owner_id
    )
    RETURNING id INTO vendor_id;

    INSERT INTO public.orders (order_number, customer_id, vendor_id)
    VALUES (
        'TEST-PAY-GATE-' || transaction_tag, owner_id, vendor_id
    )
    RETURNING id INTO order_id;

    -- Olumlu temel durum: pending sipariş oluşturuldu ve başlangıç durumunda kalıyor.
    IF (SELECT status FROM public.orders WHERE id = order_id) <> 'pending' THEN
        RAISE EXCEPTION 'Test başarısız: yeni sipariş pending durumunda değil.';
    END IF;

    -- Olumsuz: kabul edilmiş teklif ve doğrulanmış başarılı ödeme yokken yıkama başlayamaz.
    BEGIN
        UPDATE public.orders SET status = 'washing' WHERE id = order_id;
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        GET STACKED DIAGNOSTICS rejection_message = MESSAGE_TEXT;
        rejected := rejection_message LIKE
            'Bu aşamaya geçmek için kabul edilmiş teklif ve doğrulanmış başarılı ödeme%';
    END;

    IF NOT rejected THEN
        RAISE EXCEPTION
            'Test başarısız: ödemesiz washing geçişi beklenen engelle reddedilmedi.';
    END IF;

    RAISE NOTICE
        'Başarılı: pending sipariş oluşturuldu; kabul/ödeme olmadan washing geçişi engellendi.';
END;
$paid_before_service_tests$;

ROLLBACK;

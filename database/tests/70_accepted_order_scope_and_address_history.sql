-- Gereksinim: database SQL dosyaları 01-70 sırayla kurulmuş olmalı.
-- Test kayıtları tek transaction içinde oluşturulur ve sonunda geri alınır.
BEGIN;

DO $accepted_scope_address_history_tests$
DECLARE
    transaction_tag TEXT := RIGHT(txid_current()::TEXT, 12);
    customer_id BIGINT;
    owner_id BIGINT;
    vendor_id BIGINT;
    carpet_type_id BIGINT;
    test_order_id BIGINT;
    carpet_id BIGINT;
    order_item_id BIGINT;
    inspection_id BIGINT;
    quote_id BIGINT;
    address_id BIGINT;
    rejected BOOLEAN := FALSE;
    rejection_message TEXT;
    history_count INTEGER;
BEGIN
    SELECT id INTO carpet_type_id
    FROM public.carpet_types
    WHERE is_active IS TRUE
    ORDER BY id
    LIMIT 1;

    IF carpet_type_id IS NULL THEN
        RAISE EXCEPTION 'Test için aktif halı türü bulunamadı.';
    END IF;

    INSERT INTO public.users (full_name, phone_number, password_hash)
    VALUES ('Test Sipariş Müşterisi', 't' || transaction_tag || 'c', 'test-hash')
    RETURNING id INTO customer_id;

    INSERT INTO public.users (full_name, phone_number, password_hash)
    VALUES ('Test Sipariş Firma Sahibi', 't' || transaction_tag || 'o', 'test-hash')
    RETURNING id INTO owner_id;

    INSERT INTO public.vendors (
        owner_user_id, company_name, phone_number, status, submitted_at,
        reviewed_at, reviewed_by
    )
    VALUES (
        owner_id, 'Test Kapsam Firması ' || transaction_tag,
        'v' || transaction_tag, 'approved',
        clock_timestamp(), clock_timestamp(), owner_id
    )
    RETURNING id INTO vendor_id;

    INSERT INTO public.orders (order_number, customer_id, vendor_id)
    VALUES ('TEST-SCOPE-' || transaction_tag, customer_id, vendor_id)
    RETURNING id INTO test_order_id;

    INSERT INTO public.carpets (
        customer_id, carpet_type_id, name, length_m, width_m
    )
    VALUES (customer_id, carpet_type_id, 'Test halısı', 2, 1)
    RETURNING id INTO carpet_id;

    INSERT INTO public.order_items (
        order_id, carpet_id, customer_id, declared_name,
        declared_carpet_type_id, declared_length_m, declared_width_m
    )
    VALUES (
        test_order_id, carpet_id, customer_id, 'Test halısı',
        carpet_type_id, 2, 1
    )
    RETURNING id INTO order_item_id;

    INSERT INTO public.carpet_inspections (
        order_item_id, inspected_by, version_number, carpet_type_id,
        length_m, width_m, has_stains
    )
    VALUES (order_item_id, owner_id, 1, carpet_type_id, 2, 1, FALSE)
    RETURNING id INTO inspection_id;

    INSERT INTO public.quotes (
        order_id, created_by, version_number, quote_type
    )
    VALUES (test_order_id, owner_id, 1, 'final')
    RETURNING id INTO quote_id;

    INSERT INTO public.quote_items (
        quote_id, order_id, order_item_id, inspection_id,
        line_type, description, pricing_unit, quantity, unit_price
    )
    VALUES (
        quote_id, test_order_id, order_item_id, inspection_id,
        'washing', 'Halı yıkama', 'per_sqm', 2, 100
    );

    UPDATE public.quotes
       SET status = 'sent', sent_at = clock_timestamp()
     WHERE id = quote_id;

    INSERT INTO public.quote_decisions (
        quote_id, order_id, customer_id, decision, total_amount, currency
    )
    VALUES (quote_id, test_order_id, customer_id, 'accepted', 0, 'TRY');

    -- Olumsuz: kabulden sonra sipariş halısı bilgileri değiştirilemez.
    BEGIN
        UPDATE public.order_items
           SET customer_note = 'Kapsam dışı değişiklik'
         WHERE id = order_item_id;
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        GET STACKED DIAGNOSTICS rejection_message = MESSAGE_TEXT;
        rejected := rejection_message LIKE
            'Kabul edilmiş tekliften sonra sipariş halı kalemlerinin kapsamı%';
    END;

    IF NOT rejected THEN
        RAISE EXCEPTION
            'Test başarısız: kabul edilmiş sipariş kalemi değiştirilebildi.';
    END IF;

    -- Olumlu: izin verilen adres değişikliği eski ve yeni değerleriyle saklanır.
    INSERT INTO public.order_addresses (
        order_id, address_type, recipient_name, recipient_phone,
        city_name, district_name, neighborhood, address_line
    )
    VALUES (
        test_order_id, 'pickup', 'Test Müşterisi', '5550000000',
        'İstanbul', 'Kadıköy', 'Moda', 'Eski adres No 1'
    )
    RETURNING id INTO address_id;

    UPDATE public.order_addresses
       SET address_line = 'Yeni adres No 2'
     WHERE id = address_id;

    SELECT COUNT(*) INTO history_count
    FROM public.order_address_change_history
    WHERE order_id = test_order_id
      AND order_address_id = address_id
      AND action = 'UPDATE'
      AND old_address ->> 'address_line' = 'Eski adres No 1'
      AND new_address ->> 'address_line' = 'Yeni adres No 2';

    IF history_count <> 1 THEN
        RAISE EXCEPTION
            'Test başarısız: adres güncellemesinin eski/yeni değerleri geçmişe yazılmadı.';
    END IF;

    -- Olumsuz: adres geçmişi geriye dönük değiştirilemez.
    rejected := FALSE;
    BEGIN
        UPDATE public.order_address_change_history
           SET new_address = '{}'::JSONB
         WHERE order_id = test_order_id
           AND order_address_id = address_id
           AND action = 'UPDATE';
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        rejected := TRUE;
    END;

    IF NOT rejected THEN
        RAISE EXCEPTION
            'Test başarısız: adres değişiklik geçmişi düzenlenebildi.';
    END IF;

    RAISE NOTICE
        'Başarılı: kabul edilmiş sipariş kapsamı kilitlendi; adres geçmişi eski/yeni değerleriyle korundu.';
END;
$accepted_scope_address_history_tests$;

ROLLBACK;

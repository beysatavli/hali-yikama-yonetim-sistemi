-- Gereksinim: database/01-70 SQL dosyaları sırayla kurulmuş olmalı.
-- Olumlu ve olumsuz senaryolar transaction sonunda geri alınır.
BEGIN;

DO $quote_item_inspection_version_tests$
DECLARE
    transaction_tag TEXT := RIGHT(txid_current()::TEXT, 12);
    customer_id BIGINT;
    owner_id BIGINT;
    vendor_id BIGINT;
    carpet_type_id BIGINT;
    test_order_id BIGINT;
    carpet_id BIGINT;
    order_item_id BIGINT;
    inspection_v1_id BIGINT;
    inspection_v2_id BIGINT;
    positive_quote_id BIGINT;
    negative_quote_id BIGINT;
    rejected BOOLEAN := FALSE;
    rejection_message TEXT;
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
    VALUES ('Test Kontrol Müşterisi', 't' || transaction_tag || 'c', 'test-hash')
    RETURNING id INTO customer_id;

    INSERT INTO public.users (full_name, phone_number, password_hash)
    VALUES ('Test Kontrol Firma Sahibi', 't' || transaction_tag || 'o', 'test-hash')
    RETURNING id INTO owner_id;

    INSERT INTO public.vendors (
        owner_user_id, company_name, phone_number, status, submitted_at,
        reviewed_at, reviewed_by
    )
    VALUES (
        owner_id, 'Test Kontrol Firması ' || transaction_tag,
        'v' || transaction_tag, 'approved',
        clock_timestamp(), clock_timestamp(), owner_id
    )
    RETURNING id INTO vendor_id;

    INSERT INTO public.orders (order_number, customer_id, vendor_id)
    VALUES ('TEST-INSPECTION-VERSION-' || transaction_tag, customer_id, vendor_id)
    RETURNING id INTO test_order_id;

    INSERT INTO public.carpets (
        customer_id, carpet_type_id, name, length_m, width_m
    )
    VALUES (customer_id, carpet_type_id, 'Test kontrol halısı', 2, 1)
    RETURNING id INTO carpet_id;

    INSERT INTO public.order_items (
        order_id, carpet_id, customer_id, declared_name,
        declared_carpet_type_id, declared_length_m, declared_width_m
    )
    VALUES (
        test_order_id, carpet_id, customer_id, 'Test kontrol halısı',
        carpet_type_id, 2, 1
    )
    RETURNING id INTO order_item_id;

    INSERT INTO public.carpet_inspections (
        order_item_id, inspected_by, version_number, carpet_type_id,
        length_m, width_m, has_stains
    )
    VALUES (order_item_id, owner_id, 1, carpet_type_id, 2, 1, TRUE)
    RETURNING id INTO inspection_v1_id;

    INSERT INTO public.carpet_inspections (
        order_item_id, inspected_by, version_number, carpet_type_id,
        length_m, width_m, has_stains
    )
    VALUES (order_item_id, owner_id, 2, carpet_type_id, 2.1, 1, TRUE)
    RETURNING id INTO inspection_v2_id;

    -- Olumlu: aynı kesin teklifteki hizmet kalemleri aynı kontrol sürümünü kullanır.
    INSERT INTO public.quotes (
        order_id, created_by, version_number, quote_type
    )
    VALUES (test_order_id, owner_id, 1, 'final')
    RETURNING id INTO positive_quote_id;

    INSERT INTO public.quote_items (
        quote_id, order_id, order_item_id, inspection_id,
        line_type, description, pricing_unit, quantity, unit_price
    )
    VALUES (
        positive_quote_id, test_order_id, order_item_id, inspection_v1_id,
        'washing', 'Halı yıkama', 'per_sqm', 2, 100
    );

    INSERT INTO public.quote_items (
        quote_id, order_id, order_item_id, inspection_id,
        line_type, description, pricing_unit, quantity, unit_price
    )
    VALUES (
        positive_quote_id, test_order_id, order_item_id, inspection_v1_id,
        'stain_treatment', 'Leke işlemi', 'per_stain', 1, 50
    );

    -- Olumsuz: aynı halının ikinci kalemi farklı kontrol sürümüne bağlanamaz.
    INSERT INTO public.quotes (
        order_id, created_by, version_number, quote_type,
        previous_quote_id, revision_reason
    )
    VALUES (
        test_order_id, owner_id, 2, 'final',
        positive_quote_id, 'Farklı kontrol sürümü testi'
    )
    RETURNING id INTO negative_quote_id;

    INSERT INTO public.quote_items (
        quote_id, order_id, order_item_id, inspection_id,
        line_type, description, pricing_unit, quantity, unit_price
    )
    VALUES (
        negative_quote_id, test_order_id, order_item_id, inspection_v1_id,
        'washing', 'Halı yıkama', 'per_sqm', 2, 100
    );

    BEGIN
        INSERT INTO public.quote_items (
            quote_id, order_id, order_item_id, inspection_id,
            line_type, description, pricing_unit, quantity, unit_price
        )
        VALUES (
            negative_quote_id, test_order_id, order_item_id, inspection_v2_id,
            'stain_treatment', 'Leke işlemi', 'per_stain', 1, 50
        );
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        GET STACKED DIAGNOSTICS rejection_message = MESSAGE_TEXT;
        rejected := rejection_message =
            'Aynı kesin teklifte bir halının tüm kalemleri aynı fiziksel kontrol sürümünü kullanmalıdır.';
    END;

    IF NOT rejected THEN
        RAISE EXCEPTION
            'Test başarısız: farklı fiziksel kontrol sürümüne bağlı teklif kalemi reddedilmedi.';
    END IF;

    RAISE NOTICE
        'Başarılı: aynı kontrol sürümünü kullanan kalemler kabul edildi; farklı sürüme bağlı kalem engellendi.';
END;
$quote_item_inspection_version_tests$;

ROLLBACK;


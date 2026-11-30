-- Gereksinim: database/01-76 SQL dosyaları sırayla kurulmuş olmalı.
-- Ölçü/tarife NaN, leke çift ücretlendirme ve teklif revizyon zinciri
-- kontrolleri. Test kayıtları transaction sonunda geri alınır.
BEGIN;

DO $quote_pricing_revision_guard_tests$
DECLARE
    transaction_tag TEXT := RIGHT(txid_current()::TEXT, 12);
    customer_id BIGINT;
    owner_id BIGINT;
    vendor_id BIGINT;
    carpet_type_id BIGINT;
    stain_type_id BIGINT;
    stain_service_id BIGINT;
    regular_service_id BIGINT;
    test_order_id BIGINT;
    carpet_id BIGINT;
    order_item_id BIGINT;
    inspection_id BIGINT;
    ai_photo_id BIGINT;
    ai_media_file_id BIGINT;
    root_quote_id BIGINT;
    revision_quote_id BIGINT;
    reverse_quote_id BIGINT;
    extra_service_quote_id BIGINT;
    rejected BOOLEAN;
    statement TEXT;
    nan_rejection_count INTEGER := 0;
    duplicate_rejection_count INTEGER := 0;
    revision_rejection_count INTEGER := 0;
BEGIN
    SELECT id INTO carpet_type_id
    FROM public.carpet_types
    WHERE is_active IS TRUE
    ORDER BY id LIMIT 1;
    SELECT id INTO stain_type_id
    FROM public.stain_types
    WHERE is_active IS TRUE AND code <> 'other'
    ORDER BY id LIMIT 1;
    SELECT id INTO stain_service_id
    FROM public.extra_services
    WHERE is_active IS TRUE AND code = 'professional_stain_removal';
    SELECT id INTO regular_service_id
    FROM public.extra_services
    WHERE is_active IS TRUE AND code = 'antibacterial_wash';

    IF carpet_type_id IS NULL OR stain_type_id IS NULL
       OR stain_service_id IS NULL OR regular_service_id IS NULL THEN
        RAISE EXCEPTION 'Test için halı, leke ve ek hizmet katalog kayıtları bulunamadı.';
    END IF;

    INSERT INTO public.users (full_name, phone_number, password_hash)
    VALUES ('Test Fiyat Müşterisi', 't' || transaction_tag || 'c', 'test-hash')
    RETURNING id INTO customer_id;
    INSERT INTO public.users (full_name, phone_number, password_hash)
    VALUES ('Test Fiyat Firma Sahibi', 't' || transaction_tag || 'o', 'test-hash')
    RETURNING id INTO owner_id;

    INSERT INTO public.vendors (
        owner_user_id, company_name, phone_number, status, submitted_at,
        reviewed_at, reviewed_by
    ) VALUES (
        owner_id, 'Test Fiyat Firması ' || transaction_tag,
        'v' || transaction_tag, 'approved', clock_timestamp(), clock_timestamp(), owner_id
    ) RETURNING id INTO vendor_id;

    INSERT INTO public.orders (order_number, customer_id, vendor_id)
    VALUES ('TEST-PRICE-GUARD-' || transaction_tag, customer_id, vendor_id)
    RETURNING id INTO test_order_id;

    INSERT INTO public.carpets (
        customer_id, carpet_type_id, name, length_m, width_m
    ) VALUES (customer_id, carpet_type_id, 'Test fiyat halısı', 2, 1)
    RETURNING id INTO carpet_id;

    INSERT INTO public.order_items (
        order_id, carpet_id, customer_id, declared_name,
        declared_carpet_type_id, declared_length_m, declared_width_m
    ) VALUES (
        test_order_id, carpet_id, customer_id, 'Test fiyat halısı',
        carpet_type_id, 2, 1
    ) RETURNING id INTO order_item_id;

    INSERT INTO public.carpet_inspections (
        order_item_id, inspected_by, version_number, carpet_type_id,
        length_m, width_m, has_stains
    ) VALUES (order_item_id, owner_id, 1, carpet_type_id, 2, 1, TRUE)
    RETURNING id INTO inspection_id;

    INSERT INTO public.order_media_consents (
        order_id, customer_id, consent_type, decision,
        consent_version, consent_text
    ) VALUES
        (test_order_id, customer_id, 'photo_storage', 'granted', 'test-v1', 'Test fotoğraf izni'),
        (test_order_id, customer_id, 'ai_analysis', 'granted', 'test-v1', 'Test AI analizi izni');

    INSERT INTO public.media_files (
        uploaded_by, storage_bucket, storage_key, original_name,
        mime_type, size_bytes
    ) VALUES (
        customer_id, 'test', 'nan-ai-' || transaction_tag,
        'nan-ai.jpg', 'image/jpeg', 100
    ) RETURNING id INTO ai_media_file_id;

    INSERT INTO public.carpet_photos (
        order_item_id, media_file_id, phase, caption
    ) VALUES (
        order_item_id, ai_media_file_id, 'customer', 'NaN AI ölçüsü testi'
    ) RETURNING id INTO ai_photo_id;

    -- Olumsuz: NaN, yalnızca >= 0 / > 0 kontrolleriyle kabul edilmemelidir.
    FOR statement IN
        SELECT sql FROM (VALUES
            (format('INSERT INTO public.carpets (customer_id, carpet_type_id, name, length_m, width_m) VALUES (%s, %s, %L, %L::NUMERIC, 1)', customer_id, carpet_type_id, 'NaN halı ölçüsü', 'NaN')),
            (format('UPDATE public.order_items SET declared_length_m = %L::NUMERIC WHERE id = %s', 'NaN', order_item_id)),
            (format('INSERT INTO public.carpet_inspections (order_item_id, inspected_by, version_number, carpet_type_id, length_m, width_m, has_stains) VALUES (%s, %s, 2, %s, %L::NUMERIC, 1, TRUE)', order_item_id, owner_id, carpet_type_id, 'NaN')),
            (format('INSERT INTO public.ai_analyses (order_item_id, photo_id, requested_by, model_name, model_version, status, predicted_length_m, predicted_width_m) VALUES (%s, %s, %s, %L, %L, %L, %L::NUMERIC, 1)', order_item_id, ai_photo_id, owner_id, 'test-model', '1', 'succeeded', 'NaN')),
            (format('INSERT INTO public.vendor_carpet_prices (vendor_id, carpet_type_id, price_per_sqm) VALUES (%s, %s, %L::NUMERIC)', vendor_id, carpet_type_id, 'NaN')),
            (format('INSERT INTO public.vendor_stain_prices (vendor_id, stain_type_id, unit_price, pricing_unit) VALUES (%s, %s, %L::NUMERIC, %L)', vendor_id, stain_type_id, 'NaN', 'per_stain')),
            (format('INSERT INTO public.vendor_extra_service_prices (vendor_id, extra_service_id, unit_price, pricing_unit) VALUES (%s, %s, %L::NUMERIC, %L)', vendor_id, regular_service_id, 'NaN', 'per_carpet'))
        ) AS invalid_inputs(sql)
    LOOP
        rejected := FALSE;
        BEGIN
            EXECUTE statement;
        EXCEPTION WHEN check_violation THEN
            rejected := TRUE;
        END;
        IF NOT rejected THEN
            RAISE EXCEPTION 'Test başarısız: NaN içeren ölçü/tarife reddedilmedi: %', statement;
        END IF;
        nan_rejection_count := nan_rejection_count + 1;
    END LOOP;

    -- Olumlu: revizyon kökü ve hemen önceki sürüme bağlı geçerli revizyon.
    INSERT INTO public.quotes (order_id, created_by, version_number, quote_type)
    VALUES (test_order_id, owner_id, 1, 'final')
    RETURNING id INTO root_quote_id;

    -- Olumsuz: v2 önceki sürüme bağlanmadan oluşturulamaz.
    rejected := FALSE;
    BEGIN
        INSERT INTO public.quotes (order_id, created_by, version_number, quote_type)
        VALUES (test_order_id, owner_id, 2, 'final');
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        rejected := TRUE;
    END;
    IF NOT rejected THEN
        RAISE EXCEPTION 'Test başarısız: önceki teklif olmadan v2 oluşturuldu.';
    END IF;
    revision_rejection_count := revision_rejection_count + 1;

    -- Olumsuz: sürüm aralığı atlanamaz.
    rejected := FALSE;
    BEGIN
        INSERT INTO public.quotes (
            order_id, created_by, version_number, quote_type,
            previous_quote_id, revision_reason
        ) VALUES (
            test_order_id, owner_id, 3, 'final', root_quote_id, 'Sürüm atlama testi'
        );
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        rejected := TRUE;
    END;
    IF NOT rejected THEN
        RAISE EXCEPTION 'Test başarısız: v1 doğrudan v3 ebeveyni olarak kullanıldı.';
    END IF;
    revision_rejection_count := revision_rejection_count + 1;

    INSERT INTO public.quotes (
        order_id, created_by, version_number, quote_type,
        previous_quote_id, revision_reason
    ) VALUES (
        test_order_id, owner_id, 2, 'final', root_quote_id, 'İlk revizyon'
    ) RETURNING id INTO revision_quote_id;

    -- Bir alt sürüm varken üst sürümün zincir bilgisi değiştirilemez.
    rejected := FALSE;
    BEGIN
        UPDATE public.quotes SET quote_type = 'estimate'
        WHERE id = root_quote_id;
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        rejected := TRUE;
    END;
    IF NOT rejected THEN
        RAISE EXCEPTION 'Test başarısız: alt sürümü bulunan teklifin türü değiştirildi.';
    END IF;
    revision_rejection_count := revision_rejection_count + 1;

    -- Revizyon bağlantısı oluşturulduktan sonra kaldırılamaz.
    rejected := FALSE;
    BEGIN
        UPDATE public.quotes SET previous_quote_id = NULL
        WHERE id = revision_quote_id;
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        rejected := TRUE;
    END;
    IF NOT rejected THEN
        RAISE EXCEPTION 'Test başarısız: v2 revizyon bağlantısı kaldırıldı.';
    END IF;
    revision_rejection_count := revision_rejection_count + 1;

    -- Normal leke kalemi ile leke çıkarma ek hizmeti aynı teklifte birleşemez.
    INSERT INTO public.quote_items (
        quote_id, order_id, order_item_id, inspection_id, line_type,
        description, pricing_unit, quantity, unit_price
    ) VALUES (
        revision_quote_id, test_order_id, order_item_id, inspection_id,
        'stain_treatment', 'Çay leke işlemi', 'per_stain', 1, 10
    );

    rejected := FALSE;
    BEGIN
        INSERT INTO public.quote_items (
            quote_id, order_id, order_item_id, inspection_id, extra_service_id,
            line_type, description, pricing_unit, quantity, unit_price
        ) VALUES (
            revision_quote_id, test_order_id, order_item_id, inspection_id,
            stain_service_id, 'extra_service', 'Profesyonel leke çıkarma',
            'per_stain', 1, 10
        );
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        rejected := TRUE;
    END;
    IF NOT rejected THEN
        RAISE EXCEPTION 'Test başarısız: ek hizmet leke kalemi normal leke kalemine eklenebildi.';
    END IF;
    duplicate_rejection_count := duplicate_rejection_count + 1;

    -- Ters ekleme sırası da aynı şekilde engellenmelidir.
    INSERT INTO public.quotes (
        order_id, created_by, version_number, quote_type,
        previous_quote_id, revision_reason
    ) VALUES (
        test_order_id, owner_id, 3, 'final', revision_quote_id, 'Ters yol testi'
    ) RETURNING id INTO reverse_quote_id;

    INSERT INTO public.quote_items (
        quote_id, order_id, order_item_id, inspection_id, extra_service_id,
        line_type, description, pricing_unit, quantity, unit_price
    ) VALUES (
        reverse_quote_id, test_order_id, order_item_id, inspection_id,
        stain_service_id, 'extra_service', 'Profesyonel leke çıkarma',
        'per_stain', 1, 10
    );

    rejected := FALSE;
    BEGIN
        INSERT INTO public.quote_items (
            quote_id, order_id, order_item_id, inspection_id, line_type,
            description, pricing_unit, quantity, unit_price
        ) VALUES (
            reverse_quote_id, test_order_id, order_item_id, inspection_id,
            'stain_treatment', 'Çay leke işlemi', 'per_stain', 1, 10
        );
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        rejected := TRUE;
    END;
    IF NOT rejected THEN
        RAISE EXCEPTION 'Test başarısız: normal leke kalemi ek hizmet leke kalemine eklenebildi.';
    END IF;
    duplicate_rejection_count := duplicate_rejection_count + 1;

    -- Genel ek hizmetler leke tarifesiyle karıştırılmamalı ve birlikte kalabilmeli.
    INSERT INTO public.quote_items (
        quote_id, order_id, order_item_id, inspection_id, extra_service_id,
        line_type, description, pricing_unit, quantity, unit_price
    ) VALUES (
        revision_quote_id, test_order_id, order_item_id, inspection_id,
        regular_service_id, 'extra_service', 'Antibakteriyel işlem',
        'per_carpet', 1, 10
    );

    IF nan_rejection_count <> 7
       OR duplicate_rejection_count <> 2
       OR revision_rejection_count <> 4 THEN
        RAISE EXCEPTION 'Test başarısız: sayımlar beklenenden farklı (NaN %, çift ücret %, revizyon %).',
            nan_rejection_count, duplicate_rejection_count, revision_rejection_count;
    END IF;

    RAISE NOTICE
        'Başarılı: % NaN girdisi, % çift leke ücreti ve % bozuk revizyon bağı reddedildi; geçerli revizyon/genel ek hizmet kabul edildi.',
        nan_rejection_count, duplicate_rejection_count, revision_rejection_count;
END;
$quote_pricing_revision_guard_tests$;

ROLLBACK;


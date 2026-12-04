-- Gereksinim: database/01-71 SQL dosyaları sırayla kurulmuş olmalı.
-- Kabul edilmiş kesin teklifin fiziksel kontrol kanıtları ve fotoğraf
-- bağlantıları değiştirilemez. Test verileri transaction sonunda geri alınır.
BEGIN;

DO $accepted_quote_evidence_tests$
DECLARE
    transaction_tag TEXT := RIGHT(txid_current()::TEXT, 12);
    customer_id BIGINT;
    owner_id BIGINT;
    vendor_id BIGINT;
    carpet_type_id BIGINT;
    stain_type_id BIGINT;
    test_order_id BIGINT;
    carpet_id BIGINT;
    order_item_id BIGINT;
    accepted_inspection_id BIGINT;
    unrelated_inspection_id BIGINT;
    quote_id BIGINT;
    media_file_1_id BIGINT;
    media_file_2_id BIGINT;
    media_file_3_id BIGINT;
    media_file_unrelated_id BIGINT;
    photo_1_id BIGINT;
    photo_2_id BIGINT;
    photo_3_id BIGINT;
    unrelated_photo_id BIGINT;
    stain_1_id BIGINT;
    stain_2_id BIGINT;
    unrelated_stain_id BIGINT;
    damage_1_id BIGINT;
    damage_2_id BIGINT;
    stain_photo_link_id BIGINT;
    damage_photo_link_id BIGINT;
    mutation_sql TEXT;
    expected_message TEXT;
    rejection_message TEXT;
    rejected BOOLEAN;
    mutation_count INTEGER := 0;
BEGIN
    SELECT id INTO carpet_type_id
    FROM public.carpet_types
    WHERE is_active IS TRUE
    ORDER BY id
    LIMIT 1;
    IF carpet_type_id IS NULL THEN
        RAISE EXCEPTION 'Test için aktif halı türü bulunamadı.';
    END IF;

    SELECT id INTO stain_type_id
    FROM public.stain_types
    WHERE is_active IS TRUE AND code <> 'other'
    ORDER BY id
    LIMIT 1;
    IF stain_type_id IS NULL THEN
        RAISE EXCEPTION 'Test için açıklama gerektirmeyen aktif leke türü bulunamadı.';
    END IF;

    INSERT INTO public.users (full_name, phone_number, password_hash)
    VALUES ('Test Kanıt Müşterisi', 't' || transaction_tag || 'c', 'test-hash')
    RETURNING id INTO customer_id;

    INSERT INTO public.users (full_name, phone_number, password_hash)
    VALUES ('Test Kanıt Firma Sahibi', 't' || transaction_tag || 'o', 'test-hash')
    RETURNING id INTO owner_id;

    INSERT INTO public.vendors (
        owner_user_id, company_name, phone_number, status, submitted_at,
        reviewed_at, reviewed_by
    )
    VALUES (
        owner_id, 'Test Kanıt Firması ' || transaction_tag,
        'v' || transaction_tag, 'approved',
        clock_timestamp(), clock_timestamp(), owner_id
    )
    RETURNING id INTO vendor_id;

    INSERT INTO public.orders (order_number, customer_id, vendor_id)
    VALUES ('TEST-EVIDENCE-' || transaction_tag, customer_id, vendor_id)
    RETURNING id INTO test_order_id;

    INSERT INTO public.order_media_consents (
        order_id, customer_id, consent_type, decision,
        consent_version, consent_text
    ) VALUES (
        test_order_id, customer_id, 'photo_storage', 'granted',
        'test-v1', 'Test fotoğraf saklama izni'
    );

    INSERT INTO public.carpets (
        customer_id, carpet_type_id, name, length_m, width_m
    )
    VALUES (customer_id, carpet_type_id, 'Test kanıt halısı', 2, 1)
    RETURNING id INTO carpet_id;

    INSERT INTO public.order_items (
        order_id, carpet_id, customer_id, declared_name,
        declared_carpet_type_id, declared_length_m, declared_width_m
    )
    VALUES (
        test_order_id, carpet_id, customer_id, 'Test kanıt halısı',
        carpet_type_id, 2, 1
    )
    RETURNING id INTO order_item_id;

    INSERT INTO public.carpet_inspections (
        order_item_id, inspected_by, version_number, carpet_type_id,
        length_m, width_m, has_stains
    )
    VALUES (order_item_id, owner_id, 1, carpet_type_id, 2, 1, TRUE)
    RETURNING id INTO accepted_inspection_id;

    INSERT INTO public.carpet_inspections (
        order_item_id, inspected_by, version_number, carpet_type_id,
        length_m, width_m, has_stains
    )
    VALUES (order_item_id, owner_id, 2, carpet_type_id, 2, 1, TRUE)
    RETURNING id INTO unrelated_inspection_id;

    INSERT INTO public.media_files (
        uploaded_by, storage_bucket, storage_key, original_name,
        mime_type, size_bytes
    ) VALUES (
        owner_id, 'test', 'accepted-1-' || transaction_tag, 'test-1.jpg', 'image/jpeg', 100
    ) RETURNING id INTO media_file_1_id;
    INSERT INTO public.media_files (
        uploaded_by, storage_bucket, storage_key, original_name,
        mime_type, size_bytes
    ) VALUES (
        owner_id, 'test', 'accepted-2-' || transaction_tag, 'test-2.jpg', 'image/jpeg', 100
    ) RETURNING id INTO media_file_2_id;
    INSERT INTO public.media_files (
        uploaded_by, storage_bucket, storage_key, original_name,
        mime_type, size_bytes
    ) VALUES (
        owner_id, 'test', 'accepted-3-' || transaction_tag, 'test-3.jpg', 'image/jpeg', 100
    ) RETURNING id INTO media_file_3_id;

    INSERT INTO public.carpet_photos (
        order_item_id, media_file_id, inspection_id, phase, caption
    )
    VALUES (order_item_id, media_file_1_id, accepted_inspection_id, 'inspection', 'Kanıt 1')
    RETURNING id INTO photo_1_id;
    INSERT INTO public.carpet_photos (
        order_item_id, media_file_id, inspection_id, phase, caption
    )
    VALUES (order_item_id, media_file_2_id, accepted_inspection_id, 'inspection', 'Kanıt 2')
    RETURNING id INTO photo_2_id;
    INSERT INTO public.carpet_photos (
        order_item_id, media_file_id, inspection_id, phase, caption
    )
    VALUES (order_item_id, media_file_3_id, accepted_inspection_id, 'inspection', 'Kanıt 3')
    RETURNING id INTO photo_3_id;

    INSERT INTO public.carpet_stains (
        order_item_id, stain_type_id, reported_by, source, inspection_id,
        quantity, severity, description
    )
    VALUES (order_item_id, stain_type_id, owner_id, 'facility', accepted_inspection_id, 1, 'medium', 'Test lekesi 1')
    RETURNING id INTO stain_1_id;
    INSERT INTO public.carpet_stains (
        order_item_id, stain_type_id, reported_by, source, inspection_id,
        quantity, severity, description
    )
    VALUES (order_item_id, stain_type_id, owner_id, 'facility', accepted_inspection_id, 1, 'medium', 'Test lekesi 2')
    RETURNING id INTO stain_2_id;

    INSERT INTO public.carpet_damages (
        order_item_id, reported_by, source, inspection_id,
        damage_type, severity, description
    )
    VALUES (order_item_id, owner_id, 'facility', accepted_inspection_id, 'tear', 'light', 'Test hasarı 1')
    RETURNING id INTO damage_1_id;
    INSERT INTO public.carpet_damages (
        order_item_id, reported_by, source, inspection_id,
        damage_type, severity, description
    )
    VALUES (order_item_id, owner_id, 'facility', accepted_inspection_id, 'tear', 'light', 'Test hasarı 2')
    RETURNING id INTO damage_2_id;

    INSERT INTO public.carpet_observation_photos (
        order_item_id, photo_id, stain_id, linked_by
    ) VALUES (order_item_id, photo_1_id, stain_1_id, owner_id)
    RETURNING id INTO stain_photo_link_id;
    INSERT INTO public.carpet_observation_photos (
        order_item_id, photo_id, damage_id, linked_by
    ) VALUES (order_item_id, photo_2_id, damage_1_id, owner_id)
    RETURNING id INTO damage_photo_link_id;

    INSERT INTO public.quotes (
        order_id, created_by, version_number, quote_type
    ) VALUES (test_order_id, owner_id, 1, 'final')
    RETURNING id INTO quote_id;

    INSERT INTO public.quote_items (
        quote_id, order_id, order_item_id, inspection_id,
        line_type, description, pricing_unit, quantity, unit_price
    ) VALUES (
        quote_id, test_order_id, order_item_id, accepted_inspection_id,
        'washing', 'Halı yıkama', 'per_sqm', 2, 100
    );

    UPDATE public.quotes
       SET status = 'sent', sent_at = clock_timestamp()
     WHERE id = quote_id;

    INSERT INTO public.quote_decisions (
        quote_id, order_id, customer_id, decision, total_amount, currency
    ) VALUES (quote_id, test_order_id, customer_id, 'accepted', 0, 'TRY');

    -- Her işlem kabul edilmiş kanıta dokunmalı ve P0001 ile reddedilmelidir.
    FOR mutation_sql, expected_message IN
        SELECT statement, expected FROM (VALUES
            (format('UPDATE public.carpet_photos SET caption = %L WHERE id = %s', 'düzenlendi', photo_1_id), 'Kabul edilmiş teklifte kullanılan kontrol kanıtı değiştirilemez veya silinemez.'),
            (format('DELETE FROM public.carpet_photos WHERE id = %s', photo_1_id), 'Kabul edilmiş teklifte kullanılan kontrol kanıtı değiştirilemez veya silinemez.'),
            (format('INSERT INTO public.carpet_photos (order_item_id, media_file_id, inspection_id, phase, caption) VALUES (%s, %s, %s, %L, %L)', order_item_id, media_file_3_id, accepted_inspection_id, 'inspection', 'yeni'), 'Kabul edilmiş teklifte kullanılan kontrol kanıtı değiştirilemez veya silinemez.'),
            (format('UPDATE public.carpet_stains SET description = %L WHERE id = %s', 'düzenlendi', stain_1_id), 'Kabul edilmiş teklifte kullanılan kontrol kanıtı değiştirilemez veya silinemez.'),
            (format('DELETE FROM public.carpet_stains WHERE id = %s', stain_1_id), 'Kabul edilmiş teklifte kullanılan kontrol kanıtı değiştirilemez veya silinemez.'),
            (format('INSERT INTO public.carpet_stains (order_item_id, stain_type_id, reported_by, source, inspection_id, quantity, severity, description) VALUES (%s, %s, %s, %L, %s, 1, %L, %L)', order_item_id, stain_type_id, owner_id, 'facility', accepted_inspection_id, 'light', 'yeni'), 'Kabul edilmiş teklifte kullanılan kontrol kanıtı değiştirilemez veya silinemez.'),
            (format('UPDATE public.carpet_damages SET description = %L WHERE id = %s', 'düzenlendi', damage_1_id), 'Kabul edilmiş teklifte kullanılan kontrol kanıtı değiştirilemez veya silinemez.'),
            (format('DELETE FROM public.carpet_damages WHERE id = %s', damage_1_id), 'Kabul edilmiş teklifte kullanılan kontrol kanıtı değiştirilemez veya silinemez.'),
            (format('INSERT INTO public.carpet_damages (order_item_id, reported_by, source, inspection_id, damage_type, severity, description) VALUES (%s, %s, %L, %s, %L, %L, %L)', order_item_id, owner_id, 'facility', accepted_inspection_id, 'tear', 'light', 'yeni'), 'Kabul edilmiş teklifte kullanılan kontrol kanıtı değiştirilemez veya silinemez.'),
            (format('UPDATE public.media_files SET original_name = %L WHERE id = %s', 'renamed.jpg', media_file_1_id), 'Kabul edilmiş teklifte kullanılan kanıt dosyasının kaydı değiştirilemez veya silinemez.'),
            (format('DELETE FROM public.media_files WHERE id = %s', media_file_1_id), 'Kabul edilmiş teklifte kullanılan kanıt dosyasının kaydı değiştirilemez veya silinemez.'),
            (format('UPDATE public.carpet_observation_photos SET linked_by = %s WHERE id = %s', customer_id, stain_photo_link_id), 'Kabul edilmiş teklifte kullanılan fotoğraf/leke/hasar bağlantısı değiştirilemez.'),
            (format('DELETE FROM public.carpet_observation_photos WHERE id = %s', stain_photo_link_id), 'Kabul edilmiş teklifte kullanılan fotoğraf/leke/hasar bağlantısı değiştirilemez.'),
            (format('INSERT INTO public.carpet_observation_photos (order_item_id, photo_id, stain_id, linked_by) VALUES (%s, %s, %s, %s)', order_item_id, photo_3_id, stain_2_id, owner_id), 'Kabul edilmiş teklifte kullanılan fotoğraf/leke/hasar bağlantısı değiştirilemez.'),
            (format('UPDATE public.carpet_observation_photos SET linked_by = %s WHERE id = %s', customer_id, damage_photo_link_id), 'Kabul edilmiş teklifte kullanılan fotoğraf/leke/hasar bağlantısı değiştirilemez.'),
            (format('DELETE FROM public.carpet_observation_photos WHERE id = %s', damage_photo_link_id), 'Kabul edilmiş teklifte kullanılan fotoğraf/leke/hasar bağlantısı değiştirilemez.'),
            (format('INSERT INTO public.carpet_observation_photos (order_item_id, photo_id, damage_id, linked_by) VALUES (%s, %s, %s, %s)', order_item_id, photo_3_id, damage_2_id, owner_id), 'Kabul edilmiş teklifte kullanılan fotoğraf/leke/hasar bağlantısı değiştirilemez.')
        ) AS mutations(statement, expected)
    LOOP
        rejected := FALSE;
        BEGIN
            EXECUTE mutation_sql;
        EXCEPTION WHEN SQLSTATE 'P0001' THEN
            GET STACKED DIAGNOSTICS rejection_message = MESSAGE_TEXT;
            rejected := rejection_message = expected_message;
        END;

        IF NOT rejected THEN
            RAISE EXCEPTION 'Test başarısız: doğru kanıt koruması çalışmadı: %', mutation_sql;
        END IF;
        mutation_count := mutation_count + 1;
    END LOOP;

    -- Yeni kontrol sürümü kabul edilmiş teklifte kullanılmıyor; yeni kanıt eklenebilir.
    INSERT INTO public.media_files (
        uploaded_by, storage_bucket, storage_key, original_name,
        mime_type, size_bytes
    ) VALUES (
        owner_id, 'test', 'unrelated-' || transaction_tag, 'unrelated.jpg', 'image/jpeg', 100
    ) RETURNING id INTO media_file_unrelated_id;

    INSERT INTO public.carpet_photos (
        order_item_id, media_file_id, inspection_id, phase, caption
    ) VALUES (
        order_item_id, media_file_unrelated_id, unrelated_inspection_id, 'inspection', 'Yeni sürüm kanıtı'
    ) RETURNING id INTO unrelated_photo_id;

    INSERT INTO public.carpet_stains (
        order_item_id, stain_type_id, reported_by, source, inspection_id,
        quantity, severity, description
    ) VALUES (
        order_item_id, stain_type_id, owner_id, 'facility', unrelated_inspection_id,
        1, 'light', 'Yeni sürüm lekesi'
    ) RETURNING id INTO unrelated_stain_id;

    INSERT INTO public.carpet_observation_photos (
        order_item_id, photo_id, stain_id, linked_by
    ) VALUES (order_item_id, unrelated_photo_id, unrelated_stain_id, owner_id);

    IF mutation_count <> 17 THEN
        RAISE EXCEPTION 'Test başarısız: beklenen 17 olumsuz senaryonun % tanesi çalıştı.', mutation_count;
    END IF;

    RAISE NOTICE
        'Başarılı: % kabul edilmiş kanıt değişikliği engellendi; yeni kontrol sürümüne kanıt eklenebildi.',
        mutation_count;
END;
$accepted_quote_evidence_tests$;

ROLLBACK;



-- Gereksinim: database/01-69 SQL dosyaları sırayla kurulmuş olmalı.
-- Test kayıtları tek transaction içinde oluşturulur ve sonunda geri alınır.
BEGIN;

DO $appointment_actor_tests$
DECLARE
    transaction_tag TEXT := RIGHT(txid_current()::TEXT, 12);
    customer_role_id BIGINT;
    owner_id BIGINT;
    admin_id BIGINT;
    customer_id BIGINT;
    other_customer_id BIGINT;
    operations_id BIGINT;
    courier_id BIGINT;
    vendor_id BIGINT;
    operations_staff_id BIGINT;
    courier_staff_id BIGINT;
    order_one_id BIGINT;
    order_two_id BIGINT;
    address_one_id BIGINT;
    address_two_id BIGINT;
    time_slot_id BIGINT;
    customer_appointment_id BIGINT;
    vendor_appointment_id BIGINT;
    rejected BOOLEAN;
BEGIN
    SELECT id INTO customer_role_id
    FROM public.roles
    WHERE code = 'customer';

    IF customer_role_id IS NULL THEN
        RAISE EXCEPTION 'Test için customer rolü bulunamadı.';
    END IF;

    INSERT INTO public.users (full_name, phone_number, password_hash)
    VALUES
        ('Test Firma Sahibi', 't' || transaction_tag || '1', 'test-hash'),
        ('Test Yönetici', 't' || transaction_tag || '2', 'test-hash'),
        ('Test Müşteri', 't' || transaction_tag || '3', 'test-hash'),
        ('Test Diğer Müşteri', 't' || transaction_tag || '4', 'test-hash'),
        ('Test Operasyon', 't' || transaction_tag || '5', 'test-hash'),
        ('Test Kurye', 't' || transaction_tag || '6', 'test-hash')
    RETURNING id INTO owner_id;
    -- Çok satırlı INSERT RETURNING yalnızca ilk kimliği verir; kalan kullanıcıları
    -- benzersiz test telefon numaralarından okuyalım.
    SELECT id INTO admin_id
    FROM public.users WHERE phone_number = 't' || transaction_tag || '2';
    SELECT id INTO customer_id
    FROM public.users WHERE phone_number = 't' || transaction_tag || '3';
    SELECT id INTO other_customer_id
    FROM public.users WHERE phone_number = 't' || transaction_tag || '4';
    SELECT id INTO operations_id
    FROM public.users WHERE phone_number = 't' || transaction_tag || '5';
    SELECT id INTO courier_id
    FROM public.users WHERE phone_number = 't' || transaction_tag || '6';

    INSERT INTO public.user_roles (user_id, role_id)
    VALUES (customer_id, customer_role_id), (other_customer_id, customer_role_id);

    INSERT INTO public.vendors (
        owner_user_id, company_name, phone_number, status, submitted_at,
        reviewed_at, reviewed_by
    )
    VALUES (
        owner_id, 'Test Firma ' || transaction_tag, 'v' || transaction_tag,
        'approved', clock_timestamp(), clock_timestamp(), admin_id
    )
    RETURNING id INTO vendor_id;

    INSERT INTO public.vendor_staff (vendor_id, user_id)
    VALUES (vendor_id, operations_id)
    RETURNING id INTO operations_staff_id;

    INSERT INTO public.vendor_staff (vendor_id, user_id)
    VALUES (vendor_id, courier_id)
    RETURNING id INTO courier_staff_id;

    INSERT INTO public.vendor_staff_roles (staff_id, role_code, assigned_by)
    VALUES
        (operations_staff_id, 'operations_staff', owner_id),
        (courier_staff_id, 'courier', owner_id);

    INSERT INTO public.orders (order_number, customer_id, vendor_id)
    VALUES ('TEST-APPT-' || transaction_tag || '-1', customer_id, vendor_id)
    RETURNING id INTO order_one_id;

    INSERT INTO public.orders (order_number, customer_id, vendor_id)
    VALUES ('TEST-APPT-' || transaction_tag || '-2', customer_id, vendor_id)
    RETURNING id INTO order_two_id;

    INSERT INTO public.order_addresses (
        order_id, address_type, recipient_name, recipient_phone,
        city_name, district_name, neighborhood, address_line
    )
    VALUES (
        order_one_id, 'pickup', 'Test Müşteri', '5550000001',
        'İstanbul', 'Kadıköy', 'Moda', 'Test Sokak No 1'
    )
    RETURNING id INTO address_one_id;

    INSERT INTO public.order_addresses (
        order_id, address_type, recipient_name, recipient_phone,
        city_name, district_name, neighborhood, address_line
    )
    VALUES (
        order_two_id, 'pickup', 'Test Müşteri', '5550000001',
        'İstanbul', 'Kadıköy', 'Moda', 'Test Sokak No 2'
    )
    RETURNING id INTO address_two_id;

    INSERT INTO public.vendor_time_slots (
        vendor_id, slot_type, starts_at, ends_at, max_appointments
    )
    VALUES (
        vendor_id, 'pickup', clock_timestamp() + INTERVAL '3 days',
        clock_timestamp() + INTERVAL '3 days 1 hour', 10
    )
    RETURNING id INTO time_slot_id;

    -- Olumlu: siparişin aktif müşterisi kendi müşteri önerisini açabilir.
    INSERT INTO public.appointments (
        order_id, vendor_id, time_slot_id, address_id, appointment_type,
        proposal_source, requested_by
    )
    VALUES (
        order_one_id, vendor_id, time_slot_id, address_one_id, 'pickup',
        'customer', customer_id
    )
    RETURNING id INTO customer_appointment_id;

    -- Olumsuz: başka bir aktif müşteri bu sipariş için talep açamaz.
    rejected := FALSE;
    BEGIN
        INSERT INTO public.appointments (
            order_id, vendor_id, time_slot_id, address_id, appointment_type,
            proposal_source, requested_by
        )
        VALUES (
            order_one_id, vendor_id, time_slot_id, address_one_id, 'pickup',
            'customer', other_customer_id
        );
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        rejected := TRUE;
    END;
    IF NOT rejected THEN
        RAISE EXCEPTION 'Test başarısız: başka müşteri randevu talebi oluşturabildi.';
    END IF;

    -- Olumsuz: müşteri önerisini başka bir müşteri onaylayamaz.
    rejected := FALSE;
    BEGIN
        UPDATE public.appointments
           SET status = 'confirmed', confirmed_by = other_customer_id
         WHERE id = customer_appointment_id;
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        rejected := TRUE;
    END;
    IF NOT rejected THEN
        RAISE EXCEPTION 'Test başarısız: başka müşteri randevuyu onaylayabildi.';
    END IF;

    -- Olumlu: firmanın aktif operasyon personeli müşteri talebini onaylayabilir.
    UPDATE public.appointments
       SET status = 'confirmed', confirmed_by = operations_id
     WHERE id = customer_appointment_id;

    -- Olumsuz: kurye rolü randevu yöneticisi yetkisi vermediğinden firma önerisi açamaz.
    rejected := FALSE;
    BEGIN
        INSERT INTO public.appointments (
            order_id, vendor_id, time_slot_id, address_id, appointment_type,
            proposal_source, requested_by
        )
        VALUES (
            order_two_id, vendor_id, time_slot_id, address_two_id, 'pickup',
            'vendor', courier_id
        );
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        rejected := TRUE;
    END;
    IF NOT rejected THEN
        RAISE EXCEPTION 'Test başarısız: randevu yöneticisi olmayan kurye firma önerisi açabildi.';
    END IF;

    -- Olumlu: aktif operasyon personeli firma önerisi oluşturabilir.
    INSERT INTO public.appointments (
        order_id, vendor_id, time_slot_id, address_id, appointment_type,
        proposal_source, requested_by
    )
    VALUES (
        order_two_id, vendor_id, time_slot_id, address_two_id, 'pickup',
        'vendor', operations_id
    )
    RETURNING id INTO vendor_appointment_id;

    -- Olumsuz: firma tarafı kendi önerisini onaylayamaz; karşı taraf olan müşteri onaylamalıdır.
    rejected := FALSE;
    BEGIN
        UPDATE public.appointments
           SET status = 'confirmed', confirmed_by = owner_id
         WHERE id = vendor_appointment_id;
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        rejected := TRUE;
    END;
    IF NOT rejected THEN
        RAISE EXCEPTION 'Test başarısız: firma kullanıcısı kendi firma önerisini onaylayabildi.';
    END IF;

    -- Olumlu: siparişin aktif müşterisi firma önerisini onaylayabilir.
    UPDATE public.appointments
       SET status = 'confirmed', confirmed_by = customer_id
     WHERE id = vendor_appointment_id;

    RAISE NOTICE 'Başarılı: randevu aktör yetkisi için olumlu ve olumsuz SQL senaryoları geçti.';
END;
$appointment_actor_tests$;

ROLLBACK;

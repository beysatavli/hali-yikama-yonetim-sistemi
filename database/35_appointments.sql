BEGIN;

ALTER TABLE orders
ADD CONSTRAINT orders_id_vendor_unique UNIQUE (id, vendor_id);

ALTER TABLE order_addresses
ADD CONSTRAINT order_addresses_id_order_type_unique
    UNIQUE (id, order_id, address_type);

CREATE TABLE appointments (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    vendor_id BIGINT NOT NULL,
    time_slot_id BIGINT NOT NULL,
    address_id BIGINT NOT NULL,
    appointment_type VARCHAR(20) NOT NULL,

    proposal_source VARCHAR(20) NOT NULL DEFAULT 'customer',
    requested_by BIGINT NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    confirmed_by BIGINT REFERENCES users (id) ON DELETE RESTRICT,
    confirmed_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL DEFAULT 'requested',
    notes TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (order_id, vendor_id)
        REFERENCES orders (id, vendor_id) ON DELETE RESTRICT,
    FOREIGN KEY (time_slot_id, vendor_id, appointment_type)
        REFERENCES vendor_time_slots (id, vendor_id, slot_type)
        ON DELETE RESTRICT,
    FOREIGN KEY (address_id, order_id, appointment_type)
        REFERENCES order_addresses (id, order_id, address_type)
        ON DELETE RESTRICT,

    UNIQUE (id, vendor_id),
    CHECK (proposal_source IN ('customer', 'vendor')),
    CHECK (status IN ('requested', 'confirmed', 'completed', 'cancelled', 'rejected')),
    CHECK (
        (confirmed_by IS NULL AND confirmed_at IS NULL)
        OR (confirmed_by IS NOT NULL AND confirmed_at IS NOT NULL)
    ),
    CHECK (status NOT IN ('confirmed', 'completed') OR confirmed_at IS NOT NULL),
    CHECK (status NOT IN ('requested', 'rejected') OR confirmed_at IS NULL),
    CHECK (confirmed_by IS NULL OR confirmed_by <> requested_by)
);

-- Aynı siparişin aynı türde birden fazla açık randevusu olamaz.
CREATE UNIQUE INDEX appointments_one_per_order_type
    ON appointments (order_id, appointment_type)
    WHERE status IN ('requested', 'confirmed', 'completed');

CREATE INDEX appointments_slot_status_idx ON appointments (time_slot_id, status);
CREATE INDEX appointments_address_idx ON appointments (address_id, order_id, appointment_type);
CREATE INDEX appointments_order_vendor_idx ON appointments (order_id, vendor_id);
CREATE INDEX appointments_requested_by_idx ON appointments (requested_by);
CREATE INDEX appointments_confirmed_by_idx ON appointments (confirmed_by);

CREATE FUNCTION guard_appointment()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    selected_slot public.vendor_time_slots%ROWTYPE;
    occupied_count BIGINT;
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Randevu geçmişi silinemez; iptal durumunu kullanın.';
    END IF;

    IF TG_OP = 'INSERT' AND NEW.status <> 'requested' THEN
        RAISE EXCEPTION 'Yeni randevu requested durumunda oluşturulmalıdır.';
    END IF;

    IF TG_OP = 'UPDATE' THEN
        IF (NEW.order_id, NEW.vendor_id, NEW.time_slot_id, NEW.address_id,
            NEW.appointment_type, NEW.proposal_source, NEW.requested_by, NEW.created_at)
           IS DISTINCT FROM
           (OLD.order_id, OLD.vendor_id, OLD.time_slot_id, OLD.address_id,
            OLD.appointment_type, OLD.proposal_source, OLD.requested_by, OLD.created_at) THEN
            RAISE EXCEPTION 'Randevu bilgilerini taşımak yerine eski kaydı iptal edip yeni kayıt oluşturun.';
        END IF;

        IF OLD.status IN ('completed', 'cancelled', 'rejected')
           AND (to_jsonb(NEW) - 'updated_at')
               IS DISTINCT FROM (to_jsonb(OLD) - 'updated_at') THEN
            RAISE EXCEPTION 'Sonuçlanmış randevu değiştirilemez.';
        END IF;

        IF NEW.status <> OLD.status AND NOT (
            (OLD.status = 'requested' AND NEW.status IN ('confirmed', 'cancelled', 'rejected'))
            OR (OLD.status = 'confirmed' AND NEW.status IN ('completed', 'cancelled'))
        ) THEN
            RAISE EXCEPTION 'Geçersiz randevu durum geçişi.';
        END IF;

        IF OLD.confirmed_at IS NOT NULL
           AND (NEW.confirmed_at, NEW.confirmed_by)
               IS DISTINCT FROM (OLD.confirmed_at, OLD.confirmed_by) THEN
            RAISE EXCEPTION 'Randevu onay bilgisi değiştirilemez.';
        END IF;

        IF OLD.status = 'requested' AND NEW.status = 'confirmed' THEN
            IF NEW.confirmed_by IS NULL THEN
                RAISE EXCEPTION 'Randevuyu onaylayan kullanıcı belirtilmelidir.';
            END IF;
            NEW.confirmed_at := clock_timestamp();
        END IF;
    END IF;

    -- Aynı saat aralığı için eşzamanlı rezervasyonları sıraya alır.
    SELECT * INTO selected_slot FROM public.vendor_time_slots
    WHERE id = NEW.time_slot_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Saat aralığı bulunamadı.'; END IF;

    IF TG_OP = 'INSERT' AND (
        NOT selected_slot.is_active OR selected_slot.starts_at <= clock_timestamp()
    ) THEN
        RAISE EXCEPTION 'Yeni randevu için açık ve gelecekteki bir saat aralığı seçin.';
    END IF;

    IF NEW.status IN ('requested', 'confirmed', 'completed') THEN
        SELECT COUNT(*) INTO occupied_count FROM public.appointments
        WHERE time_slot_id = NEW.time_slot_id AND id <> NEW.id
          AND status IN ('requested', 'confirmed', 'completed');
        IF occupied_count >= selected_slot.max_appointments THEN
            RAISE EXCEPTION 'Bu saat aralığının randevu kapasitesi dolu.';
        END IF;
    END IF;

    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER appointments_guard_trigger
BEFORE INSERT OR UPDATE OR DELETE ON appointments
FOR EACH ROW EXECUTE FUNCTION guard_appointment();

-- Randevu alındıktan sonra saat aralığının geçmişini korur.
CREATE FUNCTION guard_booked_time_slot()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE occupied_count BIGINT;
BEGIN
    IF (NEW.vendor_id, NEW.slot_type, NEW.starts_at, NEW.ends_at)
       IS DISTINCT FROM (OLD.vendor_id, OLD.slot_type, OLD.starts_at, OLD.ends_at)
       AND EXISTS (SELECT 1 FROM public.appointments WHERE time_slot_id = OLD.id) THEN
        RAISE EXCEPTION 'Randevusu bulunan saat aralığının firma, tür veya saatleri değiştirilemez.';
    END IF;

    SELECT COUNT(*) INTO occupied_count FROM public.appointments
    WHERE time_slot_id = OLD.id AND status IN ('requested', 'confirmed', 'completed');
    IF NEW.max_appointments < occupied_count THEN
        RAISE EXCEPTION 'Kapasite, mevcut randevu sayısının altına indirilemez.';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER vendor_time_slots_booking_guard_trigger
BEFORE UPDATE ON vendor_time_slots
FOR EACH ROW EXECUTE FUNCTION guard_booked_time_slot();

COMMIT;

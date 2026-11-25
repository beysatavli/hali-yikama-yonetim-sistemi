BEGIN;

-- Veritabanı katmanında randevu taraflarının kimliğini ve yetkisini doğrular.
CREATE OR REPLACE FUNCTION public.is_active_appointment_customer(
    target_user_id BIGINT
)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.users u
        JOIN public.user_roles ur ON ur.user_id = u.id
        JOIN public.roles r ON r.id = ur.role_id
        WHERE u.id = target_user_id
          AND u.is_active IS TRUE
          AND u.deleted_at IS NULL
          AND r.code = 'customer'
    );
$$;

-- Backend appointment_access.APPOINTMENT_MANAGER_ROLES ile aynı yetkileri kullanır.
CREATE OR REPLACE FUNCTION public.is_active_appointment_vendor_actor(
    target_vendor_id BIGINT,
    target_user_id BIGINT
)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.vendors v
        JOIN public.users u ON u.id = v.owner_user_id
        WHERE v.id = target_vendor_id
          AND v.status = 'approved'
          AND v.deleted_at IS NULL
          AND u.id = target_user_id
          AND u.is_active IS TRUE
          AND u.deleted_at IS NULL
    )
    OR EXISTS (
        SELECT 1
        FROM public.vendors v
        JOIN public.vendor_staff s ON s.vendor_id = v.id
        JOIN public.users u ON u.id = s.user_id
        JOIN public.vendor_staff_roles sr ON sr.staff_id = s.id
        WHERE v.id = target_vendor_id
          AND v.status = 'approved'
          AND v.deleted_at IS NULL
          AND u.id = target_user_id
          AND u.is_active IS TRUE
          AND u.deleted_at IS NULL
          AND s.is_active IS TRUE
          AND s.joined_at <= CURRENT_TIMESTAMP
          AND s.left_at IS NULL
          AND sr.revoked_at IS NULL
          AND sr.role_code IN ('vendor_manager', 'operations_staff')
    );
$$;

CREATE OR REPLACE FUNCTION public.guard_appointment_actor_authorization()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    order_customer_id BIGINT;
BEGIN
    SELECT o.customer_id
      INTO order_customer_id
      FROM public.orders o
     WHERE o.id = NEW.order_id
       AND o.vendor_id = NEW.vendor_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Randevu için sipariş ve firma eşleşmesi bulunamadı.';
    END IF;

    IF NEW.proposal_source = 'customer' THEN
        IF NEW.requested_by <> order_customer_id
           OR NOT public.is_active_appointment_customer(NEW.requested_by) THEN
            RAISE EXCEPTION 'Müşteri önerisini yalnızca siparişin aktif müşterisi oluşturabilir.';
        END IF;
    ELSIF NEW.proposal_source = 'vendor' THEN
        IF NOT public.is_active_appointment_vendor_actor(NEW.vendor_id, NEW.requested_by) THEN
            RAISE EXCEPTION 'Firma önerisini yalnızca ilgili firmanın aktif sahibi veya yetkili personeli oluşturabilir.';
        END IF;
    ELSE
        RAISE EXCEPTION 'Geçersiz randevu öneri kaynağı.';
    END IF;

    IF NEW.confirmed_by IS NOT NULL THEN
        IF NEW.proposal_source = 'customer' THEN
            IF NOT public.is_active_appointment_vendor_actor(NEW.vendor_id, NEW.confirmed_by) THEN
                RAISE EXCEPTION 'Müşteri önerisini yalnızca ilgili firmanın aktif sahibi veya yetkili personeli onaylayabilir.';
            END IF;
        ELSIF NEW.confirmed_by <> order_customer_id
              OR NOT public.is_active_appointment_customer(NEW.confirmed_by) THEN
            RAISE EXCEPTION 'Firma önerisini yalnızca siparişin aktif müşterisi onaylayabilir.';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS appointments_actor_authorization_guard
    ON public.appointments;

CREATE TRIGGER appointments_actor_authorization_guard
BEFORE INSERT OR UPDATE ON public.appointments
FOR EACH ROW
EXECUTE FUNCTION public.guard_appointment_actor_authorization();

COMMIT;

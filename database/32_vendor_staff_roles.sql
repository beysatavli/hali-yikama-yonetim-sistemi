BEGIN;

CREATE TABLE vendor_staff_roles (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    staff_id BIGINT NOT NULL,
    role_code VARCHAR(50) NOT NULL,
    assigned_by BIGINT NOT NULL,
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    revoked_by BIGINT,
    revoked_at TIMESTAMPTZ,

    FOREIGN KEY (staff_id)
        REFERENCES vendor_staff (id) ON DELETE RESTRICT,
    FOREIGN KEY (role_code)
        REFERENCES roles (code) ON DELETE RESTRICT,
    FOREIGN KEY (assigned_by)
        REFERENCES users (id) ON DELETE RESTRICT,
    FOREIGN KEY (revoked_by)
        REFERENCES users (id) ON DELETE RESTRICT,

    CHECK (role_code IN (
        'vendor_owner', 'vendor_manager', 'operations_staff',
        'courier', 'quality_control'
    )),
    CHECK (
        (revoked_at IS NULL AND revoked_by IS NULL)
        OR (revoked_at IS NOT NULL AND revoked_by IS NOT NULL
            AND revoked_at >= assigned_at)
    )
);

-- Aynı görev aynı personele aktif olarak iki kez atanamaz.
CREATE UNIQUE INDEX vendor_staff_roles_active_unique
    ON vendor_staff_roles (staff_id, role_code)
    WHERE revoked_at IS NULL;

CREATE INDEX vendor_staff_roles_role_idx ON vendor_staff_roles (role_code);
CREATE INDEX vendor_staff_roles_assigner_idx ON vendor_staff_roles (assigned_by);
CREATE INDEX vendor_staff_roles_revoker_idx ON vendor_staff_roles (revoked_by);

CREATE FUNCTION guard_vendor_staff_role()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    member_user_id BIGINT;
    owner_user_id BIGINT;
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Görev geçmişi silinemez; görevi kaldırma bilgisi girin.';
    END IF;

    IF TG_OP = 'UPDATE' THEN
        IF (NEW.staff_id, NEW.role_code, NEW.assigned_by, NEW.assigned_at)
           IS DISTINCT FROM
           (OLD.staff_id, OLD.role_code, OLD.assigned_by, OLD.assigned_at) THEN
            RAISE EXCEPTION 'Görev atama bilgileri değiştirilemez.';
        END IF;

        IF OLD.revoked_at IS NOT NULL AND NEW IS DISTINCT FROM OLD THEN
            RAISE EXCEPTION 'Kaldırılmış görev değiştirilemez; yeni atama ekleyin.';
        END IF;

        IF OLD.revoked_at IS NULL AND NEW.revoked_by IS NOT NULL THEN
            NEW.revoked_at := clock_timestamp();
        END IF;
        RETURN NEW;
    END IF;

    IF NEW.revoked_at IS NOT NULL OR NEW.revoked_by IS NOT NULL THEN
        RAISE EXCEPTION 'Yeni görev aktif olarak atanmalıdır.';
    END IF;

    SELECT s.user_id, v.owner_user_id INTO member_user_id, owner_user_id
    FROM public.vendor_staff s
    JOIN public.vendors v ON v.id = s.vendor_id
    JOIN public.users u ON u.id = s.user_id
    WHERE s.id = NEW.staff_id AND s.is_active = TRUE
      AND s.joined_at <= clock_timestamp() AND s.left_at IS NULL
      AND u.is_active = TRUE AND u.deleted_at IS NULL;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Aktif personel ve kullanıcı kaydı bulunamadı.';
    END IF;

    IF NEW.role_code = 'vendor_owner' AND member_user_id <> owner_user_id THEN
        RAISE EXCEPTION 'Firma sahibi görevi yalnızca firmanın sahibine atanabilir.';
    END IF;

    NEW.assigned_at := clock_timestamp();
    RETURN NEW;
END;
$$;

CREATE TRIGGER vendor_staff_roles_guard_trigger
BEFORE INSERT OR UPDATE OR DELETE ON vendor_staff_roles
FOR EACH ROW EXECUTE FUNCTION guard_vendor_staff_role();

-- Fiziksel kontrolü yalnızca ilgili firmanın yetkili kişisi kaydedebilir.
CREATE FUNCTION validate_inspection_staff()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    target_vendor_id BIGINT;
    owner_user_id BIGINT;
BEGIN
    SELECT o.vendor_id, v.owner_user_id INTO target_vendor_id, owner_user_id
    FROM public.order_items oi
    JOIN public.orders o ON o.id = oi.order_id
    JOIN public.vendors v ON v.id = o.vendor_id
    WHERE oi.id = NEW.order_item_id;

    IF NOT FOUND THEN RAISE EXCEPTION 'Sipariş halısı bulunamadı.'; END IF;

    IF NOT EXISTS (
        SELECT 1 FROM public.users
        WHERE id = NEW.inspected_by AND is_active = TRUE AND deleted_at IS NULL
    ) THEN
        RAISE EXCEPTION 'Kontrolü yapan kullanıcı aktif olmalıdır.';
    END IF;

    IF NEW.inspected_by = owner_user_id THEN RETURN NEW; END IF;

    IF NOT EXISTS (
        SELECT 1 FROM public.vendor_staff s
        JOIN public.vendor_staff_roles sr ON sr.staff_id = s.id
        WHERE s.vendor_id = target_vendor_id AND s.user_id = NEW.inspected_by
          AND s.is_active = TRUE AND s.left_at IS NULL
          AND s.joined_at <= clock_timestamp() AND sr.revoked_at IS NULL
          AND sr.role_code IN ('vendor_manager', 'operations_staff', 'quality_control')
    ) THEN
        RAISE EXCEPTION 'Bu firmada fiziksel kontrol için yetkili personel değilsiniz.';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER carpet_inspections_staff_trigger
BEFORE INSERT ON carpet_inspections
FOR EACH ROW EXECUTE FUNCTION validate_inspection_staff();

COMMIT;

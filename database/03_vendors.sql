BEGIN;

CREATE TABLE vendors (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    owner_user_id BIGINT NOT NULL,

    company_name VARCHAR(150) NOT NULL,
    description TEXT,
    phone_number VARCHAR(20) NOT NULL,
    email VARCHAR(254),
    logo_url TEXT,

    -- Firmanın minimum sipariş tutarı.
    minimum_order_amount NUMERIC(12, 2) NOT NULL DEFAULT 0,

    -- Tahmini hizmet süresi: gün olarak.
    estimated_service_days INTEGER,

    -- Yüzde olarak komisyon: 15.00 değeri %15 anlamına gelir.
    commission_rate NUMERIC(5, 2) NOT NULL DEFAULT 0,

    -- Başvuru ve firma hesabı durumu.
    status VARCHAR(20) NOT NULL DEFAULT 'draft',

    submitted_at TIMESTAMPTZ,
    reviewed_at TIMESTAMPTZ,
    reviewed_by BIGINT,
    review_note TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ,

    CONSTRAINT vendors_owner_fk
        FOREIGN KEY (owner_user_id)
        REFERENCES users (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendors_reviewer_fk
        FOREIGN KEY (reviewed_by)
        REFERENCES users (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendors_company_name_check
        CHECK (CHAR_LENGTH(TRIM(company_name)) >= 2),

    CONSTRAINT vendors_phone_check
        CHECK (
            phone_number = TRIM(phone_number)
            AND CHAR_LENGTH(phone_number) > 0
        ),

    CONSTRAINT vendors_email_check
        CHECK (
            email IS NULL
            OR CHAR_LENGTH(TRIM(email)) > 0
        ),

    CONSTRAINT vendors_minimum_order_check
        CHECK (minimum_order_amount >= 0),

    CONSTRAINT vendors_service_days_check
        CHECK (
            estimated_service_days IS NULL
            OR estimated_service_days > 0
        ),

    CONSTRAINT vendors_commission_check
        CHECK (commission_rate BETWEEN 0 AND 100),

    CONSTRAINT vendors_status_check
        CHECK (
            status IN (
                'draft',
                'pending',
                'approved',
                'rejected',
                'suspended',
                'inactive'
            )
        ),

    CONSTRAINT vendors_review_fields_check
        CHECK (
            (reviewed_at IS NULL AND reviewed_by IS NULL)
            OR
            (reviewed_at IS NOT NULL AND reviewed_by IS NOT NULL)
        ),

    CONSTRAINT vendors_review_required_check
        CHECK (
            status NOT IN ('approved', 'rejected')
            OR (
                reviewed_at IS NOT NULL
                AND reviewed_by IS NOT NULL
            )
        ),

    CONSTRAINT vendors_deleted_account_check
        CHECK (
            deleted_at IS NULL
            OR status = 'inactive'
        )
);


-- Bir kullanıcıya ait firmaları bulmayı hızlandırır.
CREATE INDEX vendors_owner_user_id_idx
    ON vendors (owner_user_id);

-- Başvuru ve onay durumuna göre listelemeyi hızlandırır.
CREATE INDEX vendors_status_idx
    ON vendors (status);

CREATE INDEX vendors_reviewed_by_idx
    ON vendors (reviewed_by);


-- Firma bilgileri değiştiğinde güncelleme tarihini yeniler.
CREATE FUNCTION set_vendors_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER vendors_updated_at_trigger
BEFORE UPDATE ON vendors
FOR EACH ROW
EXECUTE FUNCTION set_vendors_updated_at();

COMMIT;

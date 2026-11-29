BEGIN;

-- Firma kampanyaları veya platform genelindeki kampanyalar.
CREATE TABLE public.campaigns (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    vendor_id BIGINT,
    created_by BIGINT NOT NULL,

    campaign_type VARCHAR(30) NOT NULL,
    name VARCHAR(120) NOT NULL,
    description TEXT,
    campaign_code VARCHAR(40),

    discount_type VARCHAR(20),
    discount_value NUMERIC(12, 2),
    minimum_order_amount NUMERIC(12, 2) NOT NULL DEFAULT 0,
    maximum_discount_amount NUMERIC(12, 2),

    starts_at TIMESTAMPTZ NOT NULL,
    ends_at TIMESTAMPTZ NOT NULL,
    maximum_redemptions INTEGER,
    status VARCHAR(20) NOT NULL DEFAULT 'draft',

    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT campaigns_vendor_fk
        FOREIGN KEY (vendor_id)
        REFERENCES public.vendors (id)
        ON DELETE RESTRICT,

    CONSTRAINT campaigns_creator_fk
        FOREIGN KEY (created_by)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CONSTRAINT campaigns_type_check
        CHECK (campaign_type IN ('discount', 'featured_vendor')),

    CONSTRAINT campaigns_name_check
        CHECK (CHAR_LENGTH(TRIM(name)) > 0),

    CONSTRAINT campaigns_description_check
        CHECK (description IS NULL OR CHAR_LENGTH(TRIM(description)) > 0),

    CONSTRAINT campaigns_code_check
        CHECK (
            campaign_code IS NULL
            OR (
                campaign_code = UPPER(TRIM(campaign_code))
                AND CHAR_LENGTH(campaign_code) BETWEEN 3 AND 40
            )
        ),

    CONSTRAINT campaigns_discount_fields_check
        CHECK (
            (
                campaign_type = 'discount'
                AND discount_type IS NOT NULL
                AND discount_type IN ('percentage', 'fixed_amount')
                AND discount_value IS NOT NULL
                AND discount_value > 0
                AND discount_value <> 'NaN'::NUMERIC
                AND (
                    (discount_type = 'percentage' AND discount_value <= 100)
                    OR discount_type = 'fixed_amount'
                )
            )
            OR
            (
                campaign_type = 'featured_vendor'
                AND vendor_id IS NOT NULL
                AND discount_type IS NULL
                AND discount_value IS NULL
                AND maximum_discount_amount IS NULL
            )
        ),

    CONSTRAINT campaigns_discount_cap_check
        CHECK (
            maximum_discount_amount IS NULL
            OR (
                discount_type = 'percentage'
                AND maximum_discount_amount > 0
                AND maximum_discount_amount <> 'NaN'::NUMERIC
            )
        ),

    CONSTRAINT campaigns_minimum_order_check
        CHECK (
            minimum_order_amount >= 0
            AND minimum_order_amount <> 'NaN'::NUMERIC
        ),

    CONSTRAINT campaigns_period_check
        CHECK (
            isfinite(starts_at)
            AND isfinite(ends_at)
            AND ends_at > starts_at
        ),

    CONSTRAINT campaigns_redemption_limit_check
        CHECK (
            maximum_redemptions IS NULL
            OR maximum_redemptions > 0
        ),

    CONSTRAINT campaigns_status_check
        CHECK (status IN ('draft', 'active', 'paused', 'ended'))
);

-- Kodlu kampanyalarda kod benzersizdir; kodsuz kampanyalar birden fazla olabilir.
CREATE UNIQUE INDEX campaigns_code_unique
    ON public.campaigns (LOWER(campaign_code))
    WHERE campaign_code IS NOT NULL;

CREATE INDEX campaigns_vendor_status_period_idx
    ON public.campaigns (vendor_id, status, starts_at, ends_at);

CREATE INDEX campaigns_active_period_idx
    ON public.campaigns (starts_at, ends_at)
    WHERE status = 'active';

CREATE OR REPLACE FUNCTION public.set_campaigns_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$$;

CREATE TRIGGER campaigns_updated_at
BEFORE UPDATE ON public.campaigns
FOR EACH ROW
EXECUTE FUNCTION public.set_campaigns_updated_at();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'campaigns') AS tablo_sayisi,
    (SELECT COUNT(*)
     FROM pg_trigger
     WHERE tgrelid = 'public.campaigns'::regclass
       AND NOT tgisinternal) AS tetikleyici_sayisi;

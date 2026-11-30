BEGIN;

-- Platformun firma abonelik paketleri.
CREATE TABLE public.subscription_plans (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    plan_code VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    description TEXT,

    monthly_price NUMERIC(12, 2),
    annual_price NUMERIC(12, 2),
    trial_days SMALLINT NOT NULL DEFAULT 0,
    max_staff_count INTEGER,
    max_monthly_orders INTEGER,
    sponsored_listing BOOLEAN NOT NULL DEFAULT FALSE,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT subscription_plans_code_check
        CHECK (
            plan_code = LOWER(TRIM(plan_code))
            AND CHAR_LENGTH(plan_code) BETWEEN 2 AND 40
        ),

    CONSTRAINT subscription_plans_name_check
        CHECK (CHAR_LENGTH(TRIM(name)) > 0),

    CONSTRAINT subscription_plans_description_check
        CHECK (description IS NULL OR CHAR_LENGTH(TRIM(description)) > 0),

    CONSTRAINT subscription_plans_price_check
        CHECK (
            (monthly_price IS NULL OR
                (monthly_price >= 0 AND monthly_price <> 'NaN'::NUMERIC))
            AND
            (annual_price IS NULL OR
                (annual_price >= 0 AND annual_price <> 'NaN'::NUMERIC))
            AND
            (monthly_price IS NOT NULL OR annual_price IS NOT NULL)
        ),

    CONSTRAINT subscription_plans_trial_days_check
        CHECK (trial_days >= 0),

    CONSTRAINT subscription_plans_staff_limit_check
        CHECK (max_staff_count IS NULL OR max_staff_count > 0),

    CONSTRAINT subscription_plans_order_limit_check
        CHECK (max_monthly_orders IS NULL OR max_monthly_orders > 0)
);

-- Her satır bir firma aboneliğinin güncel durumunu ve fiyat anındaki tutarını tutar.
CREATE TABLE public.vendor_subscriptions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    vendor_id BIGINT NOT NULL,
    plan_id BIGINT NOT NULL,

    plan_code_snapshot VARCHAR(40) NOT NULL,
    plan_name_snapshot VARCHAR(100) NOT NULL,
    billing_interval VARCHAR(10) NOT NULL,
    amount_per_period NUMERIC(12, 2) NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'TRY',

    status VARCHAR(20) NOT NULL DEFAULT 'trialing',
    starts_at TIMESTAMPTZ NOT NULL,
    current_period_starts_at TIMESTAMPTZ NOT NULL,
    current_period_ends_at TIMESTAMPTZ NOT NULL,
    trial_ends_at TIMESTAMPTZ,
    cancel_at_period_end BOOLEAN NOT NULL DEFAULT FALSE,
    cancelled_at TIMESTAMPTZ,
    provider_subscription_reference VARCHAR(255),

    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT vendor_subscriptions_vendor_fk
        FOREIGN KEY (vendor_id)
        REFERENCES public.vendors (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_subscriptions_plan_fk
        FOREIGN KEY (plan_id)
        REFERENCES public.subscription_plans (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_subscriptions_plan_code_check
        CHECK (CHAR_LENGTH(TRIM(plan_code_snapshot)) > 0),

    CONSTRAINT vendor_subscriptions_plan_name_check
        CHECK (CHAR_LENGTH(TRIM(plan_name_snapshot)) > 0),

    CONSTRAINT vendor_subscriptions_interval_check
        CHECK (billing_interval IN ('monthly', 'annual')),

    CONSTRAINT vendor_subscriptions_amount_check
        CHECK (
            amount_per_period >= 0
            AND amount_per_period <> 'NaN'::NUMERIC
        ),

    CONSTRAINT vendor_subscriptions_currency_check
        CHECK (currency = 'TRY'),

    CONSTRAINT vendor_subscriptions_status_check
        CHECK (
            status IN ('trialing', 'active', 'past_due', 'cancelled', 'expired')
        ),

    CONSTRAINT vendor_subscriptions_period_check
        CHECK (
            isfinite(starts_at)
            AND isfinite(current_period_starts_at)
            AND isfinite(current_period_ends_at)
            AND current_period_ends_at > current_period_starts_at
            AND current_period_starts_at >= starts_at
        ),

    CONSTRAINT vendor_subscriptions_trial_check
        CHECK (trial_ends_at IS NULL OR isfinite(trial_ends_at)),

    CONSTRAINT vendor_subscriptions_cancelled_check
        CHECK (
            (status = 'cancelled' AND cancelled_at IS NOT NULL)
            OR (status <> 'cancelled' AND cancelled_at IS NULL)
        ),

    CONSTRAINT vendor_subscriptions_provider_reference_check
        CHECK (
            provider_subscription_reference IS NULL
            OR CHAR_LENGTH(TRIM(provider_subscription_reference)) > 0
        )
);

-- Bir firmanın aynı anda birden fazla açık aboneliği olamaz.
CREATE UNIQUE INDEX vendor_subscriptions_one_current_per_vendor
    ON public.vendor_subscriptions (vendor_id)
    WHERE status IN ('trialing', 'active', 'past_due');

CREATE INDEX vendor_subscriptions_status_period_idx
    ON public.vendor_subscriptions (status, current_period_ends_at);

CREATE OR REPLACE FUNCTION public.set_subscription_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$$;

CREATE TRIGGER subscription_plans_updated_at
BEFORE UPDATE ON public.subscription_plans
FOR EACH ROW
EXECUTE FUNCTION public.set_subscription_updated_at();

CREATE TRIGGER vendor_subscriptions_updated_at
BEFORE UPDATE ON public.vendor_subscriptions
FOR EACH ROW
EXECUTE FUNCTION public.set_subscription_updated_at();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name IN ('subscription_plans', 'vendor_subscriptions')) AS tablo_sayisi,
    (SELECT COUNT(*)
     FROM pg_trigger
     WHERE tgrelid IN (
         'public.subscription_plans'::regclass,
         'public.vendor_subscriptions'::regclass
     )
       AND NOT tgisinternal) AS tetikleyici_sayisi;

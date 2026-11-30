BEGIN;

CREATE TABLE IF NOT EXISTS public.vendor_commissions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payment_id BIGINT NOT NULL UNIQUE,
    order_id BIGINT NOT NULL,
    vendor_id BIGINT NOT NULL,
    gross_amount NUMERIC(20, 2) NOT NULL,
    commission_rate NUMERIC(5, 2) NOT NULL,
    commission_amount NUMERIC(20, 2)
        GENERATED ALWAYS AS (
            ROUND(gross_amount * commission_rate / 100, 2)
        ) STORED,
    vendor_net_amount NUMERIC(20, 2)
        GENERATED ALWAYS AS (
            gross_amount - ROUND(gross_amount * commission_rate / 100, 2)
        ) STORED,
    currency VARCHAR(3) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT vendor_commissions_payment_fk
        FOREIGN KEY (payment_id)
        REFERENCES public.payments (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_commissions_order_vendor_fk
        FOREIGN KEY (order_id, vendor_id)
        REFERENCES public.orders (id, vendor_id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_commissions_amount_check
        CHECK (
            gross_amount >= 0
            AND gross_amount <> 'NaN'::NUMERIC
        ),

    CONSTRAINT vendor_commissions_rate_check
        CHECK (
            commission_rate BETWEEN 0 AND 100
            AND commission_rate <> 'NaN'::NUMERIC
        ),

    CONSTRAINT vendor_commissions_currency_check
        CHECK (currency = 'TRY')
);

CREATE INDEX IF NOT EXISTS vendor_commissions_vendor_created_idx
    ON public.vendor_commissions (vendor_id, created_at DESC);

-- Komisyon bilgilerini yalnızca başarılı ödemeden ve ilgili firmadan alır.
CREATE OR REPLACE FUNCTION public.prepare_vendor_commission()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    SELECT
        p.order_id,
        o.vendor_id,
        p.amount,
        v.commission_rate,
        p.currency
    INTO
        NEW.order_id,
        NEW.vendor_id,
        NEW.gross_amount,
        NEW.commission_rate,
        NEW.currency
    FROM public.payments AS p
    JOIN public.orders AS o ON o.id = p.order_id
    JOIN public.vendors AS v ON v.id = o.vendor_id
    WHERE p.id = NEW.payment_id
      AND p.status = 'succeeded'
    FOR UPDATE OF p;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Komisyon yalnızca başarılı ödeme için oluşturulabilir.';
    END IF;

    NEW.created_at := clock_timestamp();
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.create_vendor_commission_for_successful_payment()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.status = 'succeeded'
       AND (
           TG_OP = 'INSERT'
           OR OLD.status IS DISTINCT FROM 'succeeded'
       ) THEN
        INSERT INTO public.vendor_commissions (payment_id)
        VALUES (NEW.id)
        ON CONFLICT (payment_id) DO NOTHING;
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.protect_vendor_commission()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Komisyon hesap kaydı değiştirilemez veya silinemez.';
END;
$$;

DROP TRIGGER IF EXISTS vendor_commissions_prepare
    ON public.vendor_commissions;

CREATE TRIGGER vendor_commissions_prepare
BEFORE INSERT
ON public.vendor_commissions
FOR EACH ROW
EXECUTE FUNCTION public.prepare_vendor_commission();

DROP TRIGGER IF EXISTS payments_vendor_commission
    ON public.payments;

CREATE TRIGGER payments_vendor_commission
AFTER INSERT OR UPDATE OF status
ON public.payments
FOR EACH ROW
EXECUTE FUNCTION public.create_vendor_commission_for_successful_payment();

DROP TRIGGER IF EXISTS vendor_commissions_immutable
    ON public.vendor_commissions;

CREATE TRIGGER vendor_commissions_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE
ON public.vendor_commissions
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_vendor_commission();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'vendor_commissions') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name IN (
           'vendor_commissions_prepare',
           'payments_vendor_commission',
           'vendor_commissions_immutable'
       )) AS tetikleyici_sayisi;

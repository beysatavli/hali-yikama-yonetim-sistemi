BEGIN;

CREATE TABLE IF NOT EXISTS public.vendor_payout_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payout_id BIGINT NOT NULL,
    commission_id BIGINT NOT NULL,
    amount NUMERIC(20, 2) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'reserved',
    reserved_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    paid_at TIMESTAMPTZ,
    released_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT vendor_payout_items_payout_fk
        FOREIGN KEY (payout_id)
        REFERENCES public.vendor_payouts (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_payout_items_commission_fk
        FOREIGN KEY (commission_id)
        REFERENCES public.vendor_commissions (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_payout_items_amount_check
        CHECK (amount > 0 AND amount <> 'NaN'::NUMERIC),

    CONSTRAINT vendor_payout_items_status_check
        CHECK (
            status IN ('reserved', 'paid', 'released')
        ),

    CONSTRAINT vendor_payout_items_status_dates_check
        CHECK (
            (status = 'reserved' AND paid_at IS NULL AND released_at IS NULL)
            OR (status = 'paid' AND paid_at IS NOT NULL AND released_at IS NULL)
            OR (status = 'released' AND paid_at IS NULL AND released_at IS NOT NULL)
        )
);

-- Bir komisyon aynı anda yalnızca bir ödemeye ayrılabilir.
CREATE UNIQUE INDEX IF NOT EXISTS vendor_payout_items_active_commission_unique
    ON public.vendor_payout_items (commission_id)
    WHERE status IN ('reserved', 'paid');

CREATE INDEX IF NOT EXISTS vendor_payout_items_payout_idx
    ON public.vendor_payout_items (payout_id, status);

CREATE OR REPLACE FUNCTION public.guard_vendor_payout_item()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    parent_vendor_id BIGINT;
    parent_status VARCHAR(20);
    commission_vendor_id BIGINT;
    commission_amount NUMERIC(20, 2);
BEGIN
    IF TG_OP = 'DELETE' THEN
        SELECT status INTO parent_status
        FROM public.vendor_payouts
        WHERE id = OLD.payout_id
        FOR UPDATE;

        IF NOT FOUND OR parent_status <> 'pending' THEN
            RAISE EXCEPTION 'Yalnızca pending ödemedeki komisyon ayrımı silinebilir.';
        END IF;

        RETURN OLD;
    END IF;

    IF TG_OP = 'INSERT' THEN
        SELECT vendor_id, status
        INTO parent_vendor_id, parent_status
        FROM public.vendor_payouts
        WHERE id = NEW.payout_id
        FOR UPDATE;

        IF NOT FOUND OR parent_status <> 'pending' THEN
            RAISE EXCEPTION 'Komisyon yalnızca pending firma ödemesine eklenebilir.';
        END IF;

        SELECT vendor_id, vendor_net_amount
        INTO commission_vendor_id, commission_amount
        FROM public.vendor_commissions
        WHERE id = NEW.commission_id
        FOR UPDATE;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Komisyon kaydı bulunamadı.';
        END IF;

        IF commission_vendor_id <> parent_vendor_id THEN
            RAISE EXCEPTION 'Komisyon ve ödeme aynı firmaya ait olmalıdır.';
        END IF;

        NEW.amount := commission_amount;
        NEW.status := 'reserved';
        NEW.reserved_at := clock_timestamp();
        NEW.paid_at := NULL;
        NEW.released_at := NULL;
        NEW.created_at := NEW.reserved_at;
        RETURN NEW;
    END IF;

    IF (NEW.payout_id, NEW.commission_id, NEW.amount,
        NEW.reserved_at, NEW.created_at)
       IS DISTINCT FROM
       (OLD.payout_id, OLD.commission_id, OLD.amount,
        OLD.reserved_at, OLD.created_at) THEN
        RAISE EXCEPTION 'Komisyon ödeme ayrımının tutarı ve ilişkileri değiştirilemez.';
    END IF;

    IF OLD.status <> 'reserved' THEN
        RAISE EXCEPTION 'Ödenmiş veya serbest bırakılmış komisyon değiştirilemez.';
    END IF;

    SELECT status INTO parent_status
    FROM public.vendor_payouts
    WHERE id = OLD.payout_id;

    IF NEW.status = 'paid' AND parent_status = 'succeeded' THEN
        NEW.paid_at := clock_timestamp();
        NEW.released_at := NULL;
    ELSIF NEW.status = 'released'
          AND parent_status IN ('failed', 'cancelled') THEN
        NEW.paid_at := NULL;
        NEW.released_at := clock_timestamp();
    ELSE
        RAISE EXCEPTION 'Komisyon ayrımı yalnızca ödeme sonucuna göre güncellenebilir.';
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.validate_vendor_payout_items_total()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    reserved_count BIGINT;
    reserved_total NUMERIC(20, 2);
BEGIN
    IF NEW.status IN ('processing', 'succeeded')
       AND NEW.status IS DISTINCT FROM OLD.status THEN
        SELECT COUNT(*), COALESCE(SUM(amount), 0)
        INTO reserved_count, reserved_total
        FROM public.vendor_payout_items
        WHERE payout_id = NEW.id
          AND status = 'reserved';

        IF reserved_count = 0 OR reserved_total <> NEW.amount THEN
            RAISE EXCEPTION 'Ödeme tutarı ayrılan komisyonların toplamına eşit olmalıdır.';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.sync_vendor_payout_item_status()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.status = 'succeeded' AND OLD.status IS DISTINCT FROM 'succeeded' THEN
        UPDATE public.vendor_payout_items
        SET status = 'paid'
        WHERE payout_id = NEW.id
          AND status = 'reserved';
    ELSIF NEW.status IN ('failed', 'cancelled')
          AND OLD.status IS DISTINCT FROM NEW.status THEN
        UPDATE public.vendor_payout_items
        SET status = 'released'
        WHERE payout_id = NEW.id
          AND status = 'reserved';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS vendor_payout_items_guard
    ON public.vendor_payout_items;

CREATE TRIGGER vendor_payout_items_guard
BEFORE INSERT OR UPDATE OR DELETE
ON public.vendor_payout_items
FOR EACH ROW
EXECUTE FUNCTION public.guard_vendor_payout_item();

DROP TRIGGER IF EXISTS vendor_payouts_items_total_guard
    ON public.vendor_payouts;

CREATE TRIGGER vendor_payouts_items_total_guard
BEFORE UPDATE OF status
ON public.vendor_payouts
FOR EACH ROW
EXECUTE FUNCTION public.validate_vendor_payout_items_total();

DROP TRIGGER IF EXISTS vendor_payouts_items_sync
    ON public.vendor_payouts;

CREATE TRIGGER vendor_payouts_items_sync
AFTER UPDATE OF status
ON public.vendor_payouts
FOR EACH ROW
EXECUTE FUNCTION public.sync_vendor_payout_item_status();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'vendor_payout_items') AS tablo_sayisi,
    (SELECT COUNT(DISTINCT trigger_name)
     FROM information_schema.triggers
     WHERE event_object_schema = 'public'
       AND trigger_name IN (
           'vendor_payout_items_guard',
           'vendor_payouts_items_total_guard',
           'vendor_payouts_items_sync'
       )) AS tetikleyici_sayisi;

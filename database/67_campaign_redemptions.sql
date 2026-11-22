BEGIN;

-- Bir siparişte kullanılan indirim kampanyasını ve indirim tutarını saklar.
-- Bir siparişe şimdilik tek kampanya uygulanabilir.
CREATE TABLE public.campaign_redemptions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    campaign_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,

    eligible_amount NUMERIC(12, 2) NOT NULL,
    discount_amount NUMERIC(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'reserved',
    reserved_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    applied_at TIMESTAMPTZ,
    released_at TIMESTAMPTZ,

    CONSTRAINT campaign_redemptions_campaign_fk
        FOREIGN KEY (campaign_id)
        REFERENCES public.campaigns (id)
        ON DELETE RESTRICT,

    CONSTRAINT campaign_redemptions_order_customer_fk
        FOREIGN KEY (order_id, customer_id)
        REFERENCES public.orders (id, customer_id)
        ON DELETE RESTRICT,

    CONSTRAINT campaign_redemptions_discount_check
        CHECK (
            discount_amount > 0
            AND discount_amount <> 'NaN'::NUMERIC
        ),

    CONSTRAINT campaign_redemptions_eligible_amount_check
        CHECK (
            eligible_amount > 0
            AND eligible_amount <> 'NaN'::NUMERIC
        ),

    CONSTRAINT campaign_redemptions_status_check
        CHECK (status IN ('reserved', 'applied', 'released')),

    CONSTRAINT campaign_redemptions_timestamps_check
        CHECK (
            (status = 'reserved' AND applied_at IS NULL AND released_at IS NULL)
            OR
            (status = 'applied' AND applied_at IS NOT NULL AND released_at IS NULL)
            OR
            (status = 'released' AND applied_at IS NULL AND released_at IS NOT NULL)
        ),

    CONSTRAINT campaign_redemptions_one_per_order
        UNIQUE (order_id)
);

CREATE INDEX campaign_redemptions_campaign_status_idx
    ON public.campaign_redemptions (campaign_id, status, reserved_at);

CREATE OR REPLACE FUNCTION public.guard_campaign_redemption()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    selected_campaign public.campaigns%ROWTYPE;
    selected_order public.orders%ROWTYPE;
    active_redemption_count BIGINT;
    expected_discount_amount NUMERIC(12, 2);
BEGIN
    IF TG_OP = 'INSERT' THEN
        -- Aynı kampanya için eşzamanlı kullanım sayımlarını sıraya alır.
        SELECT *
          INTO selected_campaign
        FROM public.campaigns
        WHERE id = NEW.campaign_id
        FOR UPDATE;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Kampanya bulunamadı.';
        END IF;

        IF selected_campaign.campaign_type <> 'discount' THEN
            RAISE EXCEPTION 'Öne çıkarma kampanyası sipariş indirimi olarak kullanılamaz.';
        END IF;

        IF selected_campaign.status <> 'active'
           OR clock_timestamp() < selected_campaign.starts_at
           OR clock_timestamp() >= selected_campaign.ends_at THEN
            RAISE EXCEPTION 'Kampanya şu anda kullanıma açık değil.';
        END IF;

        SELECT *
          INTO selected_order
        FROM public.orders
        WHERE id = NEW.order_id
        FOR UPDATE;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Sipariş bulunamadı.';
        END IF;

        IF selected_order.customer_id <> NEW.customer_id THEN
            RAISE EXCEPTION 'Kampanya kullanıcısı siparişin müşterisi olmalıdır.';
        END IF;

        IF selected_campaign.vendor_id IS NOT NULL
           AND selected_campaign.vendor_id <> selected_order.vendor_id THEN
            RAISE EXCEPTION 'Bu kampanya siparişin firmasına ait değil.';
        END IF;

        IF NEW.eligible_amount < selected_campaign.minimum_order_amount THEN
            RAISE EXCEPTION 'Sipariş tutarı kampanyanın alt limitini karşılamıyor.';
        END IF;

        IF NEW.status <> 'reserved'
           OR NEW.applied_at IS NOT NULL
           OR NEW.released_at IS NOT NULL THEN
            RAISE EXCEPTION 'Yeni kampanya kullanımı reserved durumunda başlamalıdır.';
        END IF;

        IF selected_campaign.discount_type = 'fixed_amount' THEN
            expected_discount_amount := LEAST(
                selected_campaign.discount_value,
                NEW.eligible_amount
            );
        ELSE
            expected_discount_amount := ROUND(
                NEW.eligible_amount * selected_campaign.discount_value / 100,
                2
            );

            IF selected_campaign.maximum_discount_amount IS NOT NULL THEN
                expected_discount_amount := LEAST(
                    expected_discount_amount,
                    selected_campaign.maximum_discount_amount
                );
            END IF;
        END IF;

        IF NEW.discount_amount <> expected_discount_amount THEN
            RAISE EXCEPTION
                'İndirim tutarı kampanya kuralına göre hesaplanmalıdır. Beklenen tutar: %',
                expected_discount_amount;
        END IF;

        IF selected_campaign.maximum_redemptions IS NOT NULL THEN
            SELECT COUNT(*)
              INTO active_redemption_count
            FROM public.campaign_redemptions
            WHERE campaign_id = NEW.campaign_id
              AND status IN ('reserved', 'applied');

            IF active_redemption_count >= selected_campaign.maximum_redemptions THEN
                RAISE EXCEPTION 'Kampanyanın kullanım limiti dolmuştur.';
            END IF;
        END IF;

        NEW.reserved_at := clock_timestamp();
        RETURN NEW;
    END IF;

    IF (NEW.campaign_id, NEW.order_id, NEW.customer_id, NEW.eligible_amount,
        NEW.discount_amount, NEW.reserved_at)
       IS DISTINCT FROM
       (OLD.campaign_id, OLD.order_id, OLD.customer_id, OLD.eligible_amount,
        OLD.discount_amount, OLD.reserved_at) THEN
        RAISE EXCEPTION 'Kampanya kullanımının siparişi ve indirim tutarı değiştirilemez.';
    END IF;

    IF OLD.status <> 'reserved'
       OR NEW.status NOT IN ('applied', 'released') THEN
        RAISE EXCEPTION 'Kampanya kullanımı yalnızca reserved durumundan sonuçlandırılabilir.';
    END IF;

    IF NEW.status = 'applied' THEN
        NEW.applied_at := clock_timestamp();
        NEW.released_at := NULL;
    ELSE
        NEW.applied_at := NULL;
        NEW.released_at := clock_timestamp();
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER campaign_redemptions_guard
BEFORE INSERT OR UPDATE
ON public.campaign_redemptions
FOR EACH ROW
EXECUTE FUNCTION public.guard_campaign_redemption();

CREATE OR REPLACE FUNCTION public.protect_campaign_redemption_delete()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Kampanya kullanım geçmişi silinemez.';
END;
$$;

CREATE TRIGGER campaign_redemptions_no_delete
BEFORE DELETE OR TRUNCATE
ON public.campaign_redemptions
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_campaign_redemption_delete();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'campaign_redemptions') AS tablo_sayisi,
    (SELECT COUNT(*)
     FROM pg_trigger
     WHERE tgrelid = 'public.campaign_redemptions'::regclass
       AND NOT tgisinternal) AS tetikleyici_sayisi;

BEGIN;

ALTER TABLE public.quote_decisions
    ADD COLUMN IF NOT EXISTS campaign_redemption_id BIGINT UNIQUE
        REFERENCES public.campaign_redemptions (id) ON DELETE RESTRICT;

CREATE OR REPLACE FUNCTION public.apply_quote_decision_campaign_amount()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    redemption public.campaign_redemptions%ROWTYPE;
BEGIN
    IF NEW.campaign_redemption_id IS NULL THEN
        RETURN NEW;
    END IF;

    SELECT * INTO redemption
    FROM public.campaign_redemptions
    WHERE id = NEW.campaign_redemption_id
    FOR UPDATE;

    IF NOT FOUND OR NEW.decision <> 'accepted'
       OR redemption.order_id <> NEW.order_id OR redemption.customer_id <> NEW.customer_id
       OR redemption.status <> 'reserved' OR redemption.eligible_amount <> NEW.total_amount THEN
        RAISE EXCEPTION 'Kampanya kullanımı kabul edilen teklif ve müşteriyle eşleşmiyor.';
    END IF;
    IF redemption.discount_amount >= NEW.total_amount THEN
        RAISE EXCEPTION 'Kampanya sonrası ödenecek tutar sıfırdan büyük olmalıdır.';
    END IF;

    NEW.total_amount := NEW.total_amount - redemption.discount_amount;
    RETURN NEW;
END;
$$;

-- PostgreSQL runs BEFORE INSERT triggers in name order. The existing
-- quote_decisions_validate_trigger sets the immutable gross amount first.
DROP TRIGGER IF EXISTS quote_decisions_validate_z_campaign ON public.quote_decisions;
CREATE TRIGGER quote_decisions_validate_z_campaign
BEFORE INSERT ON public.quote_decisions
FOR EACH ROW EXECUTE FUNCTION public.apply_quote_decision_campaign_amount();

COMMIT;

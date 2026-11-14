BEGIN;

CREATE TABLE quote_decisions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    quote_id BIGINT NOT NULL UNIQUE,
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    decision VARCHAR(20) NOT NULL,
    reason TEXT,

    -- Tutar, para birimi ve zaman veritabanından doldurulur.
    total_amount NUMERIC(20, 2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    FOREIGN KEY (quote_id, order_id)
        REFERENCES quotes (id, order_id) ON DELETE RESTRICT,
    FOREIGN KEY (order_id, customer_id)
        REFERENCES orders (id, customer_id) ON DELETE RESTRICT,

    CHECK (decision IN ('accepted', 'rejected')),
    CHECK (reason IS NULL OR CHAR_LENGTH(TRIM(reason)) > 0),
    CHECK (total_amount >= 0 AND total_amount <> 'NaN'::NUMERIC),
    CHECK (currency = 'TRY')
);

-- Bir sipariş için yalnızca bir kesin teklif kabul edilebilir.
CREATE UNIQUE INDEX quote_decisions_one_acceptance
    ON quote_decisions (order_id) WHERE decision = 'accepted';

CREATE INDEX quote_decisions_order_customer_idx
    ON quote_decisions (order_id, customer_id);

CREATE FUNCTION validate_quote_decision()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    selected_quote public.quotes%ROWTYPE;
    expected_customer BIGINT;
    decision_time TIMESTAMPTZ;
BEGIN
    SELECT * INTO selected_quote FROM public.quotes
    WHERE id = NEW.quote_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Teklif bulunamadı.'; END IF;

    SELECT customer_id INTO expected_customer FROM public.orders
    WHERE id = selected_quote.order_id FOR UPDATE;

    IF NEW.order_id <> selected_quote.order_id
       OR NEW.customer_id <> expected_customer THEN
        RAISE EXCEPTION 'Karar, teklifin siparişine ve müşterisine ait olmalıdır.';
    END IF;

    decision_time := clock_timestamp();
    IF selected_quote.quote_type <> 'final' OR selected_quote.status <> 'sent' THEN
        RAISE EXCEPTION 'Yalnızca gönderilmiş kesin teklif için karar verilebilir.';
    END IF;
    IF selected_quote.expires_at IS NOT NULL
       AND selected_quote.expires_at <= decision_time THEN
        RAISE EXCEPTION 'Teklifin geçerlilik süresi dolmuş.';
    END IF;
    IF EXISTS (
        SELECT 1 FROM public.quote_decisions
        WHERE order_id = NEW.order_id AND decision = 'accepted'
    ) THEN
        RAISE EXCEPTION 'Bu sipariş için zaten kabul edilmiş bir teklif var.';
    END IF;
    IF EXISTS (
        SELECT 1 FROM public.quotes
        WHERE order_id = NEW.order_id AND quote_type = 'final'
          AND status = 'sent' AND version_number > selected_quote.version_number
    ) THEN
        RAISE EXCEPTION 'Daha yeni bir kesin teklif var; güncel sürümü kullanın.';
    END IF;

    IF NEW.decision = 'accepted' AND (
        NOT EXISTS (
            SELECT 1 FROM public.order_items WHERE order_id = NEW.order_id
        )
        OR EXISTS (
            SELECT 1 FROM public.order_items oi
            WHERE oi.order_id = NEW.order_id
              AND NOT EXISTS (
                  SELECT 1 FROM public.quote_items qi
                  WHERE qi.quote_id = NEW.quote_id
                    AND qi.order_item_id = oi.id
                    AND qi.line_type = 'washing'
                    AND qi.inspection_id IS NOT NULL
              )
        )
    ) THEN
        RAISE EXCEPTION 'Kabul için tüm halıların fiziksel kontrole bağlı yıkama kalemi bulunmalıdır.';
    END IF;

    SELECT total_amount INTO NEW.total_amount
    FROM public.quote_totals WHERE quote_id = NEW.quote_id;
    NEW.currency := selected_quote.currency;
    NEW.decided_at := decision_time;
    RETURN NEW;
END;
$$;

CREATE TRIGGER quote_decisions_validate_trigger
BEFORE INSERT ON quote_decisions
FOR EACH ROW EXECUTE FUNCTION validate_quote_decision();

CREATE FUNCTION protect_quote_decision_history()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Müşteri kararı değiştirilemez veya silinemez.';
END;
$$;

CREATE TRIGGER quote_decisions_history_trigger
BEFORE UPDATE OR DELETE ON quote_decisions
FOR EACH ROW EXECUTE FUNCTION protect_quote_decision_history();

-- Karar verilmiş teklif geri çekilemez.
-- Kabulden sonra aynı sipariş için yeni kesin teklif gönderilemez.
CREATE FUNCTION guard_quote_decision_state()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status IS DISTINCT FROM OLD.status AND EXISTS (
        SELECT 1 FROM public.quote_decisions WHERE quote_id = OLD.id
    ) THEN
        RAISE EXCEPTION 'Müşteri kararı bulunan teklifin durumu değiştirilemez.';
    END IF;

    IF OLD.status = 'draft' AND NEW.status = 'sent'
       AND NEW.quote_type = 'final' THEN
        PERFORM 1 FROM public.orders WHERE id = NEW.order_id FOR UPDATE;
        IF EXISTS (
            SELECT 1 FROM public.quote_decisions
            WHERE order_id = NEW.order_id AND decision = 'accepted'
        ) THEN
            RAISE EXCEPTION 'Kabul edilmiş sipariş için yeni kesin teklif gönderilemez.';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER quotes_decision_state_trigger
BEFORE UPDATE ON quotes
FOR EACH ROW EXECUTE FUNCTION guard_quote_decision_state();

COMMIT;

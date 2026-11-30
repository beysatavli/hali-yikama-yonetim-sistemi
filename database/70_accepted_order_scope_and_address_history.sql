BEGIN;

-- Kabul edilmiş teklifin dayandığı sipariş kalemleri kapsamı sabitlenir.
CREATE OR REPLACE FUNCTION public.guard_accepted_order_item_scope()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    old_order_id BIGINT;
    new_order_id BIGINT;
BEGIN
    IF TG_OP = 'INSERT' THEN
        new_order_id := NEW.order_id;
        old_order_id := NEW.order_id;
    ELSIF TG_OP = 'DELETE' THEN
        old_order_id := OLD.order_id;
        new_order_id := OLD.order_id;
    ELSE
        old_order_id := OLD.order_id;
        new_order_id := NEW.order_id;
    END IF;

    PERFORM 1
    FROM public.orders
    WHERE id IN (old_order_id, new_order_id)
    ORDER BY id
    FOR UPDATE;

    IF EXISTS (
        SELECT 1
        FROM public.quote_decisions qd
        WHERE qd.order_id IN (old_order_id, new_order_id)
          AND qd.decision = 'accepted'
    ) THEN
        RAISE EXCEPTION
            'Kabul edilmiş tekliften sonra sipariş halı kalemlerinin kapsamı değiştirilemez.';
    END IF;

    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS order_items_accepted_scope_guard
    ON public.order_items;

CREATE TRIGGER order_items_accepted_scope_guard
BEFORE INSERT OR UPDATE OR DELETE ON public.order_items
FOR EACH ROW
EXECUTE FUNCTION public.guard_accepted_order_item_scope();

-- Siparişin müşteri/firma tarafları kabulden sonra değiştirilemez.
CREATE OR REPLACE FUNCTION public.guard_accepted_order_parties()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF (NEW.customer_id, NEW.vendor_id)
       IS DISTINCT FROM (OLD.customer_id, OLD.vendor_id)
       AND EXISTS (
           SELECT 1
           FROM public.quote_decisions qd
           WHERE qd.order_id = OLD.id
             AND qd.decision = 'accepted'
       ) THEN
        RAISE EXCEPTION
            'Kabul edilmiş tekliften sonra siparişin müşterisi veya firması değiştirilemez.';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS orders_accepted_parties_guard
    ON public.orders;

CREATE TRIGGER orders_accepted_parties_guard
BEFORE UPDATE OF customer_id, vendor_id ON public.orders
FOR EACH ROW
EXECUTE FUNCTION public.guard_accepted_order_parties();

-- Ek hizmet talepleri de sipariş kapsamının parçasıdır.
CREATE OR REPLACE FUNCTION public.guard_accepted_extra_service_scope()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    old_order_item_id BIGINT;
    new_order_item_id BIGINT;
    old_order_id BIGINT;
    new_order_id BIGINT;
BEGIN
    IF TG_OP = 'INSERT' THEN
        old_order_item_id := NEW.order_item_id;
        new_order_item_id := NEW.order_item_id;
    ELSIF TG_OP = 'DELETE' THEN
        old_order_item_id := OLD.order_item_id;
        new_order_item_id := OLD.order_item_id;
    ELSE
        old_order_item_id := OLD.order_item_id;
        new_order_item_id := NEW.order_item_id;
    END IF;

    SELECT order_id INTO old_order_id
    FROM public.order_items WHERE id = old_order_item_id;
    SELECT order_id INTO new_order_id
    FROM public.order_items WHERE id = new_order_item_id;

    PERFORM 1
    FROM public.orders
    WHERE id IN (old_order_id, new_order_id)
    ORDER BY id
    FOR UPDATE;

    IF EXISTS (
        SELECT 1
        FROM public.quote_decisions qd
        WHERE qd.order_id IN (old_order_id, new_order_id)
          AND qd.decision = 'accepted'
    ) THEN
        RAISE EXCEPTION
            'Kabul edilmiş tekliften sonra sipariş ek hizmet kapsamı değiştirilemez.';
    END IF;

    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS order_item_extra_services_accepted_scope_guard
    ON public.order_item_extra_services;

CREATE TRIGGER order_item_extra_services_accepted_scope_guard
BEFORE INSERT OR UPDATE OR DELETE ON public.order_item_extra_services
FOR EACH ROW
EXECUTE FUNCTION public.guard_accepted_extra_service_scope();

-- Adres güncellemeleri, eklemeleri ve silmeleri eski/yeni değerleriyle denetlenebilir.
CREATE TABLE IF NOT EXISTS public.order_address_change_history (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES public.orders (id) ON DELETE RESTRICT,
    order_address_id BIGINT NOT NULL,
    address_type VARCHAR(20) NOT NULL,
    action VARCHAR(10) NOT NULL,
    old_address JSONB,
    new_address JSONB,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT order_address_change_history_action_check
        CHECK (action IN ('INSERT', 'UPDATE', 'DELETE')),
    CONSTRAINT order_address_change_history_type_check
        CHECK (address_type IN ('pickup', 'delivery', 'return')),
    CONSTRAINT order_address_change_history_snapshots_check
        CHECK (
            (action = 'INSERT' AND old_address IS NULL AND new_address IS NOT NULL)
            OR (action = 'UPDATE' AND old_address IS NOT NULL AND new_address IS NOT NULL)
            OR (action = 'DELETE' AND old_address IS NOT NULL AND new_address IS NULL)
        )
);

CREATE INDEX IF NOT EXISTS order_address_change_history_order_idx
    ON public.order_address_change_history (order_id, changed_at, id);

CREATE OR REPLACE FUNCTION public.log_order_address_change()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO public.order_address_change_history
            (order_id, order_address_id, address_type, action, old_address, new_address)
        VALUES
            (NEW.order_id, NEW.id, NEW.address_type, 'INSERT', NULL, to_jsonb(NEW));
        RETURN NEW;
    ELSIF TG_OP = 'UPDATE' THEN
        IF to_jsonb(NEW) IS DISTINCT FROM to_jsonb(OLD) THEN
            INSERT INTO public.order_address_change_history
                (order_id, order_address_id, address_type, action, old_address, new_address)
            VALUES
                (NEW.order_id, NEW.id, NEW.address_type, 'UPDATE', to_jsonb(OLD), to_jsonb(NEW));
        END IF;
        RETURN NEW;
    ELSE
        INSERT INTO public.order_address_change_history
            (order_id, order_address_id, address_type, action, old_address, new_address)
        VALUES
            (OLD.order_id, OLD.id, OLD.address_type, 'DELETE', to_jsonb(OLD), NULL);
        RETURN OLD;
    END IF;
END;
$$;

DROP TRIGGER IF EXISTS order_addresses_change_history
    ON public.order_addresses;

CREATE TRIGGER order_addresses_change_history
AFTER INSERT OR UPDATE OR DELETE ON public.order_addresses
FOR EACH ROW
EXECUTE FUNCTION public.log_order_address_change();

CREATE OR REPLACE FUNCTION public.protect_order_address_change_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'Sipariş adresi değişiklik geçmişi değiştirilemez veya silinemez.';
END;
$$;

DROP TRIGGER IF EXISTS order_address_change_history_immutable
    ON public.order_address_change_history;

CREATE TRIGGER order_address_change_history_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE
ON public.order_address_change_history
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_order_address_change_history();

COMMIT;

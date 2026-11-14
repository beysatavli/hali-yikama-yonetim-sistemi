BEGIN;

CREATE TABLE quotes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_id BIGINT NOT NULL,
    created_by BIGINT NOT NULL,
    version_number INTEGER NOT NULL,
    quote_type VARCHAR(20) NOT NULL,

    previous_quote_id BIGINT,
    revision_reason TEXT,
    note TEXT,

    -- Hazırlama/gönderim durumu; kabul/ret ayrı tabloda tutulacak.
    status VARCHAR(20) NOT NULL DEFAULT 'draft',
    currency VARCHAR(3) NOT NULL DEFAULT 'TRY',

    sent_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    withdrawn_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT quotes_order_fk
        FOREIGN KEY (order_id)
        REFERENCES orders (id) ON DELETE RESTRICT,

    CONSTRAINT quotes_creator_fk
        FOREIGN KEY (created_by)
        REFERENCES users (id) ON DELETE RESTRICT,

    CONSTRAINT quotes_id_order_unique UNIQUE (id, order_id),

    CONSTRAINT quotes_previous_fk
        FOREIGN KEY (previous_quote_id, order_id)
        REFERENCES quotes (id, order_id) ON DELETE RESTRICT,

    CONSTRAINT quotes_order_version_unique
        UNIQUE (order_id, version_number),

    CONSTRAINT quotes_version_check CHECK (version_number > 0),

    CONSTRAINT quotes_type_check
        CHECK (quote_type IN ('estimate', 'final')),

    CONSTRAINT quotes_currency_check CHECK (currency = 'TRY'),

    CONSTRAINT quotes_previous_check
        CHECK (
            previous_quote_id IS NULL
            OR (
                previous_quote_id <> id
                AND revision_reason IS NOT NULL
                AND CHAR_LENGTH(TRIM(revision_reason)) > 0
            )
        ),

    CONSTRAINT quotes_status_dates_check
        CHECK (
            (status = 'draft' AND sent_at IS NULL AND withdrawn_at IS NULL)
            OR (status = 'sent' AND sent_at IS NOT NULL AND withdrawn_at IS NULL)
            OR (status = 'withdrawn' AND withdrawn_at IS NOT NULL)
        ),

    CONSTRAINT quotes_date_order_check
        CHECK (
            (sent_at IS NULL OR sent_at >= created_at)
            AND (expires_at IS NULL OR expires_at > created_at)
            AND (expires_at IS NULL OR sent_at IS NULL OR expires_at > sent_at)
            AND (withdrawn_at IS NULL OR withdrawn_at >= created_at)
            AND (withdrawn_at IS NULL OR sent_at IS NULL OR withdrawn_at >= sent_at)
        )
);

CREATE INDEX quotes_created_by_idx ON quotes (created_by);
CREATE INDEX quotes_previous_order_idx ON quotes (previous_quote_id, order_id);

CREATE FUNCTION set_quotes_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER quotes_updated_at_trigger
BEFORE UPDATE ON quotes
FOR EACH ROW EXECUTE FUNCTION set_quotes_updated_at();

COMMIT;

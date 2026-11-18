-- Tek tek kurulum: 19_carpet_photos.sql dosyasından sonra çalıştırın.
-- Eski 19_photo_ai_stain_damage.sql toplu paketiyle birlikte çalıştırmayın.
BEGIN;

CREATE TABLE ai_analyses (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_item_id BIGINT NOT NULL,
    photo_id BIGINT NOT NULL,
    requested_by BIGINT NOT NULL,

    model_name VARCHAR(100) NOT NULL,
    model_version VARCHAR(100) NOT NULL,
    status VARCHAR(20) NOT NULL,

    predicted_carpet_type_id BIGINT,
    type_confidence NUMERIC(5, 4),

    predicted_length_m NUMERIC(8, 3),
    predicted_width_m NUMERIC(8, 3),

    predicted_sqm NUMERIC(16, 6)
        GENERATED ALWAYS AS (
            predicted_length_m * predicted_width_m
        ) STORED,

    measurement_confidence NUMERIC(5, 4),

    -- Doku, leke/hasar tahminleri, bölgeleri ve ayrı güven skorları.
    raw_result JSONB NOT NULL DEFAULT '{}'::JSONB,
    error_message TEXT,

    analysed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT ai_analyses_item_fk
        FOREIGN KEY (order_item_id)
        REFERENCES order_items (id) ON DELETE RESTRICT,

    CONSTRAINT ai_analyses_photo_fk
        FOREIGN KEY (photo_id, order_item_id)
        REFERENCES carpet_photos (id, order_item_id)
        ON DELETE RESTRICT,

    CONSTRAINT ai_analyses_requester_fk
        FOREIGN KEY (requested_by)
        REFERENCES users (id) ON DELETE RESTRICT,

    CONSTRAINT ai_analyses_type_fk
        FOREIGN KEY (predicted_carpet_type_id)
        REFERENCES carpet_types (id) ON DELETE RESTRICT,

    CONSTRAINT ai_analyses_model_check
        CHECK (
            CHAR_LENGTH(TRIM(model_name)) > 0
            AND CHAR_LENGTH(TRIM(model_version)) > 0
        ),

    CONSTRAINT ai_analyses_status_check
        CHECK (status IN ('succeeded', 'failed')),

    CONSTRAINT ai_analyses_confidence_check
        CHECK (
            (type_confidence IS NULL OR (
                type_confidence BETWEEN 0 AND 1
                AND predicted_carpet_type_id IS NOT NULL
            ))
            AND
            (measurement_confidence IS NULL OR (
                measurement_confidence BETWEEN 0 AND 1
                AND predicted_length_m IS NOT NULL
                AND predicted_width_m IS NOT NULL
            ))
        ),

    CONSTRAINT ai_analyses_dimensions_check
        CHECK (
            (predicted_length_m IS NULL AND predicted_width_m IS NULL)
            OR (
                predicted_length_m IS NOT NULL
                AND predicted_width_m IS NOT NULL
                AND predicted_length_m > 0
                AND predicted_width_m > 0
            )
        ),

    CONSTRAINT ai_analyses_result_check
        CHECK (jsonb_typeof(raw_result) = 'object'),

    CONSTRAINT ai_analyses_error_check
        CHECK (
            (status = 'succeeded' AND error_message IS NULL)
            OR (
                status = 'failed'
                AND error_message IS NOT NULL
                AND CHAR_LENGTH(TRIM(error_message)) > 0
                AND predicted_carpet_type_id IS NULL
                AND type_confidence IS NULL
                AND predicted_length_m IS NULL
                AND predicted_width_m IS NULL
                AND measurement_confidence IS NULL
                AND raw_result = '{}'::JSONB
            )
        )
);

CREATE INDEX ai_analyses_order_item_idx
    ON ai_analyses (order_item_id);

CREATE INDEX ai_analyses_photo_idx
    ON ai_analyses (photo_id, order_item_id);

CREATE INDEX ai_analyses_requested_by_idx
    ON ai_analyses (requested_by);

CREATE INDEX ai_analyses_predicted_type_idx
    ON ai_analyses (predicted_carpet_type_id);

-- Eski sonuçlar korunur; tekrar analiz yeni kayıt olarak eklenir.
CREATE FUNCTION protect_ai_analysis_history()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'AI analiz kaydı değiştirilemez veya silinemez. Yeni analiz ekleyin.';
END;
$$;

CREATE TRIGGER ai_analyses_history_trigger
BEFORE UPDATE OR DELETE ON ai_analyses
FOR EACH ROW
EXECUTE FUNCTION protect_ai_analysis_history();

COMMIT;

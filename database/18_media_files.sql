BEGIN;

-- Fotoğraf ve belgelerin depolama bilgileri.
CREATE TABLE media_files (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    uploaded_by BIGINT NOT NULL,

    storage_bucket VARCHAR(100) NOT NULL,
    storage_key TEXT NOT NULL,

    original_name VARCHAR(255) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    size_bytes BIGINT NOT NULL,

    -- Yalnızca görsellerde, biliniyorsa doldurulur.
    width_px INTEGER,
    height_px INTEGER,

    -- Dosya bütünlüğü için isteğe bağlı SHA-256 özeti.
    sha256 VARCHAR(64),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT media_files_uploader_fk
        FOREIGN KEY (uploaded_by)
        REFERENCES users (id)
        ON DELETE RESTRICT,

    CONSTRAINT media_files_storage_unique
        UNIQUE (storage_bucket, storage_key),

    CONSTRAINT media_files_bucket_check
        CHECK (
            storage_bucket = TRIM(storage_bucket)
            AND CHAR_LENGTH(storage_bucket) > 0
        ),

    CONSTRAINT media_files_key_check
        CHECK (CHAR_LENGTH(TRIM(storage_key)) > 0),

    CONSTRAINT media_files_name_check
        CHECK (CHAR_LENGTH(TRIM(original_name)) > 0),

    CONSTRAINT media_files_mime_check
        CHECK (
            mime_type = LOWER(TRIM(mime_type))
            AND mime_type ~ '^[a-z0-9.+-]+/[a-z0-9.+-]+$'
        ),

    CONSTRAINT media_files_size_check
        CHECK (size_bytes > 0),

    CONSTRAINT media_files_dimensions_check
        CHECK (
            (width_px IS NULL AND height_px IS NULL)
            OR
            (
                width_px IS NOT NULL AND height_px IS NOT NULL
                AND width_px > 0 AND height_px > 0
                AND mime_type LIKE 'image/%'
            )
        ),

    CONSTRAINT media_files_sha256_check
        CHECK (
            sha256 IS NULL
            OR sha256 ~ '^[0-9a-f]{64}$'
        )
);

CREATE INDEX media_files_uploaded_by_idx
    ON media_files (uploaded_by);

COMMIT;

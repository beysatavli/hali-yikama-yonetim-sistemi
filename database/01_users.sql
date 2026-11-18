CREATE TABLE users (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    full_name VARCHAR(100) NOT NULL,
    phone_number VARCHAR(20) NOT NULL,
    email VARCHAR(254),
    password_hash VARCHAR(255) NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ,

    CONSTRAINT users_phone_unique
        UNIQUE (phone_number),

    CONSTRAINT users_full_name_check
        CHECK (CHAR_LENGTH(TRIM(full_name)) >= 2),

    CONSTRAINT users_phone_check
        CHECK (
            phone_number = TRIM(phone_number)
            AND CHAR_LENGTH(phone_number) > 0
        ),

    CONSTRAINT users_email_check
        CHECK (
            email IS NULL
            OR CHAR_LENGTH(TRIM(email)) > 0
        ),

    CONSTRAINT users_password_hash_check
        CHECK (CHAR_LENGTH(TRIM(password_hash)) > 0),

    CONSTRAINT users_deleted_account_check
        CHECK (deleted_at IS NULL OR is_active = FALSE)
);

-- E-posta adresinin büyük/küçük harften bağımsız benzersiz olması.
CREATE UNIQUE INDEX users_email_unique
    ON users (LOWER(TRIM(email)))
    WHERE email IS NOT NULL;

-- Kullanıcı bilgileri değiştiğinde güncelleme tarihini yeniler.
CREATE FUNCTION set_users_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER users_updated_at_trigger
BEFORE UPDATE ON users
FOR EACH ROW
EXECUTE FUNCTION set_users_updated_at();

BEGIN;

-- Kullanıcı rollerinin tanımları.
CREATE TABLE roles (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    description TEXT,

    CONSTRAINT roles_code_check
        CHECK (
            code = LOWER(TRIM(code))
            AND CHAR_LENGTH(code) > 0
        ),

    CONSTRAINT roles_name_check
        CHECK (CHAR_LENGTH(TRIM(name)) > 0)
);


-- Kullanıcılar ile roller arasındaki bağlantı.
CREATE TABLE user_roles (
    user_id BIGINT NOT NULL,
    role_id BIGINT NOT NULL,

    assigned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (user_id, role_id),

    CONSTRAINT user_roles_user_fk
        FOREIGN KEY (user_id)
        REFERENCES users (id)
        ON DELETE RESTRICT,

    CONSTRAINT user_roles_role_fk
        FOREIGN KEY (role_id)
        REFERENCES roles (id)
        ON DELETE RESTRICT
);


-- Role göre kullanıcı aramalarını hızlandırır.
CREATE INDEX user_roles_role_id_idx
    ON user_roles (role_id);


-- Proje taslağındaki sekiz rol.
INSERT INTO roles (code, name, description)
VALUES
    (
        'customer',
        'Müşteri',
        'Hizmet alan ve sipariş oluşturan kullanıcı.'
    ),
    (
        'vendor_owner',
        'Firma Sahibi',
        'Halı yıkama firmasının sahibi.'
    ),
    (
        'vendor_manager',
        'Firma Yöneticisi',
        'Firmanın yönetim işlemlerinden sorumlu kullanıcı.'
    ),
    (
        'operations_staff',
        'Operasyon Personeli',
        'Fiziksel kontrol ve yıkama süreçlerinde görevli personel.'
    ),
    (
        'courier',
        'Kurye',
        'Halıların alım ve teslimatında görevli personel.'
    ),
    (
        'quality_control',
        'Kalite Kontrol',
        'İşlem sonrası kalite kontrollerini yapan personel.'
    ),
    (
        'admin',
        'Platform Yöneticisi',
        'Platformun yönetim işlemlerinden sorumlu kullanıcı.'
    ),
    (
        'super_admin',
        'Üst Yönetici',
        'Platform genelindeki en üst yönetici rolü.'
    );

COMMIT;

-- Eklenen rolleri gösterir.
SELECT id, code, name
FROM roles
ORDER BY id;

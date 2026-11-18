-- Tek tek kurulum: 22_carpet_damages.sql dosyasından sonra çalıştırın.
BEGIN;

CREATE TABLE carpet_observation_photos (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_item_id BIGINT NOT NULL,
    photo_id BIGINT NOT NULL,
    stain_id BIGINT,
    damage_id BIGINT,
    linked_by BIGINT NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT carpet_observation_photos_photo_fk
        FOREIGN KEY (photo_id, order_item_id)
        REFERENCES carpet_photos (id, order_item_id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_observation_photos_stain_fk
        FOREIGN KEY (stain_id, order_item_id)
        REFERENCES carpet_stains (id, order_item_id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_observation_photos_damage_fk
        FOREIGN KEY (damage_id, order_item_id)
        REFERENCES carpet_damages (id, order_item_id)
        ON DELETE RESTRICT,

    CONSTRAINT carpet_observation_photos_user_fk
        FOREIGN KEY (linked_by)
        REFERENCES users (id)
        ON DELETE RESTRICT,

    -- Her satır ya bir lekeye ya da bir hasara bağlanır.
    CONSTRAINT carpet_observation_photos_target_check
        CHECK (num_nonnulls(stain_id, damage_id) = 1)
);

-- Aynı fotoğraf aynı lekeye veya hasara tekrar bağlanamaz.
CREATE UNIQUE INDEX carpet_observation_photos_stain_unique
    ON carpet_observation_photos (photo_id, stain_id)
    WHERE stain_id IS NOT NULL;

CREATE UNIQUE INDEX carpet_observation_photos_damage_unique
    ON carpet_observation_photos (photo_id, damage_id)
    WHERE damage_id IS NOT NULL;

CREATE INDEX carpet_observation_photos_photo_idx
    ON carpet_observation_photos (photo_id, order_item_id);

CREATE INDEX carpet_observation_photos_stain_idx
    ON carpet_observation_photos (stain_id, order_item_id);

CREATE INDEX carpet_observation_photos_damage_idx
    ON carpet_observation_photos (damage_id, order_item_id);

CREATE INDEX carpet_observation_photos_linked_by_idx
    ON carpet_observation_photos (linked_by);

COMMIT;

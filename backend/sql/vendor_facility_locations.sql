BEGIN;

CREATE TABLE IF NOT EXISTS public.vendor_facility_locations (
    vendor_id BIGINT PRIMARY KEY REFERENCES public.vendors (id) ON DELETE RESTRICT,
    latitude NUMERIC(10, 8) NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude NUMERIC(11, 8) NOT NULL CHECK (longitude BETWEEN -180 AND 180)
);

COMMIT;

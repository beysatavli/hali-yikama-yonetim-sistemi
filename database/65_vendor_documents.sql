BEGIN;

-- Firma başvuru ve doğrulama evrakları; her yeni yükleme yeni sürüm olur.
CREATE TABLE public.vendor_documents (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    vendor_id BIGINT NOT NULL,
    submitted_by BIGINT NOT NULL,

    document_type VARCHAR(40) NOT NULL,
    version_number INTEGER NOT NULL DEFAULT 1,
    file_reference TEXT NOT NULL,
    original_file_name VARCHAR(255) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    file_size_bytes BIGINT NOT NULL,

    valid_from DATE,
    valid_until DATE,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',

    submitted_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    reviewed_by BIGINT,
    reviewed_at TIMESTAMPTZ,
    review_note TEXT,

    CONSTRAINT vendor_documents_vendor_fk
        FOREIGN KEY (vendor_id)
        REFERENCES public.vendors (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_documents_submitter_fk
        FOREIGN KEY (submitted_by)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_documents_reviewer_fk
        FOREIGN KEY (reviewed_by)
        REFERENCES public.users (id)
        ON DELETE RESTRICT,

    CONSTRAINT vendor_documents_type_check
        CHECK (
            document_type IN (
                'tax_certificate',
                'trade_registry',
                'activity_certificate',
                'business_license',
                'signature_circular',
                'other'
            )
        ),

    CONSTRAINT vendor_documents_version_check
        CHECK (version_number > 0),

    CONSTRAINT vendor_documents_file_reference_check
        CHECK (CHAR_LENGTH(TRIM(file_reference)) > 0),

    CONSTRAINT vendor_documents_file_name_check
        CHECK (CHAR_LENGTH(TRIM(original_file_name)) > 0),

    CONSTRAINT vendor_documents_mime_type_check
        CHECK (CHAR_LENGTH(TRIM(mime_type)) > 0),

    CONSTRAINT vendor_documents_file_size_check
        CHECK (file_size_bytes > 0),

    CONSTRAINT vendor_documents_validity_check
        CHECK (
            valid_from IS NULL
            OR valid_until IS NULL
            OR valid_until >= valid_from
        ),

    CONSTRAINT vendor_documents_status_check
        CHECK (status IN ('pending', 'approved', 'rejected')),

    CONSTRAINT vendor_documents_review_metadata_check
        CHECK (
            (status = 'pending' AND reviewed_by IS NULL AND reviewed_at IS NULL)
            OR
            (status IN ('approved', 'rejected')
             AND reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)
        ),

    CONSTRAINT vendor_documents_rejection_note_check
        CHECK (
            status <> 'rejected'
            OR (
                review_note IS NOT NULL
                AND CHAR_LENGTH(TRIM(review_note)) > 0
            )
        ),

    CONSTRAINT vendor_documents_vendor_type_version_unique
        UNIQUE (vendor_id, document_type, version_number)
);

CREATE INDEX vendor_documents_vendor_status_idx
    ON public.vendor_documents (vendor_id, status, document_type);

CREATE INDEX vendor_documents_valid_until_idx
    ON public.vendor_documents (valid_until)
    WHERE valid_until IS NOT NULL;

CREATE OR REPLACE FUNCTION public.guard_vendor_document()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION
            'Firma evrakı geçmişi silinemez; yeni sürüm yükleyin.';
    END IF;

    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'pending'
           OR NEW.reviewed_by IS NOT NULL
           OR NEW.reviewed_at IS NOT NULL THEN
            RAISE EXCEPTION
                'Yeni firma evrakı pending durumunda gönderilmelidir.';
        END IF;

        NEW.submitted_at := clock_timestamp();
        RETURN NEW;
    END IF;

    IF (NEW.vendor_id, NEW.submitted_by, NEW.document_type,
        NEW.version_number, NEW.file_reference, NEW.original_file_name,
        NEW.mime_type, NEW.file_size_bytes, NEW.valid_from, NEW.valid_until,
        NEW.submitted_at)
       IS DISTINCT FROM
       (OLD.vendor_id, OLD.submitted_by, OLD.document_type,
        OLD.version_number, OLD.file_reference, OLD.original_file_name,
        OLD.mime_type, OLD.file_size_bytes, OLD.valid_from, OLD.valid_until,
        OLD.submitted_at) THEN
        RAISE EXCEPTION
            'Gönderilmiş evrak bilgileri değiştirilemez; yeni sürüm yükleyin.';
    END IF;

    IF OLD.status <> 'pending' THEN
        RAISE EXCEPTION
            'İncelenmiş evrak kararı değiştirilemez; yeni sürüm yükleyin.';
    END IF;

    IF NEW.status NOT IN ('approved', 'rejected') THEN
        RAISE EXCEPTION
            'Evrak kararı approved veya rejected olmalıdır.';
    END IF;

    IF NEW.reviewed_by IS NULL THEN
        RAISE EXCEPTION
            'Evrakı inceleyen kullanıcı belirtilmelidir.';
    END IF;

    IF NEW.status = 'rejected'
       AND (NEW.review_note IS NULL OR CHAR_LENGTH(TRIM(NEW.review_note)) = 0) THEN
        RAISE EXCEPTION
            'Reddedilen evrak için inceleme notu girilmelidir.';
    END IF;

    NEW.reviewed_at := clock_timestamp();
    RETURN NEW;
END;
$$;

CREATE TRIGGER vendor_documents_guard
BEFORE INSERT OR UPDATE OR DELETE
ON public.vendor_documents
FOR EACH ROW
EXECUTE FUNCTION public.guard_vendor_document();

CREATE OR REPLACE FUNCTION public.protect_vendor_document_truncate()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Firma evrak geçmişi topluca silinemez.';
END;
$$;

CREATE TRIGGER vendor_documents_no_truncate
BEFORE TRUNCATE
ON public.vendor_documents
FOR EACH STATEMENT
EXECUTE FUNCTION public.protect_vendor_document_truncate();

COMMIT;

SELECT
    (SELECT COUNT(*)
     FROM information_schema.tables
     WHERE table_schema = 'public'
       AND table_name = 'vendor_documents') AS tablo_sayisi,
    (SELECT COUNT(*)
     FROM pg_trigger
     WHERE tgrelid = 'public.vendor_documents'::regclass
       AND NOT tgisinternal) AS tetikleyici_sayisi;

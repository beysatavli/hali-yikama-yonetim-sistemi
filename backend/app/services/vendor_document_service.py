import re
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.appointment_access import require_active_user
from app.auth.vendor_access import has_vendor_role
from app.models.evidence import MediaFile
from app.models.vendor import Vendor
from app.models.vendor_document import VendorDocument
from app.schemas.vendor_document import DocumentPage, DocumentRead, DocumentReview, DocumentStatus, DocumentSubmission
from app.services.admin_audit_service import record_admin_action
from app.services.vendor_document_storage import VendorDocumentStorage, validate_document


def require_document_vendor(session: Session, user_id: int, vendor_id: int, *, lock: bool = False):
    require_active_user(session, user_id)
    query = select(Vendor).where(Vendor.id == vendor_id, Vendor.deleted_at.is_(None))
    vendor = session.scalar(query.with_for_update() if lock else query)
    if vendor is None or (
        vendor.owner_user_id != user_id
        and not has_vendor_role(session, user_id, vendor_id, {"vendor_manager"})
    ):
        raise LookupError("Firma bulunamadı.")


def list_documents(
    session: Session, *, vendor_id: int | None, status: DocumentStatus | None, limit: int, offset: int,
) -> DocumentPage:
    query = select(VendorDocument)
    if vendor_id is not None:
        query = query.where(VendorDocument.vendor_id == vendor_id)
    if status is not None:
        query = query.where(VendorDocument.status == status)
    rows = session.scalars(query.order_by(
        VendorDocument.submitted_at.desc(), VendorDocument.id.desc(),
    ).offset(offset).limit(limit + 1)).all()
    return DocumentPage(items=[DocumentRead.model_validate(row) for row in rows[:limit]], has_more=len(rows) > limit)


def get_document(session: Session, document_id: int, *, vendor_id: int | None = None, lock: bool = False):
    query = select(VendorDocument).where(VendorDocument.id == document_id)
    if vendor_id is not None:
        query = query.where(VendorDocument.vendor_id == vendor_id)
    document = session.scalar(query.with_for_update() if lock else query)
    if document is None:
        raise LookupError("Firma evrakı bulunamadı.")
    return document


def document_media(session: Session, document: VendorDocument, storage: VendorDocumentStorage) -> MediaFile:
    match = re.fullmatch(r"media:([1-9][0-9]{0,18})", document.file_reference)
    if match is None or int(match[1]) > 2**63 - 1:
        raise FileNotFoundError("Firma evrakı dosyası bulunamadı.")
    media = session.get(MediaFile, int(match[1]))
    if (
        media is None or media.storage_bucket != storage.bucket or media.sha256 is None
        or media.uploaded_by != document.submitted_by or media.size_bytes != document.file_size_bytes
        or media.original_name != document.original_file_name or media.mime_type != document.mime_type
    ):
        raise FileNotFoundError("Firma evrakı dosyası bulunamadı.")
    return media


def upload_document(
    session: Session, user_id: int, vendor_id: int, data: DocumentSubmission,
    content: bytes, content_type: str, original_name: str, storage: VendorDocumentStorage,
) -> tuple[DocumentRead, bool]:
    # Serialize version assignment and retries for the same vendor.
    require_document_vendor(session, user_id, vendor_id, lock=True)
    metadata, extension = validate_document(content, content_type, original_name)
    latest = session.scalar(select(VendorDocument).where(
        VendorDocument.vendor_id == vendor_id, VendorDocument.document_type == data.document_type,
    ).order_by(VendorDocument.version_number.desc()).limit(1).with_for_update())
    if (
        latest is not None and latest.status == "pending" and latest.submitted_by == user_id
        and latest.valid_from == data.valid_from and latest.valid_until == data.valid_until
        and latest.original_file_name == metadata["original_name"] and latest.mime_type == metadata["mime_type"]
    ):
        try:
            media = document_media(session, latest, storage)
            if media.sha256 == metadata["sha256"]:
                storage.read(media)
                return DocumentRead.model_validate(latest), False
        except OSError:
            # A missing or corrupt file can be replaced by a new version.
            pass

    key = storage.write(content, extension)
    try:
        media = MediaFile(uploaded_by=user_id, storage_bucket=storage.bucket, storage_key=key, **metadata)
        session.add(media)
        session.flush()
        document = VendorDocument(
            vendor_id=vendor_id, submitted_by=user_id, **data.model_dump(),
            version_number=1 if latest is None else latest.version_number + 1,
            file_reference=f"media:{media.id}", original_file_name=media.original_name,
            mime_type=media.mime_type, file_size_bytes=media.size_bytes,
        )
        session.add(document)
        session.flush()
        result = DocumentRead.model_validate(document)
    except Exception:
        try:
            session.rollback()
        finally:
            storage.remove(key)
        raise
    # Keep the file if the database committed but its acknowledgement was lost.
    session.commit()
    return result, True


def review_document(
    session: Session, reviewer_id: int, document_id: int, data: DocumentReview, *, request_id: UUID | None = None,
) -> DocumentRead:
    document = get_document(session, document_id, lock=True)
    if document.status != "pending":
        if (document.status, document.reviewed_by, document.review_note) == (
            data.status, reviewer_id, data.review_note,
        ):
            return DocumentRead.model_validate(document)
        raise ValueError("İncelenmiş evrak kararı değiştirilemez.")
    document.status = data.status
    document.reviewed_by = reviewer_id
    document.review_note = data.review_note
    record_admin_action(
        session, actor_id=reviewer_id, action_type="vendor_document_reviewed",
        resource_type="vendor_document", resource_id=document.id, summary="Firma evrakı incelendi.",
        details={"vendor_id": document.vendor_id, "previous_status": "pending", "status": data.status},
        request_id=request_id,
    )
    session.flush()
    session.refresh(document)
    result = DocumentRead.model_validate(document)
    session.commit()
    return result

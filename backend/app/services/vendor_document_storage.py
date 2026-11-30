import hashlib
import re

from app.services.photo_storage import PHOTO_FORMATS, PhotoUploadError, clean_original_name, validate_photo
from app.services.private_file_storage import PrivateFileStorage, private_media_root


MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
DOCUMENT_FORMATS = {ext: mime for mime, ext in PHOTO_FORMATS.values()} | {"pdf": "application/pdf"}


class VendorDocumentStorage(PrivateFileStorage):
    def __init__(self, root):
        super().__init__(
            root, bucket="local-vendor-documents", formats=DOCUMENT_FORMATS,
            max_bytes=MAX_DOCUMENT_BYTES, label="Firma evrakı",
        )


def get_vendor_document_storage():
    return VendorDocumentStorage(private_media_root() / "vendor_documents")


def validate_document(content: bytes, content_type: str, original_name: str):
    if not content or len(content) > MAX_DOCUMENT_BYTES:
        raise PhotoUploadError("Evrak boş olamaz ve 10 MiB sınırını aşamaz.", 413)
    if content_type not in DOCUMENT_FORMATS.values():
        raise PhotoUploadError("PDF, JPEG, PNG veya WebP evrak yükleyin.", 415)
    if content_type != "application/pdf":
        return validate_photo(content, content_type, original_name)

    name = clean_original_name(original_name)
    if not re.match(rb"%PDF-(1\.[0-7]|2\.0)[\r\n]", content):
        raise PhotoUploadError("Dosya içeriği bildirilen PDF türüyle eşleşmiyor.", 415)
    trailer = re.search(rb"startxref\s+(\d{1,8})\s+%%EOF\s*\Z", content[-1024:])
    if not trailer:
        raise PhotoUploadError("PDF dosyası eksik veya bozuk.")
    offset = int(trailer[1])
    if not re.match(rb"(xref\s|\d+\s+\d+\s+obj\s)", content[offset:offset + 64]):
        raise PhotoUploadError("PDF dosyasının çapraz başvuru tablosu bulunamadı.")
    return {
        "original_name": name, "mime_type": content_type,
        "size_bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(),
    }, "pdf"

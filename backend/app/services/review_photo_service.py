import hashlib
from io import BytesIO

from PIL import Image, ImageOps
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer_feedback import VendorReview, VendorReviewPhoto, review_is_visible
from app.models.evidence import MediaFile
from app.models.vendor import Vendor
from app.services.photo_storage import PhotoStorage, PhotoUploadError, validate_photo
from app.services.private_file_storage import private_media_root


MAX_REVIEW_PHOTOS = 5


def get_review_photo_storage() -> PhotoStorage:
    return PhotoStorage(private_media_root() / "review-photos")


def public_image(content: bytes, content_type: str, original_name: str) -> tuple[bytes, dict]:
    validate_photo(content, content_type, original_name)
    with Image.open(BytesIO(content)) as source:
        source = ImageOps.exif_transpose(source)
        source.thumbnail((2048, 2048))
        # Use a fresh image so the published file has no EXIF, location or original filename.
        pixels = source.convert("RGBA")
        image = Image.new("RGB", pixels.size, "white")
        image.paste(pixels, mask=pixels.getchannel("A"))
        output = BytesIO()
        image.save(output, format="JPEG", quality=90)
        sanitized = output.getvalue()
    return sanitized, {
        "original_name": "yorum.jpg",
        "mime_type": "image/jpeg",
        "width_px": image.width,
        "height_px": image.height,
        "size_bytes": len(sanitized),
        "sha256": hashlib.sha256(sanitized).hexdigest(),
    }


def attach_review_photo(
    db: Session, review: VendorReview, content: bytes, content_type: str, original_name: str,
    storage: PhotoStorage,
) -> tuple[int, bool]:
    sanitized, metadata = public_image(content, content_type, original_name)
    existing = db.execute(
        select(VendorReviewPhoto, MediaFile)
        .join(MediaFile, MediaFile.id == VendorReviewPhoto.media_file_id)
        .where(VendorReviewPhoto.review_id == review.id)
    ).all()
    for photo, media in existing:
        if media.sha256 == metadata["sha256"]:
            storage.read(media)
            return photo.id, False
    if len(existing) >= MAX_REVIEW_PHOTOS:
        raise PhotoUploadError(f"Bir değerlendirmeye en fazla {MAX_REVIEW_PHOTOS} fotoğraf eklenebilir.", 409)

    key = storage.write(sanitized, "jpg")
    try:
        media = MediaFile(uploaded_by=review.customer_id, storage_bucket=storage.bucket, storage_key=key, **metadata)
        db.add(media)
        db.flush()
        photo = VendorReviewPhoto(review_id=review.id, media_file_id=media.id, uploaded_by=review.customer_id)
        db.add(photo)
        db.flush()
        photo_id = photo.id
    except Exception:
        db.rollback()
        storage.remove(key)
        raise
    # A retry can find a committed photo even if the database lost its commit acknowledgement.
    db.commit()
    return photo_id, True


def review_photo_content(
    db: Session, photo_id: int, storage: PhotoStorage, *, public: bool,
) -> tuple[bytes, str]:
    statement = (
        select(MediaFile).select_from(VendorReviewPhoto)
        .join(MediaFile, MediaFile.id == VendorReviewPhoto.media_file_id)
        .where(VendorReviewPhoto.id == photo_id)
    )
    if public:
        statement = (
            statement.join(VendorReview, VendorReview.id == VendorReviewPhoto.review_id)
            .join(Vendor, Vendor.id == VendorReview.vendor_id)
            .where(Vendor.deleted_at.is_(None), Vendor.status == "approved", review_is_visible())
        )
    media = db.scalar(statement)
    if media is None:
        raise FileNotFoundError("Değerlendirme fotoğrafı bulunamadı.")
    return storage.read(media), media.mime_type

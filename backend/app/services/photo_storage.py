import hashlib
from io import BytesIO
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from app.services.private_file_storage import PrivateFileStorage, private_media_root


MAX_PHOTO_BYTES = 10 * 1024 * 1024
MAX_PHOTO_PIXELS = 25_000_000
PHOTO_FORMATS = {"JPEG": ("image/jpeg", "jpg"), "PNG": ("image/png", "png"), "WEBP": ("image/webp", "webp")}


class PhotoUploadError(ValueError):
    def __init__(self, message: str, status_code=422):
        super().__init__(message)
        self.status_code = status_code


def clean_original_name(original_name: str) -> str:
    name = original_name.replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not name or len(name) > 255 or any(ord(char) < 32 or ord(char) == 127 for char in name):
        raise PhotoUploadError("Geçerli bir dosya adı gerekiyor.")
    return name


def validate_photo(content: bytes, content_type: str, original_name: str):
    if not content or len(content) > MAX_PHOTO_BYTES:
        raise PhotoUploadError("Fotoğraf boş olamaz ve 10 MiB sınırını aşamaz.", 413)
    if content_type not in {mime for mime, _ in PHOTO_FORMATS.values()}:
        raise PhotoUploadError("JPEG, PNG veya WebP fotoğraf yükleyin.", 415)
    name = clean_original_name(original_name)
    try:
        with Image.open(BytesIO(content), formats=list(PHOTO_FORMATS)) as image:
            mime, extension = PHOTO_FORMATS[image.format]
            width, height = image.size
            if width * height > MAX_PHOTO_PIXELS:
                raise PhotoUploadError("Fotoğraf en fazla 25 milyon piksel olabilir.")
            if mime != content_type:
                raise PhotoUploadError("Dosya içeriği bildirilen görsel türüyle eşleşmiyor.", 415)
            image.verify()
        with Image.open(BytesIO(content), formats=list(PHOTO_FORMATS)) as image:
            image.load()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise PhotoUploadError("Fotoğraf okunamıyor veya bozuk.") from error
    return {
        "original_name": name, "mime_type": mime, "width_px": width, "height_px": height,
        "size_bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(),
    }, extension


class PhotoStorage(PrivateFileStorage):
    def __init__(self, root: Path):
        super().__init__(root, bucket="local-private", formats={ext: mime for mime, ext in PHOTO_FORMATS.values()},
                         max_bytes=MAX_PHOTO_BYTES, label="Fotoğraf")


def get_photo_storage():
    return PhotoStorage(private_media_root())

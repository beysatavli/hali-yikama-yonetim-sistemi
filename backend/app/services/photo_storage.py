import hashlib
import os
import re
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from PIL import Image, UnidentifiedImageError


MAX_PHOTO_BYTES = 10 * 1024 * 1024
MAX_PHOTO_PIXELS = 25_000_000
PHOTO_FORMATS = {"JPEG": ("image/jpeg", "jpg"), "PNG": ("image/png", "png"), "WEBP": ("image/webp", "webp")}


class PhotoUploadError(ValueError):
    def __init__(self, message: str, status_code=422):
        super().__init__(message)
        self.status_code = status_code


def validate_photo(content: bytes, content_type: str, original_name: str):
    if not content or len(content) > MAX_PHOTO_BYTES:
        raise PhotoUploadError("Fotoğraf boş olamaz ve 10 MiB sınırını aşamaz.", 413)
    if content_type not in {mime for mime, _ in PHOTO_FORMATS.values()}:
        raise PhotoUploadError("JPEG, PNG veya WebP fotoğraf yükleyin.", 415)
    name = original_name.replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not name or len(name) > 255 or any(ord(char) < 32 or ord(char) == 127 for char in name):
        raise PhotoUploadError("Geçerli bir dosya adı gerekiyor.")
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


class PhotoStorage:
    bucket = "local-private"

    def __init__(self, root: Path):
        self.root = root.resolve()

    def write(self, content: bytes, extension: str) -> str:
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        key = f"{uuid4().hex}.{extension}"
        target = self.root / key
        output = target.open("xb")
        try:
            with output:
                target.chmod(0o600)
                output.write(content)
                output.flush()
                os.fsync(output.fileno())
        except OSError:
            target.unlink(missing_ok=True)
            raise
        return key

    def path(self, key: str) -> Path:
        if not re.fullmatch(r"[a-f0-9]{32}\.(jpg|png|webp)", key):
            raise FileNotFoundError("Fotoğraf dosyası bulunamadı.")
        target = (self.root / key).resolve()
        if not target.is_relative_to(self.root):
            raise FileNotFoundError("Fotoğraf dosyası bulunamadı.")
        return target

    def remove(self, key: str):
        self.path(key).unlink(missing_ok=True)

    def read(self, media) -> bytes:
        if (
            media.storage_bucket != self.bucket
            or media.size_bytes > MAX_PHOTO_BYTES
            or media.mime_type not in {mime for mime, _ in PHOTO_FORMATS.values()}
        ):
            raise FileNotFoundError("Fotoğraf dosyası bu depoda bulunamadı.")
        with self.path(media.storage_key).open("rb") as source:
            content = source.read(MAX_PHOTO_BYTES + 1)
        if len(content) != media.size_bytes or (
            media.sha256 is not None and hashlib.sha256(content).hexdigest() != media.sha256
        ):
            raise OSError("Fotoğraf dosyasının bütünlüğü doğrulanamadı.")
        return content


def get_photo_storage():
    default = Path(__file__).resolve().parents[2] / "private_media"
    return PhotoStorage(Path(os.getenv("MEDIA_ROOT", str(default))))

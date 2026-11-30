import hashlib
import os
import re
from pathlib import Path
from uuid import uuid4


def private_media_root() -> Path:
    default = Path(__file__).resolve().parents[2] / "private_media"
    return Path(os.getenv("MEDIA_ROOT", str(default)))


class PrivateFileStorage:
    def __init__(self, root: Path, *, bucket: str, formats: dict[str, str], max_bytes: int, label: str):
        self.root = root.resolve()
        self.bucket = bucket
        self.formats = formats
        self.max_bytes = max_bytes
        self.label = label

    def write(self, content: bytes, extension: str) -> str:
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        key = f"{uuid4().hex}.{extension}"
        target = self.path(key)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "wb") as output:
                output.write(content)
                output.flush()
                os.fsync(output.fileno())
        except OSError:
            target.unlink(missing_ok=True)
            raise
        return key

    def path(self, key: str) -> Path:
        stem, _, extension = key.rpartition(".")
        if not re.fullmatch(r"[a-f0-9]{32}", stem) or extension not in self.formats:
            raise FileNotFoundError(f"{self.label} dosyası bulunamadı.")
        target = (self.root / key).resolve()
        if not target.is_relative_to(self.root):
            raise FileNotFoundError(f"{self.label} dosyası bulunamadı.")
        return target

    def remove(self, key: str):
        self.path(key).unlink(missing_ok=True)

    def read(self, media) -> bytes:
        if (
            media.storage_bucket != self.bucket
            or media.size_bytes > self.max_bytes
            or media.mime_type not in self.formats.values()
        ):
            raise FileNotFoundError(f"{self.label} dosyası bu depoda bulunamadı.")
        with self.path(media.storage_key).open("rb") as source:
            content = source.read(self.max_bytes + 1)
        if len(content) != media.size_bytes or (
            media.sha256 is not None and hashlib.sha256(content).hexdigest() != media.sha256
        ):
            raise OSError(f"{self.label} dosyasının bütünlüğü doğrulanamadı.")
        return content

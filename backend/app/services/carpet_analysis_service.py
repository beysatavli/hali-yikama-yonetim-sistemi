import os
from io import BytesIO
from time import monotonic

import httpx
from PIL import Image, ImageOps
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.carpet_analysis import CarpetAnalysis
from app.schemas.carpet_analysis import CarpetAnalysisPage, CarpetAnalysisRead, FindingResult
from app.services.evidence_service import EvidenceService
from app.services.order_policy_service import media_consent
from app.services.photo_storage import MAX_PHOTO_PIXELS, PHOTO_FORMATS, PhotoStorage, PhotoUploadError


class AnalysisUnavailable(RuntimeError):
    pass


class AnalysisFailed(RuntimeError):
    pass


class PhotoAnalyzer:
    def __init__(self, url: httpx.URL, token: str, name: str, version: str):
        self.url = url
        self.token = token
        self.name = name
        self.version = version

    def analyze(self, content: bytes) -> FindingResult:
        deadline = monotonic() + 15
        try:
            with httpx.Client(timeout=httpx.Timeout(12, connect=3), trust_env=False) as client:
                with client.stream(
                    "POST", self.url, headers={"Authorization": f"Bearer {self.token}"},
                    data={"model_name": self.name, "model_version": self.version},
                    files={"photo": ("carpet.jpg", content, "image/jpeg")},
                ) as response:
                    response.raise_for_status()
                    payload = bytearray()
                    for chunk in response.iter_bytes():
                        if monotonic() > deadline:
                            raise AnalysisFailed("Analiz hizmeti süre sınırını aştı.")
                        if len(payload) + len(chunk) > 128 * 1024:
                            raise AnalysisFailed("Analiz yanıtı boyut sınırını aştı.")
                        payload.extend(chunk)
        except httpx.HTTPError as error:
            raise AnalysisFailed("Analiz hizmeti yanıt vermedi veya isteği reddetti.") from error
        try:
            return FindingResult.model_validate_json(payload)
        except ValidationError as error:
            raise AnalysisFailed("Analiz hizmeti geçerli bir sonuç döndürmedi.") from error


def configured_analyzer() -> PhotoAnalyzer:
    try:
        url = httpx.URL(os.getenv("CARPET_ANALYSIS_URL", ""))
    except httpx.InvalidURL:
        raise AnalysisUnavailable("Fotoğraf analiz hizmeti yapılandırılmamış.") from None
    name = os.getenv("CARPET_ANALYSIS_MODEL", "").strip()
    version = os.getenv("CARPET_ANALYSIS_MODEL_VERSION", "").strip()
    token = os.getenv("CARPET_ANALYSIS_TOKEN", "").strip()
    if (url.scheme != "https" or not url.host or url.userinfo or url.query or url.fragment
            or not token or not all(0 < len(value) <= 100 and value.isprintable() for value in (name, version))):
        raise AnalysisUnavailable("Fotoğraf analiz hizmeti yapılandırılmamış.")
    return PhotoAnalyzer(url, token, name, version)


def analysis_photo(content: bytes) -> bytes:
    with Image.open(BytesIO(content), formats=list(PHOTO_FORMATS)) as source:
        if source.width * source.height > MAX_PHOTO_PIXELS:
            raise PhotoUploadError("Fotoğraf en fazla 25 milyon piksel olabilir.")
        oriented = ImageOps.exif_transpose(source)
        oriented.thumbnail((1600, 1600))
        image = oriented.convert("RGB")
        image.info.clear()
        output = BytesIO()
        image.save(output, format="JPEG", quality=90)
        return output.getvalue()


def analyze_photo(db: Session, user_id: int, photo_id: int, storage: PhotoStorage) -> tuple[CarpetAnalysisRead, bool]:
    photo, media, order = EvidenceService.get_photo_context(db, user_id, photo_id, lock=True)
    if media_consent(db, order, "ai_analysis") != "granted":
        raise PermissionError("Fotoğraf analizi için sipariş sahibinin AI analiz izni gereklidir.")
    analyzer = configured_analyzer()
    existing = db.scalar(select(CarpetAnalysis).where(
        CarpetAnalysis.photo_id == photo.id, CarpetAnalysis.model_name == analyzer.name,
        CarpetAnalysis.model_version == analyzer.version, CarpetAnalysis.status == "succeeded",
    ).order_by(CarpetAnalysis.id.desc()).limit(1))
    if existing is not None:
        return CarpetAnalysisRead.model_validate(existing), False

    content = analysis_photo(storage.read(media))
    analysis = CarpetAnalysis(
        photo_id=photo.id, order_item_id=photo.order_item_id, requested_by=user_id,
        model_name=analyzer.name, model_version=analyzer.version,
    )
    # Consent changes also lock the order. Keep the lock until the provider call and insert finish.
    try:
        analysis.raw_result = analyzer.analyze(content).model_dump(mode="json")
        analysis.status = "succeeded"
    except AnalysisFailed as error:
        analysis.status = "failed"
        analysis.raw_result = {}
        analysis.error_message = str(error)
    db.add(analysis)
    db.flush()
    result = CarpetAnalysisRead.model_validate(analysis)
    db.commit()
    return result, True


def photo_analyses(db: Session, user_id: int, photo_id: int, offset: int, limit: int) -> CarpetAnalysisPage:
    EvidenceService.get_photo_context(db, user_id, photo_id)
    rows = db.scalars(select(CarpetAnalysis).where(CarpetAnalysis.photo_id == photo_id).order_by(
        CarpetAnalysis.id.desc(),
    ).offset(offset).limit(limit + 1)).all()
    return CarpetAnalysisPage(items=rows[:limit], has_more=len(rows) > limit)

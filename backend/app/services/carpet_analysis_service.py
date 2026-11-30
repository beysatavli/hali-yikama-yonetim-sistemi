from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.carpet import Carpet
from app.models.carpet_analysis import CarpetAnalysis
from app.models.carpet_type import CarpetType
from app.models.order_item import OrderItem
from app.schemas.carpet_analysis import CarpetAnalysisCorrection, CarpetAnalysisPage, CarpetAnalysisRead
from app.services.carpet_analysis_provider import AnalysisFailed, analysis_photo, configured_analyzer
from app.services.evidence_service import EvidenceService
from app.services.order_policy_service import media_consent
from app.services.photo_storage import PhotoStorage


def authorized_analysis_photo(db: Session, user_id: int, photo_id: int, *, lock: bool = False):
    photo, media, order = EvidenceService.get_photo_context(db, user_id, photo_id, lock=lock)
    if media_consent(db, order, "ai_analysis") != "granted":
        raise PermissionError("Fotoğraf analizi için sipariş sahibinin AI analiz izni gereklidir.")
    return photo, media, order


def analyze_photo(db: Session, user_id: int, photo_id: int, storage: PhotoStorage) -> tuple[CarpetAnalysisRead, bool]:
    photo, media, _ = authorized_analysis_photo(db, user_id, photo_id, lock=True)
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
        result = analyzer.analyze(content)
        absent = {key for key in ("carpet_type", "texture") if getattr(result, key) is None}
        analysis.raw_result = result.model_dump(mode="json", exclude=absent)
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


def save_carpet_correction(
    db: Session, customer_id: int, photo_id: int, analysis_id: int, data: CarpetAnalysisCorrection,
) -> Carpet:
    photo, _, order = authorized_analysis_photo(db, customer_id, photo_id, lock=True)
    if customer_id != order.customer_id:
        raise LookupError("Analiz bulunamadı.")
    analysis = db.scalar(select(CarpetAnalysis).where(
        CarpetAnalysis.id == analysis_id, CarpetAnalysis.photo_id == photo.id,
        CarpetAnalysis.order_item_id == photo.order_item_id,
    ))
    if analysis is None:
        raise LookupError("Analiz bulunamadı.")
    if analysis.status != "succeeded" or analysis.raw_result.get("image_usable") is not True:
        raise ValueError("Halı kartına uygulanabilir bir analiz bulunamadı.")
    item = db.get(OrderItem, photo.order_item_id)
    carpet = db.scalar(select(Carpet).where(
        Carpet.id == item.carpet_id, Carpet.customer_id == customer_id,
    ).with_for_update())
    if carpet is None or not carpet.is_active:
        raise LookupError("Aktif halı kartı bulunamadı.")
    values = data.model_dump(exclude_unset=True)
    if (kind_id := data.carpet_type_id) is not None:
        carpet_type = db.get(CarpetType, kind_id)
        if carpet_type is None or not carpet_type.is_active:
            raise ValueError("Aktif bir halı türü seçin.")
    for field, value in values.items():
        setattr(carpet, field, value)
    db.commit()
    db.refresh(carpet)
    return carpet

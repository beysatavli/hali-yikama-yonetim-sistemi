from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.carpet_analysis import CarpetAnalysis
from app.schemas.carpet_analysis import CarpetAnalysisPage, CarpetAnalysisRead
from app.services.carpet_analysis_provider import AnalysisFailed, analysis_photo, configured_analyzer
from app.services.evidence_service import EvidenceService
from app.services.order_policy_service import media_consent
from app.services.photo_storage import PhotoStorage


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

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.carpet import Carpet
from app.models.carpet_analysis import CarpetAnalysis, CarpetProfileVersion
from app.models.carpet_type import CarpetType
from app.schemas.carpet_analysis import CarpetAnalysisCorrection, CarpetAnalysisPage, CarpetAnalysisRead
from app.services.carpet_analysis_provider import AnalysisFailed, analysis_photo, configured_analyzer
from app.services.evidence_service import EvidenceService
from app.services.order_policy_service import media_consent
from app.services.photo_storage import PhotoStorage


def authorized_analysis_photo(db: Session, user_id: int, photo_id: int, *, lock: bool = False):
    photo, media, context = EvidenceService.get_photo_context(db, user_id, photo_id, lock=lock)
    if isinstance(context, Carpet):
        if not context.is_active:
            raise LookupError("Aktif halı kartı bulunamadı.")
        consent = EvidenceService.latest_carpet_consent(db, user_id, context.id, "ai_analysis")
        if consent is None or consent.decision != "granted":
            raise PermissionError("Fotoğraf analizi için halı sahibinin AI analiz izni gereklidir.")
    elif media_consent(db, context, "ai_analysis") != "granted":
        raise PermissionError("Fotoğraf analizi için sipariş sahibinin AI analiz izni gereklidir.")
    return photo, media, context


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
        photo_id=photo.id, order_item_id=photo.order_item_id, carpet_id=photo.carpet_id, requested_by=user_id,
        model_name=analyzer.name, model_version=analyzer.version,
    )
    # The order or carpet lock serializes consent changes and duplicate requests.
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
    photo, _, context = authorized_analysis_photo(db, customer_id, photo_id, lock=True)
    if customer_id != context.customer_id:
        raise LookupError("Analiz bulunamadı.")
    analysis = db.scalar(select(CarpetAnalysis).where(
        CarpetAnalysis.id == analysis_id, CarpetAnalysis.photo_id == photo.id,
        CarpetAnalysis.carpet_id == photo.carpet_id, CarpetAnalysis.order_item_id == photo.order_item_id,
    ))
    if analysis is None:
        raise LookupError("Analiz bulunamadı.")
    if analysis.status != "succeeded" or analysis.raw_result.get("image_usable") is not True:
        raise ValueError("Halı kartına uygulanabilir bir analiz bulunamadı.")
    carpet = context if isinstance(context, Carpet) else db.scalar(select(Carpet).where(
        Carpet.id == photo.carpet_id, Carpet.customer_id == customer_id,
    ).with_for_update())
    if carpet is None or not carpet.is_active:
        raise LookupError("Aktif halı kartı bulunamadı.")
    values = data.model_dump(exclude_unset=True)
    if (kind_id := data.carpet_type_id) is not None:
        carpet_type = db.get(CarpetType, kind_id)
        if carpet_type is None or not carpet_type.is_active:
            raise ValueError("Aktif bir halı türü seçin.")
    if photo.order_item_id is None:
        save_preorder_profile(db, carpet, analysis.id, values)
    else:
        for field, value in values.items():
            setattr(carpet, field, value)
    db.commit()
    db.refresh(carpet)
    return carpet


def save_preorder_profile(db: Session, carpet: Carpet, analysis_id: int, values: dict) -> None:
    # The carpet row is already locked. SQL 76 validates the next version and updates the current card.
    latest = db.scalar(select(CarpetProfileVersion).where(
        CarpetProfileVersion.carpet_id == carpet.id,
    ).order_by(CarpetProfileVersion.version_number.desc()).limit(1))
    snapshot = {
        field: values.get(field, getattr(carpet, field))
        for field in ("name", "carpet_type_id", "color", "description", "length_m", "width_m", "has_stains")
    }
    texture = values.get("texture", carpet.texture)
    if (
        latest is not None and latest.source_ai_analysis_id == analysis_id and texture == carpet.texture
        and all(getattr(latest, field) == value for field, value in snapshot.items())
        and all(getattr(carpet, field) == value for field, value in snapshot.items())
    ):
        return

    db.add(CarpetProfileVersion(
        carpet_id=carpet.id, customer_id=carpet.customer_id, saved_by=carpet.customer_id,
        version_number=1 if latest is None else latest.version_number + 1,
        source_ai_analysis_id=analysis_id, **snapshot,
    ))
    db.flush()
    # The existing texture column is on carpets and is outside the SQL 76 snapshot.
    carpet.texture = texture

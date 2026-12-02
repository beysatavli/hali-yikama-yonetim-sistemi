from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Path, Query, Request, Response, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.routing import APIRoute
from pydantic import AwareDatetime, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.auth.appointment_access import require_active_user
from app.auth.dependencies import get_current_user_id, require_role, security
from app.database import get_db
from app.models.stain_type import StainType
from app.routes.carpet import serialize_carpet
from app.routes.private_uploads import PRIVATE_HEADERS, bounded_multipart
from app.routes.stain import serialize_stain
from app.schemas.carpet_analysis import (
    CarpetAnalysisCorrection, CarpetAnalysisPage, CarpetAnalysisRead, MeasurementRead, ReferenceMeasurement,
)
from app.schemas.evidence import (
    CarpetPhotoConsentResponse, CarpetPhotoConsentUpdate, CarpetPhotoResponse, DamageCreate,
    EvidenceStainCreate, ObservationPhotoCreate, PhotoCreate, PhotoPhase,
)
from app.services.evidence_service import EvidenceService
from app.services.carpet_analysis_provider import AnalysisUnavailable, analysis_photo
from app.services.carpet_analysis_service import analyze_photo, authorized_analysis_photo, photo_analyses, save_carpet_correction
from app.services.carpet_measurement_service import estimate_carpet_area
from app.services.photo_storage import MAX_PHOTO_BYTES, PhotoStorage, PhotoUploadError, get_photo_storage


MAX_UPLOAD_BODY_BYTES = MAX_PHOTO_BYTES + 64 * 1024


class EvidenceRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()
        upload = self.path.endswith("/photos") and "POST" in self.methods

        async def guarded(request: Request):
            try:
                if not upload:
                    response = await handler(request)
                else:
                    # FastAPI ordinarily parses multipart before resolving dependencies.
                    get_current_user_id(await security(request))
                    async with bounded_multipart(
                        request, limit=MAX_UPLOAD_BODY_BYTES, max_fields=4, label="Fotoğraf",
                    ) as bounded:
                        response = await handler(bounded)
            except HTTPException as error:
                error.headers = {**(error.headers or {}), **PRIVATE_HEADERS}
                raise
            response.headers.update(PRIVATE_HEADERS)
            return response

        return guarded


router = APIRouter(prefix="/api/evidence", tags=["Evidence"], route_class=EvidenceRoute)


def translate_error(error):
    if isinstance(error, PhotoUploadError):
        return HTTPException(error.status_code, detail=str(error))
    if isinstance(error, LookupError):
        return HTTPException(404, detail=str(error))
    if isinstance(error, PermissionError) and error.errno is None:
        return HTTPException(403, detail=str(error))
    if isinstance(error, ValueError):
        return HTTPException(409, detail=str(error))
    if isinstance(error, IntegrityError):
        return HTTPException(409, detail="Kanıt bağlantısı veritabanı kurallarıyla çakışıyor.")
    if isinstance(error, DBAPIError) and getattr(error.orig, "sqlstate", None) in {
        "P0001", "40001", "40P01", "55P03",
    }:
        return HTTPException(409, detail="Kanıt veya kontrol kuralı nedeniyle işlem tamamlanamadı.")
    if isinstance(error, (DBAPIError, OSError)):
        return HTTPException(503, detail="Kanıt kaydı veya dosyası şu anda kullanılamıyor.")
    raise error


def serialize_photo(photo, media):
    return {
        "id": photo.id, "order_item_id": photo.order_item_id, "media_file_id": photo.media_file_id,
        "inspection_id": photo.inspection_id, "phase": photo.phase, "caption": photo.caption,
        "captured_at": photo.captured_at, "created_at": photo.created_at,
        "uploaded_by": media.uploaded_by, "original_name": media.original_name,
        "mime_type": media.mime_type, "size_bytes": media.size_bytes,
        "width_px": media.width_px, "height_px": media.height_px, "sha256": media.sha256,
        "content_url": f"/api/evidence/photos/{photo.id}/content",
    }


def serialize_carpet_photo(photo, media):
    return {**serialize_photo(photo, media), "carpet_id": photo.carpet_id}


def photo_content_response(photo, media, storage: PhotoStorage) -> Response:
    return Response(storage.read(media), media_type=media.mime_type, headers={
        **PRIVATE_HEADERS,
        "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f'inline; filename="photo-{photo.id}"',
    })


def serialize_record(record):
    return {column.key: getattr(record, column.key) for column in record.__table__.columns}


def serialize_evidence_stains(session: Session, stains):
    type_ids = {stain.stain_type_id for stain in stains}
    if not type_ids:
        return []
    names = dict(session.execute(
        select(StainType.id, StainType.name).where(StainType.id.in_(type_ids))
    ).all())
    return [{**serialize_stain(stain), "stain_type_name": names[stain.stain_type_id]} for stain in stains]


def serialize_item_evidence(session: Session, photos, stains, damages, links):
    return {
        "photos": [serialize_photo(photo, media) for photo, media in photos],
        "stains": serialize_evidence_stains(session, stains),
        "damages": [serialize_record(row) for row in damages],
        "links": [serialize_record(row) for row in links],
    }


@router.get("/quote/{quote_id}")
def get_quote_evidence(quote_id: int, user_id: int = Depends(get_current_user_id),
                       session: Session = Depends(get_db)):
    try:
        contexts = EvidenceService.quote_evidence(session, user_id, quote_id)
        return {"quote_id": quote_id, "items": [{
            "order_item_id": item_id, "inspection_id": inspection_id,
            **serialize_item_evidence(session, photos, stains, damages, links),
        } for item_id, inspection_id, photos, stains, damages, links in contexts]}
    except Exception as error:
        raise translate_error(error)


@router.get("/stain-types")
def list_stain_types(user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    try:
        require_active_user(session, user_id)
        rows = session.scalars(select(StainType).where(StainType.is_active.is_(True)).order_by(StainType.id))
        return [{"id": row.id, "code": row.code, "name": row.name,
                 "requires_description": row.requires_description} for row in rows]
    except Exception as error:
        raise translate_error(error)


@router.get("/order-item/{item_id}")
def list_evidence(item_id: int, user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    try:
        photos, stains, damages, links = EvidenceService.list_evidence(session, user_id, item_id)
        return serialize_item_evidence(session, photos, stains, damages, links)
    except Exception as error:
        raise translate_error(error)


@router.get("/carpet/{carpet_id}/photo-consent", response_model=CarpetPhotoConsentResponse)
def get_carpet_photo_consent(carpet_id: int, user_id: int = Depends(get_current_user_id),
                             session: Session = Depends(get_db)):
    """Halı kartındaki fotoğraf saklama kararını ve güncel izin metnini döndürür."""
    try:
        return EvidenceService.get_carpet_consent(session, user_id, carpet_id, "photo_storage")
    except Exception as error:
        raise translate_error(error)


@router.put("/carpet/{carpet_id}/photo-consent", response_model=CarpetPhotoConsentResponse)
def set_carpet_photo_consent(carpet_id: int, data: CarpetPhotoConsentUpdate,
                             user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    """Halı kartı için fotoğraf saklama iznini verir veya geri çeker."""
    try:
        return EvidenceService.set_carpet_consent(session, user_id, carpet_id, "photo_storage", data)
    except Exception as error:
        session.rollback()
        raise translate_error(error)


@router.get("/carpet/{carpet_id}/ai-consent", response_model=CarpetPhotoConsentResponse)
def get_carpet_ai_consent(carpet_id: int, user_id: int = Depends(get_current_user_id),
                          session: Session = Depends(get_db)):
    """Halı kartı için güncel AI izin metnini ve müşterinin son kararını döndürür."""
    try:
        return EvidenceService.get_carpet_consent(session, user_id, carpet_id, "ai_analysis")
    except Exception as error:
        raise translate_error(error)


@router.put("/carpet/{carpet_id}/ai-consent", response_model=CarpetPhotoConsentResponse)
def set_carpet_ai_consent(carpet_id: int, data: CarpetPhotoConsentUpdate,
                          user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    """Halı kartının fotoğraflarına özel AI iznini verir veya geri çeker."""
    try:
        return EvidenceService.set_carpet_consent(session, user_id, carpet_id, "ai_analysis", data)
    except Exception as error:
        session.rollback()
        raise translate_error(error)


@router.get("/carpet/{carpet_id}/photos", response_model=list[CarpetPhotoResponse])
def list_carpet_photos(carpet_id: int, user_id: int = Depends(get_current_user_id),
                       session: Session = Depends(get_db)):
    """Halı sahibinin halı kartına yüklediği fotoğrafları listeler."""
    try:
        photos = EvidenceService.list_carpet_photos(session, user_id, carpet_id)
        return [serialize_carpet_photo(photo, media) for photo, media in photos]
    except Exception as error:
        raise translate_error(error)


@router.post("/carpet/{carpet_id}/photos", status_code=201, response_model=CarpetPhotoResponse)
def upload_carpet_photo(
    carpet_id: int,
    file: Annotated[UploadFile, File()],
    caption: Annotated[str | None, Form(max_length=2000)] = None,
    captured_at: Annotated[AwareDatetime | None, Form()] = None,
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
    storage: PhotoStorage = Depends(get_photo_storage),
):
    """Bir fotoğrafı doğrudan müşterinin halı kartına kaydeder."""
    try:
        photo, media = EvidenceService.upload_carpet_photo(
            session, user_id, carpet_id, {"caption": caption, "captured_at": captured_at},
            file.file.read(MAX_PHOTO_BYTES + 1), file.content_type, file.filename or "", storage,
        )
        return serialize_carpet_photo(photo, media)
    except Exception as error:
        session.rollback()
        raise translate_error(error)


@router.post("/order-item/{item_id}/photos", status_code=201)
def upload_photo(
    item_id: int,
    file: Annotated[UploadFile, File()],
    phase: Annotated[PhotoPhase, Form()],
    inspection_id: Annotated[int | None, Form(gt=0)] = None,
    caption: Annotated[str | None, Form(max_length=2000)] = None,
    captured_at: Annotated[AwareDatetime | None, Form()] = None,
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
    storage: PhotoStorage = Depends(get_photo_storage),
):
    try:
        data = PhotoCreate(phase=phase, inspection_id=inspection_id, caption=caption, captured_at=captured_at)
        content = file.file.read(MAX_PHOTO_BYTES + 1)
        photo, media = EvidenceService.upload_photo(
            session, user_id, item_id, data.model_dump(), content,
            file.content_type, file.filename or "", storage,
        )
        return serialize_photo(photo, media)
    except ValidationError as error:
        session.rollback()
        raise HTTPException(422, detail=jsonable_encoder(error.errors(include_context=False)))
    except Exception as error:
        session.rollback()
        raise translate_error(error)


@router.get("/photos/{photo_id}/content")
def read_photo(photo_id: int, user_id: int = Depends(get_current_user_id),
               session: Session = Depends(get_db), storage: PhotoStorage = Depends(get_photo_storage)):
    try:
        photo, media = EvidenceService.get_photo(session, user_id, photo_id)
        return photo_content_response(photo, media, storage)
    except Exception as error:
        raise translate_error(error)


@router.post("/photos/{photo_id}/analyses", response_model=CarpetAnalysisRead, status_code=201,
             responses={200: {"model": CarpetAnalysisRead}})
def request_photo_analysis(
    photo_id: Annotated[int, Path(gt=0, le=2**63 - 1)], response: Response,
    user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db),
    storage: PhotoStorage = Depends(get_photo_storage),
):
    try:
        analysis, created = analyze_photo(session, user_id, photo_id, storage)
        if not created:
            response.status_code = 200
        return analysis
    except AnalysisUnavailable as error:
        session.rollback()
        raise HTTPException(503, detail=str(error)) from error
    except Exception as error:
        session.rollback()
        raise translate_error(error)


@router.get("/photos/{photo_id}/analyses", response_model=CarpetAnalysisPage)
def read_photo_analyses(
    photo_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db),
):
    try:
        return photo_analyses(session, user_id, photo_id, offset, limit)
    except Exception as error:
        raise translate_error(error)


@router.get("/photos/{photo_id}/analysis-image", response_class=Response,
            responses={200: {"content": {"image/jpeg": {}}}})
def read_analysis_image(
    photo_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db),
    storage: PhotoStorage = Depends(get_photo_storage),
):
    try:
        _, media, _ = authorized_analysis_photo(session, user_id, photo_id)
        return Response(analysis_photo(storage.read(media)), media_type="image/jpeg",
                        headers={"X-Content-Type-Options": "nosniff"})
    except Exception as error:
        raise translate_error(error)


@router.post("/photos/{photo_id}/measurements/preview", response_model=MeasurementRead)
def preview_photo_measurement(
    photo_id: Annotated[int, Path(gt=0, le=2**63 - 1)], data: ReferenceMeasurement,
    user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db),
):
    try:
        authorized_analysis_photo(session, user_id, photo_id)
        return estimate_carpet_area(data)
    except ValueError as error:
        raise HTTPException(422, detail=str(error)) from error
    except Exception as error:
        raise translate_error(error)


@router.put("/photos/{photo_id}/analyses/{analysis_id}/carpet-profile")
def apply_analysis_to_carpet(
    photo_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    analysis_id: Annotated[int, Path(gt=0, le=2**63 - 1)], data: CarpetAnalysisCorrection,
    user: dict = Depends(require_role("customer")), session: Session = Depends(get_db),
):
    try:
        return serialize_carpet(save_carpet_correction(session, user["user_id"], photo_id, analysis_id, data))
    except Exception as error:
        session.rollback()
        raise translate_error(error)


@router.post("/order-item/{item_id}/stains", status_code=201)
def create_stain(item_id: int, data: EvidenceStainCreate, user_id: int = Depends(get_current_user_id),
                 session: Session = Depends(get_db)):
    try:
        return serialize_stain(EvidenceService.create_stain(session, user_id, item_id, data.model_dump()))
    except Exception as error:
        session.rollback()
        raise translate_error(error)


@router.post("/order-item/{item_id}/damages", status_code=201)
def create_damage(item_id: int, data: DamageCreate, user_id: int = Depends(get_current_user_id),
                  session: Session = Depends(get_db)):
    try:
        return serialize_record(EvidenceService.create_damage(session, user_id, item_id, data.model_dump()))
    except Exception as error:
        session.rollback()
        raise translate_error(error)


@router.post("/photos/{photo_id}/links", status_code=201)
def link_photo(photo_id: int, data: ObservationPhotoCreate, user_id: int = Depends(get_current_user_id),
               session: Session = Depends(get_db)):
    try:
        return serialize_record(EvidenceService.link_photo(session, user_id, photo_id, data.model_dump()))
    except Exception as error:
        session.rollback()
        raise translate_error(error)

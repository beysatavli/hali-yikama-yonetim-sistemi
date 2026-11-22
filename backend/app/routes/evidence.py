from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.routing import APIRoute
from pydantic import AwareDatetime, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.auth.appointment_access import require_active_user
from app.auth.dependencies import get_current_user_id, security
from app.database import get_db
from app.models.stain_type import StainType
from app.routes.stain import serialize_stain
from app.schemas.evidence import (
    DamageCreate, EvidenceStainCreate, ObservationPhotoCreate, PhotoCreate, PhotoPhase,
)
from app.services.evidence_service import EvidenceService
from app.services.photo_storage import MAX_PHOTO_BYTES, PhotoStorage, PhotoUploadError, get_photo_storage


MAX_UPLOAD_BODY_BYTES = MAX_PHOTO_BYTES + 64 * 1024
PRIVATE_HEADERS = {"Cache-Control": "private, no-store"}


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
                    length = request.headers.get("content-length")
                    if length is not None:
                        try:
                            declared_length = int(length)
                        except ValueError as error:
                            raise HTTPException(400, "Geçersiz istek uzunluğu.") from error
                        if declared_length < 0:
                            raise HTTPException(400, "Geçersiz istek uzunluğu.")
                    else:
                        declared_length = 0
                    if declared_length > MAX_UPLOAD_BODY_BYTES:
                        raise HTTPException(413, "Fotoğraf isteği boyut sınırını aşıyor.")
                    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "multipart/form-data":
                        raise HTTPException(415, "Fotoğraf yüklemesi multipart/form-data olmalıdır.")

                    received = 0

                    async def receive():
                        nonlocal received
                        message = await request.receive()
                        received += len(message.get("body", b""))
                        if received > MAX_UPLOAD_BODY_BYTES:
                            raise HTTPException(413, "Fotoğraf isteği boyut sınırını aşıyor.")
                        return message

                    bounded = Request(request.scope, receive=receive)
                    async with bounded.form(max_files=1, max_fields=4, max_part_size=16 * 1024):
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


@router.get("/quote/{quote_id}")
def get_quote_evidence(quote_id: int, user_id: int = Depends(get_current_user_id),
                       session: Session = Depends(get_db)):
    try:
        contexts = EvidenceService.quote_evidence(session, user_id, quote_id)
        return {"quote_id": quote_id, "items": [{
            "order_item_id": item_id, "inspection_id": inspection_id,
            "photos": [serialize_photo(photo, media) for photo, media in photos],
            "stains": serialize_evidence_stains(session, stains),
            "damages": [serialize_record(row) for row in damages],
            "links": [serialize_record(row) for row in links],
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
        return {
            "photos": [serialize_photo(photo, media) for photo, media in photos],
            "stains": serialize_evidence_stains(session, stains),
            "damages": [serialize_record(row) for row in damages],
            "links": [serialize_record(row) for row in links],
        }
    except Exception as error:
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
        content = storage.read(media)
        return Response(content, media_type=media.mime_type, headers={
            "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'inline; filename="photo-{photo.id}"',
        })
    except Exception as error:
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

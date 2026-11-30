from contextlib import contextmanager
from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import ValidationError
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.auth.dependencies import require_role, security
from app.database import get_db
from app.routes.audit_request import AuditRequestId
from app.routes.private_uploads import PRIVATE_HEADERS, bounded_multipart
from app.schemas.vendor_document import DocumentPage, DocumentRead, DocumentReview, DocumentStatus, DocumentSubmission, DocumentType
from app.services.photo_storage import PhotoUploadError
from app.services.vendor_document_service import (
    document_media, get_document, list_documents, require_document_vendor, review_document, upload_document,
)
from app.services.vendor_document_storage import MAX_DOCUMENT_BYTES, VendorDocumentStorage, get_vendor_document_storage


MAX_UPLOAD_BODY_BYTES = MAX_DOCUMENT_BYTES + 64 * 1024
vendor_actor = require_role("vendor")
VendorActor = Annotated[dict, Depends(vendor_actor)]
AdminActor = Annotated[int, Depends(active_admin)]
Database = Annotated[Session, Depends(get_db)]
Storage = Annotated[VendorDocumentStorage, Depends(get_vendor_document_storage)]
PageLimit = Annotated[int, Query(ge=1, le=100)]
PageOffset = Annotated[int, Query(ge=0, le=2**31 - 1)]


class VendorDocumentRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()
        upload = "POST" in self.methods

        async def guarded(request: Request):
            try:
                if upload:
                    vendor_actor(await security(request))
                    async with bounded_multipart(request, limit=MAX_UPLOAD_BODY_BYTES, max_fields=3, label="Evrak") as bounded:
                        response = await handler(bounded)
                else:
                    response = await handler(request)
            except RequestValidationError as error:
                response = await request_validation_exception_handler(request, error)
            except HTTPException as error:
                error.headers = {**(error.headers or {}), **PRIVATE_HEADERS}
                raise
            response.headers.update(PRIVATE_HEADERS)
            return response

        return guarded


router = APIRouter(prefix="/api", tags=["Firma Evrakları"], route_class=VendorDocumentRoute)


@contextmanager
def document_errors():
    try:
        yield
    except PhotoUploadError as error:
        raise HTTPException(error.status_code, detail=str(error)) from error
    except (LookupError, FileNotFoundError) as error:
        raise HTTPException(404, detail=str(error)) from error
    except PermissionError as error:
        if error.errno is None:
            raise HTTPException(403, detail=str(error)) from error
        raise HTTPException(503, detail="Firma evrakı şu anda kullanılamıyor.") from error
    except IntegrityError as error:
        raise HTTPException(409, detail="Firma evrakı veritabanı kurallarıyla çakışıyor.") from error
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) in {"P0001", "40001", "40P01", "55P03"}:
            raise HTTPException(409, detail="Firma evrakı işlemi çakıştı.") from error
        raise HTTPException(503, detail="Firma evrakı şu anda kullanılamıyor.") from error
    except OSError as error:
        raise HTTPException(503, detail="Firma evrakı şu anda kullanılamıyor.") from error


@router.post(
    "/vendors/{vendor_id}/documents", status_code=201, response_model=DocumentRead,
    responses={200: {"model": DocumentRead, "description": "Bekleyen aynı yükleme"}},
)
def submit_vendor_document(
    vendor_id: int, response: Response, actor: VendorActor, session: Database, storage: Storage,
    file: Annotated[UploadFile, File()], document_type: Annotated[DocumentType, Form()],
    valid_from: Annotated[date | None, Form()] = None, valid_until: Annotated[date | None, Form()] = None,
):
    try:
        data = DocumentSubmission(document_type=document_type, valid_from=valid_from, valid_until=valid_until)
    except ValidationError as error:
        raise HTTPException(422, detail=jsonable_encoder(error.errors(include_context=False))) from error
    with document_errors():
        document, created = upload_document(
            session, actor["user_id"], vendor_id, data,
            file.file.read(MAX_DOCUMENT_BYTES + 1), file.content_type, file.filename or "", storage,
        )
    if not created:
        response.status_code = 200
    return document


@router.get("/vendors/{vendor_id}/documents", response_model=DocumentPage)
def list_vendor_documents(
    vendor_id: int, actor: VendorActor, session: Database, status: DocumentStatus | None = None,
    limit: PageLimit = 25, offset: PageOffset = 0,
):
    with document_errors():
        require_document_vendor(session, actor["user_id"], vendor_id)
        return list_documents(session, vendor_id=vendor_id, status=status, limit=limit, offset=offset)


def download_document(session: Session, storage: VendorDocumentStorage, document_id: int, vendor_id: int | None = None):
    document = get_document(session, document_id, vendor_id=vendor_id)
    media = document_media(session, document, storage)
    filename = quote(document.original_file_name, safe="")
    return Response(storage.read(media), media_type=document.mime_type, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{filename}",
        "X-Content-Type-Options": "nosniff",
    })


@router.get("/vendors/{vendor_id}/documents/{document_id}/content", response_class=Response)
def download_vendor_document(
    vendor_id: int, document_id: int, actor: VendorActor, session: Database, storage: Storage,
):
    with document_errors():
        require_document_vendor(session, actor["user_id"], vendor_id)
        return download_document(session, storage, document_id, vendor_id)


@router.get("/admin/vendor-documents", response_model=DocumentPage)
def list_admin_vendor_documents(
    admin_id: AdminActor, session: Database, vendor_id: Annotated[int | None, Query(gt=0)] = None,
    status: DocumentStatus | None = None, limit: PageLimit = 25, offset: PageOffset = 0,
):
    with document_errors():
        return list_documents(session, vendor_id=vendor_id, status=status, limit=limit, offset=offset)


@router.get("/admin/vendor-documents/{document_id}/content", response_class=Response)
def download_admin_vendor_document(document_id: int, admin_id: AdminActor, session: Database, storage: Storage):
    with document_errors():
        return download_document(session, storage, document_id)


@router.patch("/admin/vendor-documents/{document_id}/review", response_model=DocumentRead)
def review_admin_vendor_document(
    document_id: int, data: DocumentReview, admin_id: AdminActor, session: Database, request_id: AuditRequestId,
):
    with document_errors():
        try:
            return review_document(session, admin_id, document_id, data, request_id=request_id)
        except ValueError as error:
            raise HTTPException(409, detail=str(error)) from error

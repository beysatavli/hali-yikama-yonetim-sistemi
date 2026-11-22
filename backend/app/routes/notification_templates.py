from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.routes.audit_request import AuditRequestId
from app.routes.private_uploads import PRIVATE_HEADERS
from app.schemas.notification_template import (
    TemplateCreate, TemplatePage, TemplatePreview, TemplatePreviewRequest,
    TemplateQuery, TemplateRead, TemplateStatus, TemplateWrite,
)
from app.services.notification_template_service import (
    create_template, get_template, list_templates, preview_template, update_template,
)


router = APIRouter(prefix="/api/admin/notification-templates", tags=["Bildirim Şablonları"])
Db = Annotated[Session, Depends(get_db)]
Admin = Annotated[int, Depends(active_admin)]
TemplateId = Annotated[int, Path(gt=0, le=2**63 - 1)]


@contextmanager
def template_errors(session: Session, response: Response):
    response.headers.update(PRIVATE_HEADERS)
    try:
        yield
    except LookupError as error:
        raise HTTPException(404, detail=str(error), headers=PRIVATE_HEADERS) from error
    except IntegrityError as error:
        session.rollback()
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        detail = "Bildirim şablonu mevcut kayıtlarla çakışıyor."
        if constraint == "notification_templates_key_channel_locale_unique":
            detail = "Bu anahtar, kanal ve dil için bir bildirim şablonu zaten var."
        raise HTTPException(409, detail=detail, headers=PRIVATE_HEADERS) from error
    except DBAPIError as error:
        session.rollback()
        raise HTTPException(503, detail="Bildirim şablonları şu anda kullanılamıyor.", headers=PRIVATE_HEADERS) from error


@router.get("", response_model=TemplatePage)
def templates(query: Annotated[TemplateQuery, Query()], response: Response, session: Db, _: Admin):
    with template_errors(session, response):
        return list_templates(session, query)


@router.post("", response_model=TemplateRead, status_code=201)
def add_template(
    body: TemplateCreate, response: Response, session: Db, admin_id: Admin, request_id: AuditRequestId,
):
    with template_errors(session, response):
        return create_template(session, body, admin_id, request_id)


@router.get("/{template_id}", response_model=TemplateRead)
def template_detail(template_id: TemplateId, response: Response, session: Db, _: Admin):
    with template_errors(session, response):
        return get_template(session, template_id)


@router.put("/{template_id}", response_model=TemplateRead)
def replace_template(
    template_id: TemplateId, body: TemplateWrite, response: Response,
    session: Db, admin_id: Admin, request_id: AuditRequestId,
):
    with template_errors(session, response):
        return update_template(session, template_id, body.model_dump(), admin_id, request_id)


@router.patch("/{template_id}/status", response_model=TemplateRead)
def set_template_status(
    template_id: TemplateId, body: TemplateStatus, response: Response,
    session: Db, admin_id: Admin, request_id: AuditRequestId,
):
    with template_errors(session, response):
        return update_template(session, template_id, body.model_dump(), admin_id, request_id)


@router.post("/{template_id}/preview", response_model=TemplatePreview)
def render_template(
    template_id: TemplateId, body: TemplatePreviewRequest, response: Response, session: Db, _: Admin,
):
    with template_errors(session, response):
        row = get_template(session, template_id)
        try:
            return preview_template(row, body.variables)
        except ValueError as error:
            raise HTTPException(422, detail=str(error), headers=PRIVATE_HEADERS) from error

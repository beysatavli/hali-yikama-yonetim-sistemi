from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.auth.dependencies import require_role
from app.auth.vendor_resources import STAFF_MANAGERS, resource_vendor
from app.database import get_db
from app.routes.audit_request import AuditRequestId
from app.schemas.campaign import (
    AdminCampaignCreate, CampaignPreviewRead, CampaignPreviewRequest, CampaignRead, CampaignRedemptionRead,
    CampaignStatus, CampaignStatusUpdate, CampaignWrite, PublicCampaignRead,
)
from app.services import campaign_service


router = APIRouter(prefix="/api", tags=["Campaigns"])
Db = Annotated[Session, Depends(get_db)]
ResourceId = Annotated[int, Path(gt=0, le=2**63 - 1)]
Offset = Annotated[int, Query(ge=0, le=2**63 - 1)]
Limit = Annotated[int, Query(ge=1, le=100)]
VendorUser = Annotated[dict, Depends(require_role("vendor"))]
Customer = Annotated[dict, Depends(require_role("customer"))]
Admin = Annotated[int, Depends(active_admin)]


@contextmanager
def campaign_errors(session: Session):
    try:
        yield
    except LookupError as error:
        session.rollback()
        raise HTTPException(404, detail=str(error)) from error
    except PermissionError as error:
        session.rollback()
        raise HTTPException(403, detail=str(error)) from error
    except ValueError as error:
        session.rollback()
        raise HTTPException(409, detail=str(error)) from error
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(409, detail="Kampanya mevcut kayıtlarla çakışıyor.") from error


def vendor_actor(vendor_id: ResourceId, user: VendorUser, session: Db) -> int:
    with campaign_errors(session):
        resource_vendor(session, user["user_id"], vendor_id, STAFF_MANAGERS)
    return user["user_id"]


VendorActor = Annotated[int, Depends(vendor_actor)]


@router.get("/vendors/{vendor_id}/campaigns/active", response_model=list[PublicCampaignRead])
def active_campaigns(vendor_id: ResourceId, session: Db, offset: Offset = 0, limit: Limit = 25):
    with campaign_errors(session):
        return campaign_service.list_public_campaigns(session, vendor_id, offset=offset, limit=limit)


@router.get("/vendors/{vendor_id}/campaigns", response_model=list[CampaignRead])
def vendor_campaigns(vendor_id: ResourceId, _: VendorActor, session: Db, response: Response,
                     offset: Offset = 0, limit: Limit = 25):
    response.headers["Cache-Control"] = "private, no-store"
    return campaign_service.list_managed_campaigns(session, vendor_id, offset=offset, limit=limit)


@router.post("/vendors/{vendor_id}/campaigns", response_model=CampaignRead, status_code=201)
def create_vendor_campaign(vendor_id: ResourceId, body: CampaignWrite, actor: VendorActor, session: Db):
    with campaign_errors(session):
        return campaign_service.create_campaign(session, actor, vendor_id, body)


@router.put("/vendors/{vendor_id}/campaigns/{campaign_id}", response_model=CampaignRead)
def edit_vendor_campaign(vendor_id: ResourceId, campaign_id: ResourceId, body: CampaignWrite,
                         _: VendorActor, session: Db):
    with campaign_errors(session):
        return campaign_service.edit_campaign(session, campaign_id, vendor_id, body)


@router.patch("/vendors/{vendor_id}/campaigns/{campaign_id}/status", response_model=CampaignRead)
def update_vendor_campaign_status(vendor_id: ResourceId, campaign_id: ResourceId, body: CampaignStatusUpdate,
                                  _: VendorActor, session: Db):
    with campaign_errors(session):
        return campaign_service.change_campaign_status(session, campaign_id, vendor_id, body.status)


@router.get("/admin/campaigns", response_model=list[CampaignRead])
def admin_campaigns(
    _: Admin, session: Db, response: Response, offset: Offset = 0, limit: Limit = 25,
    q: Annotated[str | None, Query(max_length=100, pattern=r"^[^\x00]*$")] = None,
    status: CampaignStatus | None = None,
):
    response.headers["Cache-Control"] = "private, no-store"
    return campaign_service.list_managed_campaigns(
        session, None, offset=offset, limit=limit, q=q.strip() if q else None, status=status,
    )


@router.post("/admin/campaigns", response_model=CampaignRead, status_code=201)
def create_admin_campaign(body: AdminCampaignCreate, actor: Admin, session: Db, request_id: AuditRequestId):
    with campaign_errors(session):
        return campaign_service.create_campaign(
            session, actor, body.vendor_id, body, platform_admin=True, request_id=request_id,
        )


@router.put("/admin/campaigns/{campaign_id}", response_model=CampaignRead)
def edit_admin_campaign(
    campaign_id: ResourceId, body: CampaignWrite, admin_id: Admin, session: Db, request_id: AuditRequestId,
):
    with campaign_errors(session):
        return campaign_service.edit_campaign(session, campaign_id, None, body, admin_id=admin_id, request_id=request_id)


@router.patch("/admin/campaigns/{campaign_id}/status", response_model=CampaignRead)
def update_admin_campaign_status(
    campaign_id: ResourceId, body: CampaignStatusUpdate, admin_id: Admin, session: Db, request_id: AuditRequestId,
):
    with campaign_errors(session):
        return campaign_service.change_campaign_status(
            session, campaign_id, None, body.status, admin_id=admin_id, request_id=request_id,
        )


@router.post("/orders/{order_id}/campaign-preview", response_model=CampaignPreviewRead)
def order_campaign_preview(order_id: ResourceId, body: CampaignPreviewRequest, user: Customer,
                           session: Db, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    with campaign_errors(session):
        return campaign_service.preview_campaign(session, order_id, user["user_id"], body)


@router.get("/orders/{order_id}/campaign-redemption", response_model=CampaignRedemptionRead | None)
def order_campaign_redemption(order_id: ResourceId, user: Customer, session: Db, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    with campaign_errors(session):
        return campaign_service.get_redemption(session, order_id, user["user_id"])

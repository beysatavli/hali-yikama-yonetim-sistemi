from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.models.vendor import Vendor
from app.routes.audit_request import AuditRequestId
from app.routes.private_uploads import PRIVATE_HEADERS
from app.schemas.customer_feedback import FeedbackPage
from app.schemas.finance import CommissionRead, PayoutRead, PayoutStatus, VendorCommissionRateRead, VendorCommissionWrite
from app.services.admin_audit_service import record_admin_action
from app.services.finance_service import list_commissions, list_payouts


router = APIRouter(prefix="/api/admin/finance", tags=["Admin Finance"], dependencies=[Depends(active_admin)])
Db = Annotated[Session, Depends(get_db)]
AdminId = Annotated[int, Depends(active_admin)]
VendorId = Annotated[int | None, Query(gt=0, le=2**63 - 1)]
Offset = Annotated[int, Query(ge=0, le=2**63 - 1)]
Limit = Annotated[int, Query(ge=1, le=100)]


@router.patch("/vendors/{vendor_id}/commission-rate", response_model=VendorCommissionRateRead)
def patch_commission_rate(
    vendor_id: Annotated[int, Path(gt=0, le=2**63 - 1)], data: VendorCommissionWrite,
    response: Response, db: Db, admin: AdminId, request_id: AuditRequestId,
):
    vendor = db.get(Vendor, vendor_id, with_for_update=True)
    if vendor is None or vendor.deleted_at is not None:
        raise HTTPException(404, detail="Firma bulunamadı.", headers=PRIVATE_HEADERS)
    previous = vendor.commission_rate
    if previous != data.commission_rate:
        vendor.commission_rate = data.commission_rate
        record_admin_action(
            db, actor_id=admin, action_type="vendor_commission_rate_updated", resource_type="vendor",
            resource_id=vendor_id, summary="Firma komisyon oranı güncellendi.", request_id=request_id,
            details={"old_rate": str(previous), "new_rate": str(data.commission_rate)},
        )
        db.commit()
    response.headers.update(PRIVATE_HEADERS)
    return VendorCommissionRateRead(vendor_id=vendor_id, commission_rate=data.commission_rate)


@router.get("/commissions", response_model=FeedbackPage[CommissionRead])
def commissions(response: Response, db: Db, vendor_id: VendorId = None, offset: Offset = 0, limit: Limit = 25):
    response.headers["Cache-Control"] = "no-store"
    return list_commissions(db, vendor_id=vendor_id, offset=offset, limit=limit)


@router.get("/payouts", response_model=FeedbackPage[PayoutRead])
def payouts(response: Response, db: Db, vendor_id: VendorId = None, status: PayoutStatus | None = None,
            offset: Offset = 0, limit: Limit = 25):
    response.headers["Cache-Control"] = "no-store"
    return list_payouts(db, vendor_id=vendor_id, status=status, offset=offset, limit=limit)

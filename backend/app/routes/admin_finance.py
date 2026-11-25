from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.schemas.customer_feedback import FeedbackPage
from app.schemas.finance import CommissionRead, PayoutRead, PayoutStatus
from app.services.finance_service import list_commissions, list_payouts


router = APIRouter(prefix="/api/admin/finance", tags=["Admin Finance"], dependencies=[Depends(active_admin)])
Db = Annotated[Session, Depends(get_db)]
VendorId = Annotated[int | None, Query(gt=0, le=2**63 - 1)]
Offset = Annotated[int, Query(ge=0, le=2**63 - 1)]
Limit = Annotated[int, Query(ge=1, le=100)]


@router.get("/commissions", response_model=FeedbackPage[CommissionRead])
def commissions(response: Response, db: Db, vendor_id: VendorId = None, offset: Offset = 0, limit: Limit = 25):
    response.headers["Cache-Control"] = "no-store"
    return list_commissions(db, vendor_id=vendor_id, offset=offset, limit=limit)


@router.get("/payouts", response_model=FeedbackPage[PayoutRead])
def payouts(response: Response, db: Db, vendor_id: VendorId = None, status: PayoutStatus | None = None,
            offset: Offset = 0, limit: Limit = 25):
    response.headers["Cache-Control"] = "no-store"
    return list_payouts(db, vendor_id=vendor_id, status=status, offset=offset, limit=limit)

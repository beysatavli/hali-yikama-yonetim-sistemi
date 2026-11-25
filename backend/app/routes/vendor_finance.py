from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.auth.vendor_access import require_vendor_role
from app.auth.vendor_resources import STAFF_MANAGERS
from app.database import get_db
from app.routes.vendor_resource_errors import vendor_resource_errors
from app.schemas.admin_payment import AdminPaymentPage, AdminPaymentStatus
from app.schemas.admin_refund import AdminRefundPage, AdminRefundStatus
from app.schemas.customer_feedback import FeedbackPage
from app.schemas.finance import CommissionRead, PayoutRead, PayoutStatus
from app.schemas.vendor_report import VendorReport, VendorReportQuery
from app.services.admin_payment_service import list_payments
from app.services.admin_refund_service import list_refunds
from app.services.finance_service import list_commissions, list_payouts
from app.services.report_calendar import REPORT_TIMEZONE
from app.services.vendor_report_service import get_vendor_report


router = APIRouter(prefix="/api/vendors/{vendor_id}/finance", tags=["Vendor Finance"])
Db = Annotated[Session, Depends(get_db)]
VendorUser = Annotated[dict, Depends(require_role("vendor_staff"))]
Search = Annotated[str | None, Query(max_length=100, pattern=r"^[^\x00]*$")]
Offset = Annotated[int, Query(ge=0, le=2**63 - 1)]
Limit = Annotated[int, Query(ge=1, le=100)]


def finance_vendor(vendor_id: Annotated[int, Path(gt=0, le=2**63 - 1)], response: Response, db: Db, user: VendorUser) -> int:
    with vendor_resource_errors(db):
        require_vendor_role(db, user["user_id"], vendor_id, STAFF_MANAGERS)
    response.headers["Cache-Control"] = "private, no-store"
    return vendor_id


FinanceVendor = Annotated[int, Depends(finance_vendor)]


@router.get("/payments", response_model=AdminPaymentPage)
def payments(db: Db, vendor: FinanceVendor, q: Search = None, status: AdminPaymentStatus | None = None,
             offset: Offset = 0, limit: Limit = 25):
    return list_payments(db, vendor_id=vendor, q=q.strip() if q else None, status=status, offset=offset, limit=limit)


@router.get("/refunds", response_model=AdminRefundPage)
def refunds(db: Db, vendor: FinanceVendor, q: Search = None, status: AdminRefundStatus | None = None,
            offset: Offset = 0, limit: Limit = 25):
    return list_refunds(db, vendor_id=vendor, q=q.strip() if q else None, status=status, offset=offset, limit=limit)


@router.get("/commissions", response_model=FeedbackPage[CommissionRead])
def commissions(db: Db, vendor: FinanceVendor, offset: Offset = 0, limit: Limit = 25):
    return list_commissions(db, vendor_id=vendor, offset=offset, limit=limit)


@router.get("/payouts", response_model=FeedbackPage[PayoutRead])
def payouts(db: Db, vendor: FinanceVendor, status: PayoutStatus | None = None, offset: Offset = 0, limit: Limit = 25):
    return list_payouts(db, vendor_id=vendor, status=status, offset=offset, limit=limit)


@router.get("/report", response_model=VendorReport)
def report(db: Db, vendor: FinanceVendor, query: Annotated[VendorReportQuery, Query()]):
    return get_vendor_report(db, vendor_id=vendor, today=datetime.now(REPORT_TIMEZONE).date(), query=query)

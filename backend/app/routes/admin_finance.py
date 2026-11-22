from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.schemas.customer_feedback import FeedbackPage


router = APIRouter(prefix="/api/admin/finance", tags=["Admin Finance"], dependencies=[Depends(active_admin)])
Db = Annotated[Session, Depends(get_db)]
VendorId = Annotated[int | None, Query(gt=0, le=2**63 - 1)]
Offset = Annotated[int, Query(ge=0, le=2**63 - 1)]
Limit = Annotated[int, Query(ge=1, le=100)]
PayoutStatus = Literal["pending", "processing", "succeeded", "failed", "cancelled"]


class CommissionRead(BaseModel):
    id: int
    payment_id: int
    order_id: int
    vendor_id: int
    vendor_name: str
    gross_amount: Decimal
    commission_rate: Decimal
    commission_amount: Decimal
    vendor_net_amount: Decimal
    currency: str
    created_at: datetime


class PayoutRead(BaseModel):
    id: int
    vendor_id: int
    vendor_name: str
    amount: Decimal
    currency: str
    status: PayoutStatus
    provider: str
    requested_at: datetime
    paid_at: datetime | None


COMMISSIONS = text("""
    SELECT c.id, c.payment_id, c.order_id, c.vendor_id, v.company_name AS vendor_name,
           c.gross_amount, c.commission_rate, c.commission_amount, c.vendor_net_amount,
           c.currency, c.created_at
    FROM vendor_commissions AS c
    JOIN vendors AS v ON v.id = c.vendor_id
    JOIN payments AS p ON p.id = c.payment_id
    WHERE (CAST(:vendor_id AS bigint) IS NULL OR c.vendor_id = :vendor_id)
      AND p.status = 'succeeded' AND p.verified_at IS NOT NULL
      AND EXISTS (
          SELECT 1 FROM payment_events AS e
          WHERE e.payment_id = p.id AND e.provider = p.provider
            AND e.event_type = 'succeeded' AND e.status = 'processed' AND e.signature_verified
      )
    ORDER BY c.created_at DESC, c.id DESC
    LIMIT :max_rows OFFSET :offset
""")
PAYOUTS = text("""
    SELECT p.id, p.vendor_id, v.company_name AS vendor_name, p.amount, p.currency,
           p.status, p.provider, p.requested_at, p.paid_at
    FROM vendor_payouts AS p
    JOIN vendors AS v ON v.id = p.vendor_id
    WHERE (CAST(:vendor_id AS bigint) IS NULL OR p.vendor_id = :vendor_id)
      AND (CAST(:status AS varchar) IS NULL OR p.status = :status)
    ORDER BY p.created_at DESC, p.id DESC
    LIMIT :max_rows OFFSET :offset
""")


@router.get("/commissions", response_model=FeedbackPage[CommissionRead])
def list_commissions(response: Response, db: Db, vendor_id: VendorId = None, offset: Offset = 0, limit: Limit = 25):
    response.headers["Cache-Control"] = "no-store"
    rows = db.execute(COMMISSIONS, {"vendor_id": vendor_id, "max_rows": limit + 1, "offset": offset}).mappings().all()
    return {"items": rows[:limit], "has_more": len(rows) > limit}


@router.get("/payouts", response_model=FeedbackPage[PayoutRead])
def list_payouts(response: Response, db: Db, vendor_id: VendorId = None, status: PayoutStatus | None = None,
                 offset: Offset = 0, limit: Limit = 25):
    response.headers["Cache-Control"] = "no-store"
    rows = db.execute(PAYOUTS, {
        "vendor_id": vendor_id, "status": status, "max_rows": limit + 1, "offset": offset,
    }).mappings().all()
    return {"items": rows[:limit], "has_more": len(rows) > limit}

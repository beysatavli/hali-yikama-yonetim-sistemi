from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.auth.dependencies import require_role
from app.database import get_db
from app.models.payment import Payment, Refund
from app.routes.appointment_errors import appointment_errors
from app.schemas.status_history import StatusHistoryPage
from app.services.order_policy_service import customer_order
from app.services.status_history_service import (
    order_status_history, payment_status_history, payout_status_history, refund_status_history,
    status_history_page, vendor_payouts,
)


router = APIRouter(tags=["Status history"])
Db = Annotated[Session, Depends(get_db)]
ResourceId = Annotated[int, Path(gt=0, le=2**63 - 1)]
Offset = Annotated[int, Query(ge=0, le=2**63 - 1)]
Limit = Annotated[int, Query(ge=1, le=100)]
admin_only = [Depends(active_admin)]


@router.get("/api/orders/{order_id}/history", response_model=StatusHistoryPage)
def customer_order_history(
    order_id: ResourceId, response: Response, session: Db,
    user: Annotated[dict, Depends(require_role("customer"))], offset: Offset = 0, limit: Limit = 25,
):
    with appointment_errors(session):
        customer_order(session, order_id, user["user_id"])
        response.headers["Cache-Control"] = "no-store"
        return status_history_page(session, order_id, order_status_history.c.order_id, offset=offset, limit=limit)


@router.get("/api/admin/payments/{payment_id}/history", response_model=StatusHistoryPage, dependencies=admin_only)
def payment_history(payment_id: ResourceId, response: Response, session: Db, offset: Offset = 0, limit: Limit = 25):
    if session.scalar(select(Payment.id).where(Payment.id == payment_id)) is None:
        raise HTTPException(404, detail="Ödeme kaydı bulunamadı.")
    response.headers["Cache-Control"] = "no-store"
    return status_history_page(session, payment_id, payment_status_history.c.payment_id, offset=offset, limit=limit)


@router.get("/api/admin/refunds/{refund_id}/history", response_model=StatusHistoryPage, dependencies=admin_only)
def refund_history(refund_id: ResourceId, response: Response, session: Db, offset: Offset = 0, limit: Limit = 25):
    if session.scalar(select(Refund.id).where(Refund.id == refund_id)) is None:
        raise HTTPException(404, detail="İade kaydı bulunamadı.")
    response.headers["Cache-Control"] = "no-store"
    return status_history_page(session, refund_id, refund_status_history.c.refund_id, offset=offset, limit=limit)


@router.get("/api/admin/finance/payouts/{payout_id}/history", response_model=StatusHistoryPage, dependencies=admin_only)
def payout_history(payout_id: ResourceId, response: Response, session: Db, offset: Offset = 0, limit: Limit = 25):
    if session.scalar(select(vendor_payouts.c.id).where(vendor_payouts.c.id == payout_id)) is None:
        raise HTTPException(404, detail="Hakediş kaydı bulunamadı.")
    response.headers["Cache-Control"] = "no-store"
    return status_history_page(session, payout_id, payout_status_history.c.payout_id, offset=offset, limit=limit)

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.demo_environment import is_demo_database
from app.routes.audit_request import AuditRequestId
from app.routes.financial_errors import financial_errors
from app.schemas.admin_refund import AdminRefundDetail, AdminRefundPage, AdminRefundRequest, AdminRefundStatus, DemoRefundResult
from app.services.admin_refund_service import (
    cancel_pending_refund, get_admin_refund, list_refunds, request_refund, settle_demo_refund,
)


router = APIRouter(prefix="/api/admin/refunds", tags=["Admin Refunds"], dependencies=[Depends(active_admin)])
RefundId = Annotated[int, Path(gt=0, le=2**63 - 1)]


@router.get("", response_model=AdminRefundPage)
def refunds(
    response: Response,
    session: Annotated[Session, Depends(get_db)],
    q: Annotated[str | None, Query(max_length=100, pattern=r"^[^\x00]*$")] = None,
    status: AdminRefundStatus | None = None,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
):
    response.headers["Cache-Control"] = "no-store"
    return list_refunds(session, q=q.strip() if q else None, status=status, offset=offset, limit=limit)


@router.get("/{refund_id}", response_model=AdminRefundDetail)
def refund_detail(
    response: Response,
    session: Annotated[Session, Depends(get_db)],
    refund_id: RefundId,
):
    refund = get_admin_refund(session, refund_id)
    if refund is None:
        raise HTTPException(404, detail="İade kaydı bulunamadı.", headers={"Cache-Control": "no-store"})
    response.headers["Cache-Control"] = "no-store"
    return refund


@router.post("", response_model=AdminRefundDetail, status_code=201, responses={200: {"model": AdminRefundDetail}})
def create_refund(
    body: AdminRefundRequest, response: Response, request_id: AuditRequestId,
    admin_id: Annotated[int, Depends(active_admin)], session: Annotated[Session, Depends(get_db)],
):
    with financial_errors(session):
        refund, created = request_refund(session, admin_id, body, request_id=request_id)
        detail = get_admin_refund(session, refund.id)
        session.commit()
    response.headers["Cache-Control"] = "no-store"
    response.status_code = 201 if created else 200
    return detail


@router.post("/{refund_id}/demo-result", response_model=AdminRefundDetail)
def process_demo_refund(
    refund_id: RefundId, body: DemoRefundResult, response: Response, request_id: AuditRequestId,
    admin_id: Annotated[int, Depends(active_admin)], session: Annotated[Session, Depends(get_db)],
):
    if not is_demo_database(session.get_bind().url):
        raise HTTPException(404, detail="Demo iade bu ortamda kullanılamıyor.")
    with financial_errors(session):
        refund = settle_demo_refund(session, admin_id, refund_id, body.outcome, request_id=request_id)
        detail = get_admin_refund(session, refund.id)
        session.commit()
    response.headers["Cache-Control"] = "no-store"
    return detail


@router.patch("/{refund_id}/cancel", response_model=AdminRefundDetail)
def cancel_refund(
    refund_id: RefundId, response: Response, request_id: AuditRequestId,
    admin_id: Annotated[int, Depends(active_admin)], session: Annotated[Session, Depends(get_db)],
):
    with financial_errors(session):
        refund = cancel_pending_refund(session, admin_id, refund_id, request_id=request_id)
        detail = get_admin_refund(session, refund.id)
        session.commit()
    response.headers["Cache-Control"] = "no-store"
    return detail

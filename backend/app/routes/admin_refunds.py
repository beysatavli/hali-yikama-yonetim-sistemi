from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.schemas.admin_refund import AdminRefundDetail, AdminRefundPage, AdminRefundStatus
from app.services.admin_refund_service import get_admin_refund, list_admin_refunds


router = APIRouter(prefix="/api/admin/refunds", tags=["Admin Refunds"], dependencies=[Depends(active_admin)])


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
    return list_admin_refunds(session, q=q.strip() if q else None, status=status, offset=offset, limit=limit)


@router.get("/{refund_id}", response_model=AdminRefundDetail)
def refund_detail(
    response: Response,
    session: Annotated[Session, Depends(get_db)],
    refund_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
):
    refund = get_admin_refund(session, refund_id)
    if refund is None:
        raise HTTPException(404, detail="İade kaydı bulunamadı.", headers={"Cache-Control": "no-store"})
    response.headers["Cache-Control"] = "no-store"
    return refund

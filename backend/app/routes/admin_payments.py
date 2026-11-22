from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.schemas.admin_payment import AdminPaymentPage, AdminPaymentStatus
from app.services.admin_payment_service import list_admin_payments


router = APIRouter(prefix="/api/admin/payments", tags=["Admin Payments"], dependencies=[Depends(active_admin)])


@router.get("", response_model=AdminPaymentPage)
def payments(
    response: Response,
    session: Annotated[Session, Depends(get_db)],
    q: Annotated[str | None, Query(max_length=100, pattern=r"^[^\x00]*$")] = None,
    status: AdminPaymentStatus | None = None,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
):
    response.headers["Cache-Control"] = "no-store"
    return list_admin_payments(session, q=q.strip() if q else None, status=status, offset=offset, limit=limit)

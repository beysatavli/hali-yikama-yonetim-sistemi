from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.enums.order_status import OrderStatus
from app.repositories.search import MAX_ORDER_ID
from app.schemas.admin_order import AdminOrderDetail, AdminOrderPage
from app.services.admin_order_service import get_admin_order, list_admin_orders


router = APIRouter(prefix="/api/admin/orders", tags=["Admin Orders"], dependencies=[Depends(active_admin)])


@router.get("", response_model=AdminOrderPage)
def orders(
    response: Response,
    session: Annotated[Session, Depends(get_db)],
    q: Annotated[str | None, Query(max_length=100, pattern=r"^[^\x00]*$")] = None,
    status: OrderStatus | None = None,
    offset: Annotated[int, Query(ge=0, le=MAX_ORDER_ID)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
):
    response.headers["Cache-Control"] = "no-store"
    return list_admin_orders(session, q=q.strip() if q else None, status=status, offset=offset, limit=limit)


@router.get("/{order_id}", response_model=AdminOrderDetail)
def order_detail(
    response: Response,
    session: Annotated[Session, Depends(get_db)],
    order_id: Annotated[int, Path(gt=0, le=MAX_ORDER_ID)],
):
    order = get_admin_order(session, order_id)
    if order is None:
        raise HTTPException(404, detail="Sipariş bulunamadı.", headers={"Cache-Control": "no-store"})
    response.headers["Cache-Control"] = "no-store"
    return order

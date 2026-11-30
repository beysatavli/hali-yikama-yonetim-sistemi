from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.enums.order_status import OrderStatus
from app.models.order import Order
from app.repositories.search import MAX_ORDER_ID
from app.routes.appointment_errors import appointment_errors
from app.routes.audit_request import AuditRequestId
from app.routes.evidence import photo_content_response, translate_error
from app.routes.private_uploads import PRIVATE_HEADERS
from app.schemas.admin_order import AdminOrderCancellation, AdminOrderDetail, AdminOrderPage, AdminTimelinePage
from app.services.admin_order_service import get_admin_order, list_admin_orders
from app.services.admin_timeline_service import get_admin_order_photo, get_admin_timeline
from app.services.order_service import OrderService
from app.services.photo_storage import PhotoStorage, get_photo_storage


router = APIRouter(prefix="/api/admin/orders", tags=["Admin Orders"], dependencies=[Depends(active_admin)])
ResourceId = Annotated[int, Path(gt=0, le=MAX_ORDER_ID)]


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
    order_id: ResourceId,
):
    order = get_admin_order(session, order_id)
    if order is None:
        raise HTTPException(404, detail="Sipariş bulunamadı.", headers={"Cache-Control": "no-store"})
    response.headers["Cache-Control"] = "no-store"
    return order


@router.patch("/{order_id}/cancel", response_model=AdminOrderDetail)
def cancel_order(
    order_id: ResourceId, body: AdminOrderCancellation, response: Response, request_id: AuditRequestId,
    admin_id: Annotated[int, Depends(active_admin)], session: Annotated[Session, Depends(get_db)],
):
    with appointment_errors(session):
        OrderService.cancel_admin_order(session, admin_id, order_id, body.reason, request_id=request_id)
        detail = get_admin_order(session, order_id)
    response.headers["Cache-Control"] = "no-store"
    return detail


@router.get("/{order_id}/timeline", response_model=AdminTimelinePage)
def order_timeline(
    order_id: ResourceId, response: Response,
    session: Annotated[Session, Depends(get_db)],
    offset: Annotated[int, Query(ge=0, le=MAX_ORDER_ID)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
):
    if session.scalar(select(Order.id).where(Order.id == order_id)) is None:
        raise HTTPException(404, detail="Sipariş bulunamadı.")
    response.headers["Cache-Control"] = "no-store"
    return get_admin_timeline(session, order_id, offset=offset, limit=limit)


@router.get("/{order_id}/photos/{photo_id}/content")
def order_photo_content(
    order_id: ResourceId, photo_id: ResourceId,
    session: Annotated[Session, Depends(get_db)], storage: Annotated[PhotoStorage, Depends(get_photo_storage)],
):
    result = get_admin_order_photo(session, order_id, photo_id)
    if result is None:
        raise HTTPException(404, detail="Fotoğraf bulunamadı.", headers=PRIVATE_HEADERS)
    try:
        return photo_content_response(result[0], result[1], storage)
    except Exception as error:
        response_error = translate_error(error)
        response_error.headers = PRIVATE_HEADERS
        raise response_error from error

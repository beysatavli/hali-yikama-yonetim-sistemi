from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.database import get_db
from app.enums.order_status import OrderStatus
from app.models.vendor import Vendor
from app.repositories.order_repository import OrderRepository
from app.schemas.order import OrderCreate
from app.services.order_service import OrderService


router = APIRouter(prefix="/api/orders", tags=["Orders"])


def serialize_order(order):
    return {
        "id": order.id,
        "order_number": order.order_number,
        "customer_id": order.customer_id,
        "vendor_id": order.vendor_id,
        "status": order.status,
        "estimated_total": (
            float(order.estimated_total)
            if order.estimated_total is not None
            else None
        ),
        "final_total": (
            float(order.final_total)
            if order.final_total is not None
            else None
        ),
        "pickup_address": order.pickup_address,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
    }


def get_owned_order(session: Session, order_id: int, customer_id: int):
    order = OrderRepository.get_by_id(session, order_id)

    if order is None or order.customer_id != customer_id:
        raise HTTPException(status_code=404, detail="Sipariş bulunamadı.")

    return order


def get_vendor_id_for_user(session: Session, user_id: int) -> int:
    vendor = (
        session.query(Vendor)
        .filter(Vendor.user_id == user_id)
        .first()
    )

    if vendor is None or not vendor.is_active:
        raise HTTPException(status_code=403, detail="Aktif firma hesabı bulunamadı.")

    return vendor.id


@router.post("/", status_code=201)
def create_order(
    order_data: OrderCreate,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    try:
        order = OrderService.create_order(
            session,
            user["user_id"],
            order_data.model_dump(),
        )
        return serialize_order(order)
    except ValueError as error:
        session.rollback()
        message = str(error)

        if message == "Müşteri bulunamadı.":
            status_code = 404
        elif message == "Bu kullanıcı müşteri rolüne sahip değil.":
            status_code = 403
        elif message == "Firma bulunamadı veya aktif değil.":
            status_code = 404
        else:
            status_code = 422

        raise HTTPException(status_code=status_code, detail=message)
    except Exception:
        session.rollback()
        raise HTTPException(
            status_code=500,
            detail="Sipariş oluşturulurken bir hata oluştu.",
        )


@router.get("/{order_id}")
def get_order(
    order_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    order = get_owned_order(session, order_id, user["user_id"])
    return serialize_order(order)


@router.get("/customer/{customer_id}")
def get_customer_orders(
    customer_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    if customer_id != user["user_id"]:
        raise HTTPException(status_code=404, detail="Siparişler bulunamadı.")

    orders = OrderService.get_customer_orders(session, customer_id)
    return [serialize_order(order) for order in orders]


@router.get("/vendor/{vendor_id}")
def get_vendor_orders(
    vendor_id: int,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    owned_vendor_id = get_vendor_id_for_user(session, user["user_id"])

    if vendor_id != owned_vendor_id:
        raise HTTPException(status_code=404, detail="Siparişler bulunamadı.")

    orders = OrderService.get_vendor_orders(session, owned_vendor_id)
    return [serialize_order(order) for order in orders]


@router.patch("/{order_id}/status")
def update_order_status(
    order_id: int,
    new_status: OrderStatus,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    vendor_id = get_vendor_id_for_user(session, user["user_id"])
    order = OrderRepository.get_by_id(session, order_id)

    if order is None or order.vendor_id != vendor_id:
        raise HTTPException(status_code=404, detail="Sipariş bulunamadı.")

    try:
        updated_order = OrderService.update_order_status(
            session,
            order_id,
            new_status,
        )
        return serialize_order(updated_order)
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        )


@router.post("/{order_id}/approve-price")
def approve_order_price(
    order_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    get_owned_order(session, order_id, user["user_id"])

    try:
        order = OrderService.approve_order_price(session, order_id)
        return serialize_order(order)
    except ValueError as error:
        raise HTTPException(
            status_code=404 if str(error) == "Sipariş bulunamadı." else 422,
            detail=str(error),
        )
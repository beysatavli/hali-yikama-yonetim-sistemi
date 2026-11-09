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
        "customer_note": order.customer_note,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
        "addresses": [
            {
                "id": address.id,
                "address_type": address.address_type,
                "recipient_name": address.recipient_name,
                "recipient_phone": address.recipient_phone,
                "city_name": address.city_name,
                "district_name": address.district_name,
                "neighborhood": address.neighborhood,
                "address_line": address.address_line,
                "postal_code": address.postal_code,
                "directions": address.directions,
                "latitude": float(address.latitude) if address.latitude is not None else None,
                "longitude": float(address.longitude) if address.longitude is not None else None,
            }
            for address in order.addresses
        ],
        "items": [
            {
                "id": item.id,
                "tracking_code": str(item.tracking_code),
                "carpet_id": item.carpet_id,
                "declared_name": item.declared_name,
                "declared_carpet_type_id": item.declared_carpet_type_id,
                "declared_color": item.declared_color,
                "declared_length_m": float(item.declared_length_m) if item.declared_length_m is not None else None,
                "declared_width_m": float(item.declared_width_m) if item.declared_width_m is not None else None,
                "declared_sqm": float(item.declared_sqm) if item.declared_sqm is not None else None,
                "declared_has_stains": item.declared_has_stains,
                "declared_condition_description": item.declared_condition_description,
                "customer_note": item.customer_note,
            }
            for item in order.items
        ],
    }


def get_owned_order(session: Session, order_id: int, customer_id: int):
    order = OrderRepository.get_by_id(session, order_id)
    if order is None or order.customer_id != customer_id:
        raise HTTPException(status_code=404, detail="Sipariş bulunamadı.")
    return order


def get_vendor_id_for_user(session: Session, user_id: int) -> int:
    vendor = (
        session.query(Vendor)
        .filter(
            Vendor.owner_user_id == user_id,
            Vendor.status == "approved",
            Vendor.deleted_at.is_(None),
        )
        .first()
    )
    if vendor is None:
        raise HTTPException(status_code=403, detail="Onaylı firma hesabı bulunamadı.")
    return vendor.id


@router.post("/", status_code=201)
def create_order(
    order_data: OrderCreate,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    try:
        order = OrderService.create_order(session, user["user_id"], order_data.model_dump())
        return serialize_order(order)
    except ValueError as error:
        session.rollback()
        message = str(error)
        if message.startswith("Müşteri bulunamadı") or message == "Firma bulunamadı veya onaylı değil.":
            status_code = 404
        elif message == "Bu kullanıcı müşteri rolüne sahip değil.":
            status_code = 403
        else:
            status_code = 422
        raise HTTPException(status_code=status_code, detail=message)
    except Exception:
        session.rollback()
        raise HTTPException(status_code=500, detail="Sipariş oluşturulurken bir hata oluştu.")


@router.get("/customer/{customer_id}")
def get_customer_orders(
    customer_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    if customer_id != user["user_id"]:
        raise HTTPException(status_code=404, detail="Siparişler bulunamadı.")
    return [serialize_order(order) for order in OrderService.get_customer_orders(session, customer_id)]


@router.get("/vendor/{vendor_id}")
def get_vendor_orders(
    vendor_id: int,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    owned_vendor_id = get_vendor_id_for_user(session, user["user_id"])
    if vendor_id != owned_vendor_id:
        raise HTTPException(status_code=404, detail="Siparişler bulunamadı.")
    return [serialize_order(order) for order in OrderService.get_vendor_orders(session, owned_vendor_id)]


@router.get("/{order_id}")
def get_order(
    order_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    return serialize_order(get_owned_order(session, order_id, user["user_id"]))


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
        return serialize_order(OrderService.update_order_status(session, order_id, new_status))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))

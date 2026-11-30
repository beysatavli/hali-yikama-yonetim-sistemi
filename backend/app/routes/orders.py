from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.auth.ownership import get_active_vendor_id_for_user
from app.database import get_db
from app.demo_environment import is_demo_database
from app.enums.order_operations import OPERATION_ROLES_BY_STATUS
from app.enums.order_status import OrderStatus
from app.repositories.order_repository import OrderRepository
from app.routes.appointment_errors import appointment_errors
from app.routes.financial_errors import financial_errors
from app.schemas.order import OperationQueueRead, OrderCreate
from app.schemas.payment import CustomerPaymentStatus, DemoPaymentRequest
from app.services.demo_payment_service import settle_demo_payment
from app.services.order_operations_service import list_operation_queue
from app.services.order_service import OrderService
from app.services.payment_service import PaymentService
from app.services.subscription_usage_service import SubscriptionLimitReached
from app.services.system_parameter_service import OrderEstimateRequired, OrderIntakePaused


router = APIRouter(prefix="/api/orders", tags=["Orders"])
ORDER_VIEW_ROLES = {"vendor_owner", "vendor_manager", "operations_staff", "quality_control"}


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
                "stain_treatment_requested": item.stain_treatment_requested,
                "declared_condition_description": item.declared_condition_description,
                "customer_note": item.customer_note,
                "requested_extra_services": [
                    {"id": request.id, "extra_service_id": request.extra_service_id, "customer_note": request.customer_note}
                    for request in item.extra_service_requests
                ],
            }
            for item in order.items
        ],
    }


def get_owned_order(session: Session, order_id: int, customer_id: int):
    order = OrderRepository.get_by_id(session, order_id)
    if order is None or order.customer_id != customer_id:
        raise HTTPException(status_code=404, detail="Sipariş bulunamadı.")
    return order


@router.post("/", status_code=201)
def create_order(
    order_data: OrderCreate,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    try:
        order = OrderService.create_order(session, user["user_id"], order_data.model_dump())
        return serialize_order(order)
    except OrderIntakePaused as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except (OrderEstimateRequired, SubscriptionLimitReached) as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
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
    user: dict = Depends(require_role("vendor_staff")),
    session: Session = Depends(get_db),
):
    try:
        active_vendor_id = get_active_vendor_id_for_user(
            session,
            user["user_id"],
            vendor_id=vendor_id,
            allowed_roles=ORDER_VIEW_ROLES,
        )
    except HTTPException as error:
        raise HTTPException(status_code=404, detail="Siparişler bulunamadı.") from error
    return [serialize_order(order) for order in OrderService.get_vendor_orders(session, active_vendor_id)]


@router.get("/vendor/{vendor_id}/operations", response_model=OperationQueueRead)
def get_vendor_operations(
    response: Response,
    vendor_id: int = Path(gt=0, le=2**63 - 1),
    status: OrderStatus | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    user: dict = Depends(require_role("vendor_staff")),
    session: Session = Depends(get_db),
):
    try:
        queue = list_operation_queue(session, user["user_id"], vendor_id, status=status, offset=offset, limit=limit)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    response.headers["Cache-Control"] = "no-store"
    return queue


@router.get("/vendor/{vendor_id}/{order_id}")
def get_vendor_order(
    response: Response,
    vendor_id: int = Path(gt=0, le=2**63 - 1),
    order_id: int = Path(gt=0, le=2**63 - 1),
    user: dict = Depends(require_role("vendor_staff")),
    session: Session = Depends(get_db),
):
    try:
        active_vendor_id = get_active_vendor_id_for_user(
            session, user["user_id"], vendor_id=vendor_id, allowed_roles=ORDER_VIEW_ROLES,
        )
    except HTTPException as error:
        raise HTTPException(status_code=404, detail="Sipariş bulunamadı.") from error
    order = OrderRepository.get_by_id(session, order_id, vendor_id=active_vendor_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Sipariş bulunamadı.")
    response.headers["Cache-Control"] = "private, no-store"
    return serialize_order(order)


@router.get("/{order_id}")
def get_order(
    order_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    return serialize_order(get_owned_order(session, order_id, user["user_id"]))


@router.get("/{order_id}/payment", response_model=CustomerPaymentStatus)
def get_order_payment(
    order_id: int,
    response: Response,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    payment = PaymentService.get_customer_payment(session, user["user_id"], order_id)
    if payment is None:
        raise HTTPException(status_code=404, detail="Ödeme kaydı bulunamadı.")
    response.headers["Cache-Control"] = "no-store"
    return payment


@router.post("/{order_id}/payment/demo", response_model=CustomerPaymentStatus)
def process_demo_payment(
    body: DemoPaymentRequest,
    response: Response,
    order_id: int = Path(gt=0, le=2**63 - 1),
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    if not is_demo_database(session.get_bind().url):
        raise HTTPException(404, detail="Demo ödeme bu ortamda kullanılamıyor.")
    with financial_errors(session):
        payment = settle_demo_payment(session, user["user_id"], order_id, body)
        session.commit()
        session.refresh(payment)
    response.headers["Cache-Control"] = "no-store"
    return payment


@router.patch("/{order_id}/cancel")
def cancel_order(
    order_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    with appointment_errors(session):
        return serialize_order(OrderService.cancel_customer_order(session, user["user_id"], order_id))


@router.patch("/{order_id}/status")
def update_order_status(
    order_id: int,
    new_status: OrderStatus,
    user: dict = Depends(require_role("vendor_staff")),
    session: Session = Depends(get_db),
):
    order = OrderRepository.get_by_id(session, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Sipariş bulunamadı.")
    roles_by_status = {
        OrderStatus.PICKUP_SCHEDULED: {"vendor_owner", "vendor_manager"},
        OrderStatus.PICKED_UP: {"vendor_owner", "vendor_manager", "courier"},
        OrderStatus.AT_FACILITY: {"vendor_owner", "vendor_manager", "operations_staff"},
        OrderStatus.UNDER_INSPECTION: {"vendor_owner", "vendor_manager", "operations_staff", "quality_control"},
        OrderStatus.AWAITING_PRICE_APPROVAL: {"vendor_owner", "vendor_manager"},
        OrderStatus.PRICE_REJECTED: {"vendor_owner", "vendor_manager"},
        OrderStatus.RETURN_SCHEDULED: {"vendor_owner", "vendor_manager"},
        OrderStatus.RETURNING: {"vendor_owner", "vendor_manager", "courier"},
        OrderStatus.RETURNED: {"vendor_owner", "vendor_manager", "courier"},
        OrderStatus.AWAITING_PAYMENT: {"vendor_owner", "vendor_manager"},
        OrderStatus.PAID: {"vendor_owner", "vendor_manager"},
        **OPERATION_ROLES_BY_STATUS,
        OrderStatus.OUT_FOR_DELIVERY: {"vendor_owner", "vendor_manager", "courier"},
        OrderStatus.DELIVERED: {"vendor_owner", "vendor_manager", "courier"},
        OrderStatus.CANCELLED: {"vendor_owner", "vendor_manager"},
    }
    try:
        get_active_vendor_id_for_user(
            session,
            user["user_id"],
            vendor_id=order.vendor_id,
            allowed_roles=roles_by_status.get(new_status, {"vendor_owner", "vendor_manager"}),
        )
    except HTTPException as error:
        raise HTTPException(status_code=403, detail="Bu işlem için firmada aktif yetkiniz yok.") from error
    try:
        return serialize_order(OrderService.update_order_status(session, order_id, new_status))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))


@router.put("/{order_id}/receipt")
def confirm_receipt(
    order_id: int = Path(gt=0, le=2**63 - 1),
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    with appointment_errors(session):
        return serialize_order(OrderService.confirm_receipt(session, user["user_id"], order_id))

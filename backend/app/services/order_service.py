
from decimal import Decimal
from uuid import uuid4

from sqlalchemy.orm import Session

from app.enums.order_status import OrderStatus
from app.models.order import Order
from app.repositories.order_repository import OrderRepository
from app.models.user import User
from app.models.vendor import Vendor

class OrderService:
    @staticmethod
    def _commit_order(session: Session, order: Order) -> Order:
        session.commit()
        session.refresh(order)
        return order

    @staticmethod
    def create_order(
        session: Session,
        customer_id: int,
        order_data: dict,
    ) -> Order:
        customer = session.get(User, customer_id)

        if customer is None or customer.deleted_at is not None:
            raise ValueError("Müşteri bulunamadı.")

        if customer.role != "customer":
            raise ValueError("Bu kullanıcı müşteri rolüne sahip değil.")

        vendor = session.get(Vendor, order_data["vendor_id"])

        if vendor is None or not vendor.is_active:
            raise ValueError("Firma bulunamadı veya aktif değil.")

        order = Order(
            order_number=f"SIP-{uuid4().hex[:12].upper()}",
            customer_id=customer_id,
            vendor_id=order_data["vendor_id"],
            pickup_address=order_data["pickup_address"],
            estimated_total=(
                Decimal(str(order_data["estimated_total"]))
                if order_data.get("estimated_total") is not None
                else None
            ),
            status=OrderStatus.PENDING.value,
        )

        try:
            OrderRepository.create(session, order)
            return OrderService._commit_order(session, order)
        except Exception:
            session.rollback()
            raise

    @staticmethod
    def get_order(session: Session, order_id: int) -> Order:
        order = OrderRepository.get_by_id(session, order_id)

        if order is None:
            raise ValueError("Sipariş bulunamadı.")

        return order

    @staticmethod
    def get_customer_orders(session: Session, customer_id: int):
        return OrderRepository.get_by_customer_id(session, customer_id)

    @staticmethod
    def get_vendor_orders(session: Session, vendor_id: int):
        return OrderRepository.get_by_vendor_id(session, vendor_id)

    
    @staticmethod
    def update_order_status(
        session: Session,
        order_id: int,
        new_status: OrderStatus
    ) -> Order:
        order = OrderRepository.get_by_id(session, order_id)

        if order is None:
            raise ValueError("Sipariş bulunamadı.")

        allowed_transitions = {
            OrderStatus.PENDING: {
                OrderStatus.PICKUP_SCHEDULED,
                OrderStatus.CANCELLED,
            },
            OrderStatus.PICKUP_SCHEDULED: {
                OrderStatus.PICKED_UP,
                OrderStatus.CANCELLED,
            },
            OrderStatus.PICKED_UP: {
                OrderStatus.UNDER_INSPECTION,
            },
            OrderStatus.UNDER_INSPECTION: {
                OrderStatus.AWAITING_PRICE_APPROVAL,
            },
            OrderStatus.AWAITING_PRICE_APPROVAL: {
                OrderStatus.PRICE_REJECTED,
            },
            OrderStatus.PRICE_REJECTED: set(),
            OrderStatus.AWAITING_PAYMENT: {
                OrderStatus.PAID,
            },
            OrderStatus.PAID: {
                OrderStatus.WASHING,
            },
            OrderStatus.WASHING: {
                OrderStatus.QUALITY_CONTROL,
            },
            OrderStatus.QUALITY_CONTROL: {
                OrderStatus.OUT_FOR_DELIVERY,
            },
            OrderStatus.OUT_FOR_DELIVERY: {
                OrderStatus.DELIVERED,
            },
            OrderStatus.DELIVERED: set(),
            OrderStatus.CANCELLED: set(),
        }

        current_status = OrderStatus(order.status)

        if new_status not in allowed_transitions.get(current_status, set()):
            raise ValueError(
                f"{current_status.value} durumundan "
                f"{new_status.value} durumuna geçiş yapılamaz."
            )

        order.status = new_status.value

        try:
            OrderRepository.update(session, order)
            return OrderService._commit_order(session, order)
        except Exception:
            session.rollback()
            raise


    @staticmethod
    def approve_order_price(session: Session, order_id: int) -> Order:
        order = OrderRepository.get_by_id(session, order_id)

        if order is None:
            raise ValueError("Sipariş bulunamadı.")

        if order.status != OrderStatus.AWAITING_PRICE_APPROVAL.value:
            raise ValueError("Sipariş fiyat onayı beklemiyor.")

        order.status = OrderStatus.AWAITING_PAYMENT.value
        try:
            OrderRepository.update(session, order)
            return OrderService._commit_order(session, order)
        except Exception:
            session.rollback()
            raise


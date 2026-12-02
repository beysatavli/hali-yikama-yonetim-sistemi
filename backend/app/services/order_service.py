from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.appointment_access import require_active_customer
from app.enums.order_operations import OPERATION_ROLES_BY_STATUS, OPERATION_TRANSITIONS
from app.enums.order_status import OrderStatus
from app.models.appointment import Appointment
from app.models.carpet import Carpet
from app.models.order import Order
from app.models.order_address import OrderAddress
from app.models.order_item import OrderItem
from app.models.transport_task import TransportTask
from app.models.user import User
from app.models.vendor import Vendor
from app.repositories.order_repository import OrderRepository
from app.services.admin_audit_service import record_admin_action
from app.services.appointment_service import AppointmentService
from app.services.order_policy_service import customer_order, has_accepted_terms
from app.services.payment_service import PaymentService
from app.services.quality_control_service import can_package, current_quality_results
from app.services.subscription_usage_service import require_order_capacity
from app.services.system_parameter_service import OrderEstimateRequired, ensure_order_intake_open, get_platform_settings


CANCELLABLE_ORDER_STATUSES = {OrderStatus.PENDING, OrderStatus.PICKUP_SCHEDULED}


class OrderService:
    @staticmethod
    def create_order(session: Session, customer_id: int, order_data: dict) -> Order:
        try:
            settings = get_platform_settings(session)
            ensure_order_intake_open(settings)
            if settings.minimum_order_amount > 0:
                raise OrderEstimateRequired("Platform asgari tutarını doğrulamak için önce ön fiyat alın.")
            order = OrderService.prepare_order(session, customer_id, order_data)
            OrderRepository.create(session, order)
            session.commit()
            session.refresh(order)
            return order
        except Exception:
            session.rollback()
            raise

    @staticmethod
    def prepare_order(session: Session, customer_id: int, order_data: dict, *, lock_carpets=True) -> Order:
        """Validate and build an order without adding it or committing a transaction."""
        customer = session.get(User, customer_id)
        if (
            customer is None
            or not customer.is_active
            or customer.deleted_at is not None
        ):
            raise ValueError("Müşteri bulunamadı veya hesabı etkin değil.")
        if not any(role.code == "customer" for role in customer.roles):
            raise ValueError("Bu kullanıcı müşteri rolüne sahip değil.")

        # Order creation and subscription changes share the vendor lock.
        vendor = session.get(Vendor, order_data["vendor_id"],
                             populate_existing=lock_carpets, with_for_update=lock_carpets)
        if vendor is None or vendor.status != "approved" or vendor.deleted_at is not None:
            raise ValueError("Firma bulunamadı veya onaylı değil.")
        if lock_carpets:
            require_order_capacity(session, vendor.id)

        # Archive and checkout lock the same carpet rows in a stable order.
        # A concurrent archive either precedes this order or follows its commit.
        carpet_ids = {item["carpet_id"] for item in order_data["items"]}
        if len(carpet_ids) != len(order_data["items"]):
            raise ValueError("Aynı halı siparişte bir kez seçilebilir.")
        query = select(Carpet).where(Carpet.id.in_(carpet_ids)).order_by(Carpet.id).execution_options(populate_existing=True)
        carpets = session.scalars(query.with_for_update() if lock_carpets else query).all()
        carpets_by_id = {carpet.id: carpet for carpet in carpets}
        items = []
        for item_data in order_data["items"]:
            carpet = carpets_by_id.get(item_data["carpet_id"])
            if carpet is None or carpet.customer_id != customer_id or not carpet.is_active:
                raise ValueError("Sipariş kalemindeki halı bulunamadı.")

            items.append(
                OrderItem(
                    carpet_id=carpet.id,
                    customer_id=customer_id,
                    declared_name=item_data.get("declared_name") or carpet.name,
                    declared_carpet_type_id=(
                        item_data.get("declared_carpet_type_id")
                        if item_data.get("declared_carpet_type_id") is not None
                        else carpet.carpet_type_id
                    ),
                    declared_color=item_data.get("declared_color") or carpet.color,
                    declared_length_m=(
                        item_data.get("declared_length_m")
                        if item_data.get("declared_length_m") is not None
                        else carpet.length_m
                    ),
                    declared_width_m=(
                        item_data.get("declared_width_m")
                        if item_data.get("declared_width_m") is not None
                        else carpet.width_m
                    ),
                    declared_has_stains=(
                        item_data["declared_has_stains"]
                        if item_data.get("declared_has_stains") is not None
                        else carpet.has_stains
                    ),
                    declared_condition_description=item_data.get(
                        "declared_condition_description"
                    ),
                    customer_note=item_data.get("customer_note"),
                )
            )

        order = Order(
            customer_id=customer_id,
            vendor_id=vendor.id,
            customer_note=order_data.get("customer_note"),
            status=OrderStatus.PENDING.value,
            items=items,
            addresses=[
                OrderAddress(address_type="pickup", **order_data["pickup_address"]),
                OrderAddress(address_type="delivery", **order_data["delivery_address"]),
            ],
        )

        return order

    @staticmethod
    def get_customer_orders(session: Session, customer_id: int):
        return OrderRepository.get_by_customer_id(session, customer_id)

    @staticmethod
    def get_vendor_orders(session: Session, vendor_id: int):
        return OrderRepository.get_by_vendor_id(session, vendor_id)

    @staticmethod
    def cancel_customer_order(session: Session, customer_id: int, order_id: int) -> Order:
        require_active_customer(session, customer_id)
        order = OrderRepository.get_by_id(session, order_id, lock=True)
        if order is None or order.customer_id != customer_id:
            raise LookupError("Sipariş bulunamadı.")
        return OrderService._cancel_before_pickup(session, order)

    @staticmethod
    def cancel_admin_order(
        session: Session, admin_id: int, order_id: int, reason: str, *, request_id: UUID,
    ) -> Order:
        order = OrderRepository.get_by_id(session, order_id, lock=True)
        if order is None:
            raise LookupError("Sipariş bulunamadı.")
        if order.status == OrderStatus.CANCELLED:
            return order
        OrderService._require_before_pickup(order)
        record_admin_action(
            session, actor_id=admin_id, action_type="order_cancelled", resource_type="order", resource_id=order.id,
            summary="Sipariş yönetici tarafından iptal edildi.",
            details={"previous_status": order.status, "reason": reason}, request_id=request_id,
        )
        return OrderService._save_status(session, order, OrderStatus.CANCELLED)

    @staticmethod
    def _cancel_before_pickup(session: Session, order: Order) -> Order:
        if order.status == OrderStatus.CANCELLED:
            return order
        OrderService._require_before_pickup(order)
        return OrderService._save_status(session, order, OrderStatus.CANCELLED)

    @staticmethod
    def _require_before_pickup(order: Order) -> None:
        if order.status not in CANCELLABLE_ORDER_STATUSES:
            raise ValueError("Sipariş yalnızca alım başlamadan önce iptal edilebilir.")

    @staticmethod
    def confirm_receipt(session: Session, customer_id: int, order_id: int) -> Order:
        order = customer_order(session, order_id, customer_id, lock=True)
        if order.status in {OrderStatus.DELIVERED, OrderStatus.RETURNED}:
            return order
        handoff = {
            OrderStatus.OUT_FOR_DELIVERY: ("delivery", OrderStatus.DELIVERED),
            OrderStatus.RETURNING: ("return", OrderStatus.RETURNED),
        }.get(order.status)
        if handoff is None:
            raise ValueError("Bu sipariş teslim onayı beklemiyor.")
        handoff_type, final_status = handoff
        completed = session.scalar(
            select(TransportTask.id).join(Appointment, Appointment.id == TransportTask.appointment_id)
            .where(Appointment.order_id == order.id, Appointment.vendor_id == order.vendor_id,
                   Appointment.appointment_type == handoff_type, Appointment.status == "completed",
                   TransportTask.status == "completed").limit(1)
        )
        if completed is None:
            raise ValueError("Kurye teslim görevini tamamladığında teslimi onaylayabilirsiniz.")
        if final_status == OrderStatus.DELIVERED:
            if not has_accepted_terms(session, order):
                raise ValueError("Teslimi onaylamadan önce hizmet koşullarını kabul edin.")
            if not session.scalar(select(Order.id).where(Order.id == order.id, PaymentService.verified_payment_exists())):
                raise ValueError("Doğrulanmış ödeme olmadan teslim onaylanamaz.")
        return OrderService._save_status(session, order, final_status)

    @staticmethod
    def update_order_status(
        session: Session,
        order_id: int,
        new_status: OrderStatus,
    ) -> Order:
        order = OrderRepository.get_by_id(session, order_id, lock=True)
        if order is None:
            raise ValueError("Sipariş bulunamadı.")

        allowed_transitions = {
            OrderStatus.PENDING: {OrderStatus.PICKUP_SCHEDULED, OrderStatus.CANCELLED},
            OrderStatus.PICKUP_SCHEDULED: {OrderStatus.PICKED_UP, OrderStatus.CANCELLED},
            OrderStatus.PICKED_UP: {OrderStatus.AT_FACILITY},
            OrderStatus.AT_FACILITY: {OrderStatus.UNDER_INSPECTION},
            # Teklif onay/ret durumları yalnızca QuoteService içinden güncellenir.
            OrderStatus.UNDER_INSPECTION: set(),
            OrderStatus.AWAITING_PRICE_APPROVAL: set(),
            # Geri teslim planı ve çıkışı randevu/görev işlemlerinden gelir.
            OrderStatus.PRICE_REJECTED: set(),
            OrderStatus.RETURN_SCHEDULED: set(),
            OrderStatus.RETURNING: set(),
            OrderStatus.RETURNED: set(),
            OrderStatus.AWAITING_PAYMENT: set(),
            **OPERATION_TRANSITIONS,
            # Dağıtıma çıkış taşıma görevinden, kapanış müşteri onayından gelir.
            OrderStatus.READY_FOR_DELIVERY: set(),
            OrderStatus.OUT_FOR_DELIVERY: set(),
            OrderStatus.DELIVERED: set(),
            OrderStatus.CANCELLED: set(),
        }
        current_status = OrderStatus(order.status)
        if new_status not in allowed_transitions[current_status]:
            raise ValueError(
                f"{current_status.value} durumundan {new_status.value} durumuna geçiş yapılamaz."
            )
        if new_status in OPERATION_ROLES_BY_STATUS and session.scalar(select(Order.id).where(
            Order.id == order.id, PaymentService.verified_payment_exists(),
        )) is None:
            raise ValueError("Operasyon için kabul edilmiş kesin teklif ve doğrulanmış ödeme gereklidir.")
        if new_status == OrderStatus.PACKAGED and not can_package(order, current_quality_results(session, [order.id])):
            raise ValueError("Paketlemeden önce her halı güncel kalite kontrolünden geçmelidir.")

        return OrderService._save_status(session, order, new_status)

    @staticmethod
    def _save_status(session: Session, order: Order, new_status: OrderStatus) -> Order:
        try:
            if new_status == OrderStatus.CANCELLED:
                AppointmentService.cancel_order_pickup(session, order)
            order.status = new_status.value
            OrderRepository.update(session, order)
            session.commit()
            session.refresh(order)
            return order
        except Exception:
            session.rollback()
            raise

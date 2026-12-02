from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums.order_status import OrderStatus
from app.models.carpet import Carpet
from app.models.order import Order
from app.models.order_address import OrderAddress
from app.models.order_item import OrderItem
from app.models.user import User
from app.models.vendor import Vendor
from app.repositories.order_repository import OrderRepository


class OrderService:
    @staticmethod
    def create_order(session: Session, customer_id: int, order_data: dict) -> Order:
        try:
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

        vendor = session.get(Vendor, order_data["vendor_id"])
        if vendor is None or vendor.status != "approved" or vendor.deleted_at is not None:
            raise ValueError("Firma bulunamadı veya onaylı değil.")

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
                    declared_has_stains=item_data.get("declared_has_stains"),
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
    def update_order_status(
        session: Session,
        order_id: int,
        new_status: OrderStatus,
    ) -> Order:
        order = OrderRepository.get_by_id(session, order_id)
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
            OrderStatus.PAID: {OrderStatus.WASHING},
            OrderStatus.WASHING: {OrderStatus.STAIN_TREATMENT, OrderStatus.WASHED},
            OrderStatus.STAIN_TREATMENT: {OrderStatus.WASHED},
            OrderStatus.WASHED: {OrderStatus.DRYING},
            OrderStatus.DRYING: {OrderStatus.QUALITY_CONTROL},
            OrderStatus.QUALITY_CONTROL: {OrderStatus.REWORK, OrderStatus.PACKAGED},
            OrderStatus.REWORK: {OrderStatus.WASHING, OrderStatus.STAIN_TREATMENT},
            OrderStatus.PACKAGED: {OrderStatus.READY_FOR_DELIVERY},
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

        order.status = new_status.value
        try:
            OrderRepository.update(session, order)
            session.commit()
            session.refresh(order)
            return order
        except Exception:
            session.rollback()
            raise

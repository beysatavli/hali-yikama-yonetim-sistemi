from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.vendor_access import require_vendor_role
from app.enums.order_status import OrderStatus
from app.models.carpet_inspection import CarpetInspection
from app.models.order import Order
from app.models.order_item import OrderItem


class InspectionService:
    @staticmethod
    def create_inspection(
        session: Session,
        order_item_id: int,
        inspector_id: int,
        data: dict,
    ) -> CarpetInspection:
        item = session.scalar(
            select(OrderItem).where(OrderItem.id == order_item_id).with_for_update()
        )
        if item is None:
            raise LookupError("Sipariş halısı bulunamadı.")
        order = session.scalar(select(Order).where(Order.id == item.order_id).with_for_update())
        if order is None:
            raise LookupError("Sipariş bulunamadı.")
        require_vendor_role(
            session,
            inspector_id,
            order.vendor_id,
            {"vendor_owner", "vendor_manager", "operations_staff", "quality_control"},
        )
        if order.status not in {
            OrderStatus.UNDER_INSPECTION.value,
            OrderStatus.AWAITING_PRICE_APPROVAL.value,
            OrderStatus.PRICE_REJECTED.value,
        }:
            raise ValueError("Fiziksel kontrol için sipariş kontrol aşamasında olmalıdır.")

        version_number = session.scalar(
            select(func.max(CarpetInspection.version_number)).where(
                CarpetInspection.order_item_id == order_item_id
            )
        ) or 0
        inspection = CarpetInspection(
            order_item_id=order_item_id,
            inspected_by=inspector_id,
            version_number=version_number + 1,
            **data,
        )
        try:
            # A new control version reopens inspection. The previous offer and
            # its evidence stay historical while a revised offer is prepared.
            order.status = OrderStatus.UNDER_INSPECTION.value
            session.add(inspection)
            session.flush()
            session.commit()
            session.refresh(inspection)
            return inspection
        except Exception:
            session.rollback()
            raise

    @staticmethod
    def get_order_item_inspections(
        session: Session,
        order_item_id: int,
        user_id: int,
    ) -> list[CarpetInspection]:
        item = session.get(OrderItem, order_item_id)
        if item is None:
            raise LookupError("Sipariş halısı bulunamadı.")
        order = session.get(Order, item.order_id)
        if order is None:
            raise LookupError("Kontrol kayıtları bulunamadı.")
        try:
            require_vendor_role(
                session,
                user_id,
                order.vendor_id,
                {"vendor_owner", "vendor_manager", "operations_staff", "quality_control"},
            )
        except PermissionError as error:
            raise LookupError("Kontrol kayıtları bulunamadı.") from error
        return session.scalars(
            select(CarpetInspection)
            .where(CarpetInspection.order_item_id == order_item_id)
            .order_by(CarpetInspection.version_number)
        ).all()

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.enums.order_status import OrderStatus
from app.models.carpet_inspection import CarpetInspection
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.vendor import Vendor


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
        vendor = session.get(Vendor, order.vendor_id)
        if vendor is None or vendor.owner_user_id != inspector_id:
            raise PermissionError("Fiziksel kontrolü yalnızca siparişin firma sahibi kaydedebilir.")
        if vendor.status != "approved" or vendor.deleted_at is not None:
            raise PermissionError("Onaylı firma hesabı bulunamadı.")
        if order.status != OrderStatus.UNDER_INSPECTION.value:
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
        vendor = session.get(Vendor, order.vendor_id) if order else None
        if vendor is None or vendor.owner_user_id != user_id:
            raise LookupError("Kontrol kayıtları bulunamadı.")
        return session.scalars(
            select(CarpetInspection)
            .where(CarpetInspection.order_item_id == order_item_id)
            .order_by(CarpetInspection.version_number)
        ).all()

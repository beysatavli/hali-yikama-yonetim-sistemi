from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.vendor_access import has_vendor_role, require_vendor_role
from app.enums.order_operations import PRODUCTION_ROLES, QUALITY_ROLES
from app.enums.order_status import OrderStatus
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.quality_control import QualityControlRecord
from app.schemas.quality_control import QualityCheckCreate, QualityCheckPage, QualityCheckRead
from app.services.payment_service import PaymentService


def _quality_order(session: Session, user_id: int, item_id: int, *, lock: bool = False) -> Order:
    item_query = select(OrderItem.order_id).where(OrderItem.id == item_id)
    if lock:
        # Evidence and physical inspection also lock the item before its order.
        item_query = item_query.with_for_update(key_share=True, read=True)
    order_id = session.scalar(item_query)
    if order_id is None:
        raise LookupError("Sipariş halısı bulunamadı.")
    order_query = select(Order).where(Order.id == order_id)
    order = session.scalar(order_query.with_for_update() if lock else order_query)
    if order is None or not has_vendor_role(session, user_id, order.vendor_id, PRODUCTION_ROLES | QUALITY_ROLES):
        raise LookupError("Sipariş halısı bulunamadı.")
    return order


def record_quality_check(session: Session, user_id: int, item_id: int, data: QualityCheckCreate) -> QualityCheckRead:
    order = _quality_order(session, user_id, item_id, lock=True)
    require_vendor_role(session, user_id, order.vendor_id, QUALITY_ROLES)
    if order.status != OrderStatus.QUALITY_CONTROL:
        raise ValueError("Kalite kaydı yalnızca kalite kontrol aşamasında eklenebilir.")
    payment = session.scalar(select(Order.id).where(Order.id == order.id, PaymentService.verified_payment_exists()))
    if payment is None:
        raise ValueError("Kalite kontrol için kabul edilmiş kesin teklif ve doğrulanmış ödeme gereklidir.")

    record = QualityControlRecord(order_item_id=item_id, checked_by=user_id, **data.model_dump())
    session.add(record)
    session.flush()
    result = QualityCheckRead.model_validate(record)
    session.commit()
    return result


def list_quality_checks(session: Session, user_id: int, item_id: int, *, offset: int, limit: int) -> QualityCheckPage:
    _quality_order(session, user_id, item_id)
    rows = session.scalars(
        select(QualityControlRecord).where(QualityControlRecord.order_item_id == item_id)
        .order_by(QualityControlRecord.checked_at.desc(), QualityControlRecord.id.desc())
        .offset(offset).limit(limit + 1)
    ).all()
    return QualityCheckPage(
        items=[QualityCheckRead.model_validate(row) for row in rows[:limit]],
        offset=offset, limit=limit, has_more=len(rows) > limit,
    )

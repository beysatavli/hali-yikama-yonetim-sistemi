from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.vendor_access import has_vendor_role, require_vendor_role
from app.enums.order_operations import PRODUCTION_ROLES, QUALITY_ROLES
from app.enums.order_status import OrderStatus
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.quality_control import QualityControlRecord
from app.schemas.quality_control import QualityCheckCreate, QualityCheckPage, QualityCheckRead
from app.services.payment_service import PaymentService
from app.services.status_history_service import order_status_history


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


def current_quality_results(session: Session, order_ids: Sequence[int]) -> dict[int, str]:
    if not order_ids:
        return {}
    cycle_start = (
        select(func.max(order_status_history.c.changed_at))
        .where(
            order_status_history.c.order_id == Order.id,
            order_status_history.c.new_status == OrderStatus.QUALITY_CONTROL,
        )
        .correlate(Order)
        .scalar_subquery()
    )
    checks = (
        select(
            QualityControlRecord.order_item_id,
            QualityControlRecord.overall_result,
            func.row_number().over(
                partition_by=QualityControlRecord.order_item_id,
                order_by=(QualityControlRecord.checked_at.desc(), QualityControlRecord.id.desc()),
            ).label("rank"),
        )
        .join(OrderItem, OrderItem.id == QualityControlRecord.order_item_id)
        .join(Order, Order.id == OrderItem.order_id)
        .where(
            Order.id.in_(order_ids),
            QualityControlRecord.checked_at >= func.coalesce(cycle_start, Order.updated_at),
        )
        .subquery()
    )
    rows = session.execute(select(checks.c.order_item_id, checks.c.overall_result).where(checks.c.rank == 1))
    return {item_id: result for item_id, result in rows}


def can_package(order: Order, quality_results: dict[int, str]) -> bool:
    return bool(order.items) and all(quality_results.get(item.id) == "passed" for item in order.items)
